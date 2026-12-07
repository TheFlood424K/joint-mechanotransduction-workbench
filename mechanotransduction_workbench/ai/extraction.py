"""AI-powered extraction of causal chains from biomedical literature using MCC."""

from __future__ import annotations

import asyncio
import inspect
import json
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field
from typing import Any

import httpx
from loguru import logger

from mechanotransduction_workbench.core.config import settings
from mechanotransduction_workbench.core.models import (
    CausalChain,
    CellType,
    ChannelType,
    Cytokine,
    CytokineOutput,
    DiseaseContext,
    ExtractionResult,
    IntracellularSignal,
    PaperMetadata,
    Stimulus,
    StimulusType,
    TranscriptionFactor,
    TranscriptionFactorActivation,
    Transducer,
)

# ─── Phase 2: Channel expression profile models ───────────────────────────────

@dataclass
class ExpressionDataPoint:
    """Single expression measurement for a channel under specific conditions."""
    channel: str
    condition: str  # e.g., "healthy", "osteoarthritis", "rheumatoid_arthritis"
    cell_type: str
    species: str
    expression_level: str | None = None  # e.g., "upregulated", "downregulated", "unchanged"
    fold_change: float | None = None
    p_value: float | None = None
    timepoint_hours: float | None = None
    sample_size: str | None = None
    statistical_test: str | None = None
    notes: str | None = None


@dataclass
class ChannelExpressionProfile:
    """Aggregated expression profile for a single channel across conditions."""
    channel: str
    data_points: list[ExpressionDataPoint] = field(default_factory=list)
    total_measurements: int = 0
    conditions_covered: list[str] = field(default_factory=list)
    cell_types_covered: list[str] = field(default_factory=list)


@dataclass
class ExtractionPrompt:
    """Structured prompt for causal chain extraction."""
    system: str
    user: str

    @classmethod
    def for_causal_chain_extraction(cls, paper: PaperMetadata) -> ExtractionPrompt:
        """Generate extraction prompt for a paper."""
        system = """You are an expert biomedical researcher specializing in mechanotransduction pathways in rheumatic conditions.
Your task is to extract complete causal chains from the provided paper text.

Extract causal chains in this EXACT JSON format:
{
  "chains": [
    {
      "stimulus": {
        "type": "barometric_pressure_drop|fluid_shear_stress|mechanical_loading|cyclic_strain|static_compression|substrate_stiffness|cell_stretch|osmotic_stress|other",
        "magnitude": <number>,
        "unit": "<string>",
        "duration_seconds": <number|null>,
        "frequency_hz": <number|null>,
        "waveform": "<string|null>",
        "description": "<string|null>"
      },
      "transducers": [
        {
          "channel": "PIEZO1|PIEZO2|TRPV4|TRPV1|TRPA1|TRPC1|TRPC6|KCNA1|KCNQ|P2X|OTHER",
          "expression_level": "<string|null>",
          "pharmacological_modulation": "<string|null>",
          "genetic_modulation": "<string|null>",
          "notes": "<string|null>"
        }
      ],
      "intracellular_signals": [
        {
          "signal_type": "Ca2+_influx|Ca2+_release|ROS|MAPK|PI3K_AKT|RHO_GTPASE|OTHER",
          "magnitude": <number|null>,
          "unit": "<string|null>",
          "time_to_peak_seconds": <number|null>,
          "duration_seconds": <number|null>,
          "inhibitor_used": "<string|null>",
          "notes": "<string|null>"
        }
      ],
      "transcription_factors": [
        {
          "factor": "NF-κB|AP-1|STAT3|HIF-1α|YAP/TAZ|MRTF-A|RUNX2|SOX9|NFAT|CREB|OTHER",
          "activation_method": "<string|null>",
          "fold_change": <number|null>,
          "p_value": <number|null>,
          "timepoint_hours": <number|null>,
          "inhibitor_used": "<string|null>",
          "notes": "<string|null>"
        }
      ],
      "cytokine_outputs": [
        {
          "cytokine": "IL-6|IL-1β|TNF-α|IL-17|IL-23|IL-10|TGF-β|COX-2|PGE2|MMP-1|MMP-3|MMP-13|ADAMTS-4|ADAMTS-5|CCL2|CXCL8|OTHER",
          "measurement_type": "mRNA|protein|secreted_protein|activity",
          "fold_change": <number|null>,
          "absolute_value": <number|null>,
          "unit": "<string|null>",
          "p_value": <number|null>,
          "timepoint_hours": <number|null>,
          "statistical_test": "<string|null>",
          "notes": "<string|null>"
        }
      ],
      "cell_type": "fibroblast_like_synoviocyte|chondrocyte|osteoblast|osteoclast|mesenchymal_stem_cell|macrophage|t_cell|b_cell|neutrophil|endothelial_cell|other",
      "disease_context": "osteoarthritis|rheumatoid_arthritis|psoriatic_arthritis|ankylosing_spondylitis|gout|systemic_lupus_erythematosus|healthy|other",
      "species": "<string>",
      "in_vivo": <boolean>,
      "is_validated": false,
      "validation_notes": null
    }
  ]
}

RULES:
1. Only extract chains explicitly supported by the text
2. Use null for missing quantitative values
3. Use "OTHER" enum values only when no standard enum matches
4. Include all quantitative data (magnitudes, fold-changes, p-values, timepoints)
5. Note pharmacological/genetic modulators explicitly
6. If a paper has multiple distinct chains, include all
7. If no causal chains found, return {"chains": []}"""

        # Build context from paper
        context_parts = [
            f"Title: {paper.title}",
            f"Authors: {', '.join(paper.authors[:5])}{' et al.' if len(paper.authors) > 5 else ''}",
            f"Journal: {paper.journal or 'Unknown'}",
            f"Year: {paper.publication_year or 'Unknown'}",
        ]

        if paper.abstract:
            context_parts.append(f"Abstract: {paper.abstract}")

        if paper.full_text:
            # Truncate full text to fit context window
            max_chars = 8000
            full_text = paper.full_text[:max_chars]
            if len(paper.full_text) > max_chars:
                full_text += f"\n\n[TRUNCATED - {len(paper.full_text) - max_chars} more characters]"
            context_parts.append(f"Full Text: {full_text}")

        user = "\n\n".join(context_parts) + "\n\nExtract all causal chains from this paper."

        return cls(system=system, user=user)


class MCCClient:
    """Client for the MCC (MyClaudeCode) OpenAI-compatible chat completions endpoint.

    Uses the MCC proxy at ``127.0.0.1:8082/v1`` with auto-loaded API key
    from MCC's config. Configuration is decided by ``settings.active_llm()``
    (see ``LLM_PROVIDER`` in the environment); explicit constructor
    arguments override the resolved values.
    """

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout: float | None = None,
    ):
        active = settings.active_llm()
        self.base_url = (base_url or active.base_url).rstrip("/")
        self.model = model or active.model
        self.api_key = api_key if api_key is not None else active.api_key
        self.temperature = temperature if temperature is not None else settings.llm_temperature
        self.max_tokens = max_tokens if max_tokens is not None else settings.llm_max_tokens
        self.timeout = timeout if timeout is not None else settings.llm_timeout
        self.client = httpx.AsyncClient(timeout=self.timeout)

    def _headers(self) -> dict[str, str]:
        """Request headers, including Bearer auth when an API key is set."""
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def complete(
        self,
        prompt: ExtractionPrompt,
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_mode: bool = True
    ) -> str:
        """Generate completion from MCC."""
        messages = [
            {"role": "system", "content": prompt.system},
            {"role": "user", "content": prompt.user}
        ]

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self.temperature,
            "max_tokens": max_tokens if max_tokens is not None else self.max_tokens,
        }

        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        try:
            response = await self.client.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=self._headers()
            )
            response.raise_for_status()
            data = response.json()

            content = data["choices"][0]["message"]["content"]
            return content

        except httpx.TimeoutException:
            logger.error(f"MCC request timed out after {self.timeout}s")
            raise
        except httpx.HTTPStatusError as e:
            logger.error(f"MCC HTTP error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"MCC request failed: {e}")
            raise

    async def stream_complete(
        self,
        prompt: ExtractionPrompt,
        temperature: float = 0.1,
        max_tokens: int = 4096
    ) -> AsyncGenerator[str, None]:
        """Stream completion from MCC."""
        messages = [
            {"role": "system", "content": prompt.system},
            {"role": "user", "content": prompt.user}
        ]

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True
        }

        try:
            async with self.client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=self._headers()
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            delta = data["choices"][0]["delta"]
                            if "content" in delta:
                                yield delta["content"]
                        except json.JSONDecodeError:
                            continue
        except Exception as e:
            logger.error(f"MCC streaming failed: {e}")
            raise

    async def close(self):
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


def parse_extraction_response(response: str, paper: PaperMetadata) -> ExtractionResult:
    """Parse JSON response into ExtractionResult with CausalChain objects."""
    errors = []
    warnings = []
    chains = []

    try:
        data = json.loads(response)
    except json.JSONDecodeError as e:
        errors.append(f"Failed to parse JSON response: {e}")
        return ExtractionResult(
            paper=paper,
            extracted_chains=[],
            extraction_errors=errors,
            warnings=warnings,
        )

    raw_chains = data.get("chains", [])

    for i, chain_data in enumerate(raw_chains):
        try:
            chain = _parse_chain_data(chain_data)
            chains.append(chain)
        except Exception as e:
            errors.append(f"Chain {i}: {e}")
            warnings.append(f"Skipped chain {i} due to parsing error")

    return ExtractionResult(
        paper=paper,
        extracted_chains=chains,
        extraction_errors=errors,
        warnings=warnings,
    )


def _parse_chain_data(data: dict[str, Any]) -> CausalChain:
    """Parse a single chain from JSON data."""
    # Parse stimulus
    stim_data = data.get("stimulus", {})
    stim_type_raw = stim_data.get("type", "mechanical_loading")
    # Normalize to lowercase for enum lookup (LLM may return uppercase)
    stim_type_normalized = stim_type_raw.lower() if isinstance(stim_type_raw, str) else stim_type_raw
    try:
        stimulus = Stimulus(
            type=StimulusType(stim_type_normalized),
            magnitude=float(stim_data.get("magnitude", 0)) if stim_data.get("magnitude") is not None else 0.0,
            unit=stim_data.get("unit", ""),
            duration_seconds=stim_data.get("duration_seconds"),
            frequency_hz=stim_data.get("frequency_hz"),
            waveform=stim_data.get("waveform"),
            description=stim_data.get("description"),
        )
    except ValueError:
        # Unknown stimulus type: fall back to OTHER so the chain still parses
        stimulus = Stimulus(
            type=StimulusType.OTHER,
            magnitude=float(stim_data.get("magnitude", 0)) if stim_data.get("magnitude") is not None else 0.0,
            unit=stim_data.get("unit", ""),
            duration_seconds=stim_data.get("duration_seconds"),
            frequency_hz=stim_data.get("frequency_hz"),
            waveform=stim_data.get("waveform"),
            description=stim_data.get("description"),
        )

    # Parse transducers
    transducers = []
    for t_data in data.get("transducers", []):
        transducers.append(Transducer(
            channel=ChannelType(t_data.get("channel", "OTHER")),
            expression_level=t_data.get("expression_level"),
            pharmacological_modulation=t_data.get("pharmacological_modulation"),
            genetic_modulation=t_data.get("genetic_modulation"),
            notes=t_data.get("notes"),
        ))

    # Parse intracellular signals
    signals = []
    for s_data in data.get("intracellular_signals", []):
        mag = s_data.get("magnitude")
        ts = s_data.get("time_to_peak_seconds")
        dur = s_data.get("duration_seconds")
        inv = s_data.get("inhibitor_used")
        note = s_data.get("notes")
        signals.append(IntracellularSignal(
            signal_type=s_data.get("signal_type", "OTHER"),
            magnitude=float(mag) if mag is not None else 0.0,
            unit=s_data.get("unit"),
            time_to_peak_seconds=float(ts) if ts is not None else 0.0,
            duration_seconds=float(dur) if dur is not None else 0.0,
            inhibitor_used=inv,
            notes=note,
        ))

    # Parse transcription factors
    tfs = []
    for tf_data in data.get("transcription_factors", []):
        tfs.append(TranscriptionFactorActivation(
            factor=TranscriptionFactor(tf_data.get("factor", "OTHER")),
            activation_method=tf_data.get("activation_method"),
            fold_change=tf_data.get("fold_change"),
            p_value=tf_data.get("p_value"),
            timepoint_hours=tf_data.get("timepoint_hours"),
            inhibitor_used=tf_data.get("inhibitor_used"),
            notes=tf_data.get("notes"),
        ))

    # Parse cytokine outputs
    cytokines = []
    for c_data in data.get("cytokine_outputs", []):
        cytokines.append(CytokineOutput(
            cytokine=Cytokine(c_data.get("cytokine", "OTHER")),
            measurement_type=c_data.get("measurement_type", "mRNA"),
            fold_change=c_data.get("fold_change"),
            absolute_value=c_data.get("absolute_value"),
            unit=c_data.get("unit"),
            p_value=c_data.get("p_value"),
            timepoint_hours=c_data.get("timepoint_hours"),
            statistical_test=c_data.get("statistical_test"),
            notes=c_data.get("notes"),
        ))

    return CausalChain(
        stimulus=stimulus,
        transducers=transducers,
        intracellular_signals=signals,
        transcription_factors=tfs,
        cytokine_outputs=cytokines,
        cell_type=CellType(data.get("cell_type", "other")) if data.get("cell_type") else None,
        disease_context=DiseaseContext(data.get("disease_context", "other")) if data.get("disease_context") else None,
        species=data.get("species", "human"),
        in_vivo=data.get("in_vivo", False),
        is_validated=False,
        validation_notes=data.get("validation_notes"),
    )


async def extract_causal_chains(
    paper: PaperMetadata,
    client: MCCClient | None = None
) -> ExtractionResult:
    """Extract causal chains from a paper using MCC."""
    if client is None:
        async with MCCClient() as client:
            return await extract_causal_chains(paper, client)

    logger.info(f"Extracting causal chains from: {paper.title[:80]}")

    prompt = ExtractionPrompt.for_causal_chain_extraction(paper)
    response = await client.complete(prompt)

    result = parse_extraction_response(response, paper)

    logger.info(f"Extracted {len(result.extracted_chains)} chains from {paper.pmid or paper.doi or 'unknown'}")
    if result.extraction_errors:
        logger.warning(f"Extraction errors: {result.extraction_errors}")

    return result


# Convenience function for batch extraction
async def extract_batch(
    papers: list[PaperMetadata],
    max_concurrent: int = 2,
    on_progress=None
) -> list[ExtractionResult]:
    """Extract causal chains from multiple papers with concurrency control.

    If given, ``on_progress(done, total, chains)`` is called as each paper
    finishes (successfully or not), where ``chains`` is the running total of
    chains extracted so far — so callers can show live progress that includes
    chain counts, not just paper counts.
    """
    semaphore = asyncio.Semaphore(max_concurrent)
    client = MCCClient()
    completed = 0
    chains_so_far = 0

    async def extract_one(paper: PaperMetadata) -> ExtractionResult:
        nonlocal completed, chains_so_far
        try:
            async with semaphore:
                result = await extract_causal_chains(paper, client)
                chains_so_far += len(result.extracted_chains)
                return result
        finally:
            completed += 1
            if on_progress is not None:
                maybe = on_progress(completed, len(papers), chains_so_far)
                if inspect.isawaitable(maybe):
                    await maybe

    try:
        tasks = [extract_one(p) for p in papers]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle exceptions
        processed = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Failed to extract from paper {i}: {result}")
                processed.append(ExtractionResult(
                    paper=papers[i],
                    extracted_chains=[],
                    extraction_errors=[str(result)],
                    warnings=[],
                ))
            else:
                processed.append(result)

        return processed
    finally:
        await client.close()


# ─── Phase 2: Channel-specific expression profile extraction ──────────────────

# Channels that have dedicated expression profile extraction
EXPRESSION_PROFILE_CHANNELS = [
    ChannelType.PIEZO1,
    ChannelType.PIEZO2,
    ChannelType.TRPV4,
]

# Condition mapping for normalization
CONDITION_ALIASES = {
    "healthy": "healthy",
    "normal": "healthy",
    "control": "healthy",
    "osteoarthritis": "osteoarthritis",
    "oa": "osteoarthritis",
    "rheumatoid arthritis": "rheumatoid_arthritis",
    "ra": "rheumatoid_arthritis",
    "inflamed": "inflamed",
    "inflammation": "inflamed",
    "inflammatory": "inflamed",
}


@dataclass
class ExpressionExtractionPrompt:
    """Structured prompt for channel expression profile extraction."""
    system: str
    user: str

    @classmethod
    def for_channel_expression(cls, paper: PaperMetadata, channel: ChannelType) -> ExpressionExtractionPrompt:
        """Generate extraction prompt focused on a specific channel's expression data."""
        system = f"""You are an expert biomedical researcher specializing in {channel.value} expression in joint pathology.

Extract all quantitative expression data for {channel.value} from the provided paper.
Focus on: fold changes, p-values, expression levels, timepoints, sample sizes,
statistical tests, and experimental conditions (healthy vs inflamed/disease).

Use this EXACT JSON format:
{{
  "data_points": [
    {{
      "channel": "{channel.value}",
      "condition": "<healthy|osteoarthritis|rheumatoid_arthritis|inflamed|other>",
      "cell_type": "<cell type or 'unknown'>",
      "species": "<human|mouse|rat|other>",
      "expression_level": "<upregulated|downregulated|unchanged|null>",
      "fold_change": <number|null>,
      "p_value": <number|null>,
      "timepoint_hours": <number|null>,
      "sample_size": "<n=X or sample description|null>",
      "statistical_test": "<t-test|ANOVA|wilcoxon|null>",
      "notes": "<any additional context|null>"
    }}
  ]
}}

Rules:
1. Extract ALL {channel.value} expression measurements mentioned in the paper
2. Use null for missing values, do not guess
3. Normalize condition names to: healthy, osteoarthritis, rheumatoid_arthritis, inflamed
4. Extract exact fold-change values and p-values from the text
5. If no {channel.value} expression data found, return {{"data_points": []}}
"""

        # Build context from paper
        context_parts = [
            f"Title: {paper.title}",
            f"Authors: {', '.join(paper.authors[:5])}{' et al.' if len(paper.authors) > 5 else ''}",
            f"Journal: {paper.journal or 'Unknown'}",
            f"Year: {paper.publication_year or 'Unknown'}",
        ]

        if paper.abstract:
            context_parts.append(f"Abstract: {paper.abstract}")

        if paper.full_text:
            max_chars = 8000
            full_text = paper.full_text[:max_chars]
            if len(paper.full_text) > max_chars:
                full_text += f"\n\n[TRUNCATED - {len(paper.full_text) - max_chars} more characters]"
            context_parts.append(f"Full Text: {full_text}")

        user = "\n\n".join(context_parts) + f"\n\nExtract all {channel.value} expression data from this paper."

        return cls(system=system, user=user)


def parse_expression_response(response: str, channel: ChannelType) -> list[ExpressionDataPoint]:
    """Parse JSON response into ExpressionDataPoint objects."""
    try:
        data = json.loads(response)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse expression response JSON: {e}")
        return []

    data_points = []
    for point in data.get("data_points", []):
        # Normalize condition
        condition = point.get("condition", "other").lower().strip()
        condition = CONDITION_ALIASES.get(condition, condition)

        data_points.append(ExpressionDataPoint(
            channel=point.get("channel", channel.value),
            condition=condition,
            cell_type=point.get("cell_type", "unknown"),
            species=point.get("species", "human"),
            expression_level=point.get("expression_level"),
            fold_change=point.get("fold_change"),
            p_value=point.get("p_value"),
            timepoint_hours=point.get("timepoint_hours"),
            sample_size=point.get("sample_size"),
            statistical_test=point.get("statistical_test"),
            notes=point.get("notes"),
        ))

    return data_points


async def extract_channel_expression(
    paper: PaperMetadata,
    channel: ChannelType,
    client: MCCClient | None = None
) -> list[ExpressionDataPoint]:
    """Extract expression data for a specific channel from a paper."""
    if client is None:
        async with MCCClient() as client:
            return await extract_channel_expression(paper, channel, client)

    logger.info(f"Extracting {channel.value} expression from: {paper.title[:80]}")

    prompt = ExpressionExtractionPrompt.for_channel_expression(paper, channel)
    response = await client.complete(prompt, temperature=0.1, max_tokens=2048)

    data_points = parse_expression_response(response, channel)
    logger.info(f"Extracted {len(data_points)} expression data points for {channel.value} from {paper.pmid or 'unknown'}")

    return data_points


async def extract_all_channel_profiles(paper: PaperMetadata) -> dict[str, ChannelExpressionProfile]:
    """Extract expression profiles for all target channels (PIEZO1, PIEZO2, TRPV4).

    This is the primary entry point for Phase 2 automated expression profiling.
    """
    profiles: dict[str, ChannelExpressionProfile] = {}
    async with MCCClient() as client:
        for channel in EXPRESSION_PROFILE_CHANNELS:
            data_points = await extract_channel_expression(paper, channel, client)
            profile = ChannelExpressionProfile(
                channel=channel.value,
                data_points=data_points,
                total_measurements=len(data_points),
                conditions_covered=list(set(dp.condition for dp in data_points)),
                cell_types_covered=list(set(dp.cell_type for dp in data_points)),
            )
            profiles[channel.value] = profile

    return profiles


async def extract_channel_profiles_batch(
    papers: list[PaperMetadata],
    channels: list[ChannelType] | None = None,
    max_concurrent: int = 2
) -> dict[str, list[ExpressionDataPoint]]:
    """Extract channel expression profiles from multiple papers.

    Returns a dict mapping channel name to all extracted data points across papers.
    """
    channels = channels or EXPRESSION_PROFILE_CHANNELS
    semaphore = asyncio.Semaphore(max_concurrent)
    client = MCCClient()

    # Aggregate results per channel
    all_profiles: dict[str, list[ExpressionDataPoint]] = {ch.value: [] for ch in channels}

    async def extract_one(paper: PaperMetadata) -> None:
        async with semaphore:
            for channel in channels:
                try:
                    data_points = await extract_channel_expression(paper, channel, client)
                    all_profiles[channel.value].extend(data_points)
                except Exception as e:
                    logger.error(f"Failed to extract {channel.value} from paper {paper.pmid or 'unknown'}: {e}")

    try:
        tasks = [extract_one(p) for p in papers]
        await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        await client.close()

    # Update profiles with totals
    result: dict[str, list[ExpressionDataPoint]] = {}
    for ch in channels:
        result[ch.value] = all_profiles[ch.value]
        logger.info(f"Total {ch.value} data points across {len(papers)} papers: {len(result[ch.value])}")

    return result
