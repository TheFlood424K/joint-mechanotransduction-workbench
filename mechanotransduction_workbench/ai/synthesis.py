"""AI-assisted synthesis tools for literature review and analysis."""

from __future__ import annotations
from typing import List, Dict, Any, Optional, Literal
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import json
from loguru import logger

from mechanotransduction_workbench.core.models import (
    PaperMetadata, CausalChain, Stimulus, Transducer, IntracellularSignal,
    TranscriptionFactorActivation, CytokineOutput, ChannelType, CellType,
    TranscriptionFactor, Cytokine, StimulusType, DiseaseContext
)
from mechanotransduction_workbench.core.database import get_db
from mechanotransduction_workbench.core.vector_store import get_vector_store
from mechanotransduction_workbench.ai.extraction import LocalQwenClient, ExtractionPrompt


@dataclass
class ComparisonTableRow:
    """Row in a comparative table across papers."""
    paper_id: str
    title: str
    year: Optional[int]
    cell_type: Optional[str]
    disease_context: Optional[str]
    stimulus_type: Optional[str]
    stimulus_magnitude: Optional[str]
    channels: List[str]
    transcription_factors: List[str]
    cytokines: List[str]
    key_finding: str
    sample_size: Optional[str] = None
    p_values: Optional[str] = None


@dataclass
class Contradiction:
    """Detected contradiction between papers."""
    description: str
    papers_involved: List[str]
    channel: Optional[str] = None
    cytokine: Optional[str] = None
    condition: Optional[str] = None
    severity: Literal["high", "medium", "low"] = "medium"
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LiteratureReviewSection:
    """A section of a literature review."""
    title: str
    content: str
    citations: List[str] = field(default_factory=list)
    subsections: List["LiteratureReviewSection"] = field(default_factory=list)
    word_count: int = 0


class SynthesisAgent:
    """AI agent for synthesizing literature and generating review content."""

    def __init__(self, client: Optional[LocalQwenClient] = None):
        self.client = client or LocalQwenClient()

    async def generate_comparison_table(
        self,
        papers: List[PaperMetadata],
        focus_channels: Optional[List[ChannelType]] = None,
        focus_cytokines: Optional[List[Cytokine]] = None,
    ) -> List[ComparisonTableRow]:
        """Generate a comparative table across papers."""
        rows = []

        for paper in papers:
            # Aggregate data from all chains in this paper
            all_channels = set()
            all_tfs = set()
            all_cytokines = set()
            stimuli_info = []

            for chain in paper.causal_chains:
                for t in chain.transducers:
                    all_channels.add(t.channel.value)
                for tf in chain.transcription_factors:
                    all_tfs.add(tf.factor.value)
                for c in chain.cytokine_outputs:
                    all_cytokines.add(c.cytokine.value)
                stimuli_info.append(f"{chain.stimulus.type.value} ({chain.stimulus.magnitude} {chain.stimulus.unit})")

            # Filter if focus specified
            if focus_channels:
                all_channels = {c for c in all_channels if c in [fc.value for fc in focus_channels]}
            if focus_cytokines:
                all_cytokines = {c for c in all_cytokines if c in [fc.value for fc in focus_cytokines]}

            # Build key finding summary
            key_findings = []
            for chain in paper.causal_chains[:3]:  # Top 3 chains
                if chain.cytokine_outputs:
                    for cyt in chain.cytokine_outputs:
                        fc = f"{cyt.fold_change:.1f}x" if cyt.fold_change else "?"
                        key_findings.append(f"{cyt.cytokine.value} {fc}")

            row = ComparisonTableRow(
                paper_id=str(paper.id),
                title=paper.title[:100],
                year=paper.publication_year,
                cell_type=paper.cell_types[0].value if paper.cell_types else None,
                disease_context=paper.disease_contexts[0].value if paper.disease_contexts else None,
                stimulus_type="; ".join(set(s.split(" (")[0] for s in stimuli_info)),
                stimulus_magnitude="; ".join(set(s.split(" (")[1].rstrip(")") for s in stimuli_info if "(" in s)),
                channels=sorted(all_channels),
                transcription_factors=sorted(all_tfs),
                cytokines=sorted(all_cytokines),
                key_finding="; ".join(key_findings) or "No cytokine data",
                sample_size=None,  # Would need full-text extraction
                p_values=None,
            )
            rows.append(row)

        return rows

    def format_comparison_table_markdown(self, rows: List[ComparisonTableRow]) -> str:
        """Format comparison table as Markdown."""
        if not rows:
            return "No data to display."

        headers = [
            "Paper", "Year", "Cell Type", "Disease", "Stimulus", "Magnitude",
            "Channels", "TFs", "Cytokines", "Key Finding"
        ]

        # Build rows
        md_rows = []
        for row in rows:
            md_rows.append([
                f"[{row.paper_id[:8]}] {row.title}",
                str(row.year) if row.year else "—",
                row.cell_type or "—",
                row.disease_context or "—",
                row.stimulus_type or "—",
                row.stimulus_magnitude or "—",
                ", ".join(row.channels) or "—",
                ", ".join(row.transcription_factors) or "—",
                ", ".join(row.cytokines) or "—",
                row.key_finding[:100] + ("..." if len(row.key_finding) > 100 else ""),
            ])

        # Calculate column widths
        col_widths = [len(h) for h in headers]
        for row in md_rows:
            for i, cell in enumerate(row):
                col_widths[i] = max(col_widths[i], len(cell))

        # Cap widths
        col_widths = [min(w, 50) for w in col_widths]

        # Build markdown
        def fmt_row(cells):
            return "| " + " | ".join(c.ljust(w) for c, w in zip(cells, col_widths)) + " |"

        def fmt_sep():
            return "| " + " | ".join("-" * w for w in col_widths) + " |"

        lines = [fmt_row(headers), fmt_sep()]
        for row in md_rows:
            lines.append(fmt_row(row))

        return "\n".join(lines)

    async def detect_contradictions(
        self,
        papers: List[PaperMetadata],
    ) -> List[Contradiction]:
        """Detect contradictions across papers."""
        contradictions = []

        # Group by channel and cytokine
        channel_cytokine_map: Dict[tuple, List[tuple]] = {}

        for paper in papers:
            for chain in paper.causal_chains:
                channels = [t.channel.value for t in chain.transducers]
                cytokines = [c.cytokine.value for c in chain.cytokine_outputs]
                tf_activations = {tf.factor.value: tf.fold_change for tf in chain.transcription_factors}

                for channel in channels:
                    for cytokine in cytokines:
                        key = (channel, cytokine)
                        if key not in channel_cytokine_map:
                            channel_cytokine_map[key] = []
                        channel_cytokine_map[key].append((
                            str(paper.id),
                            paper.title[:80],
                            tf_activations,
                            chain.stimulus.type.value,
                            chain.cell_type.value if chain.cell_type else "unknown",
                        ))

        # Check for contradictions in each group
        for (channel, cytokine), entries in channel_cytokine_map.items():
            if len(entries) < 2:
                continue

            # Check for opposing TF activation patterns
            tf_values: Dict[str, List[float]] = {}
            for paper_id, title, tf_acts, stimulus, cell_type in entries:
                for tf, fc in tf_acts.items():
                    if fc is not None:
                        if tf not in tf_values:
                            tf_values[tf] = []
                        tf_values[tf].append(fc)

            # Look for TFs with both up and down regulation
            for tf, values in tf_values.items():
                if len(values) >= 2:
                    has_up = any(v > 1 for v in values)
                    has_down = any(v < 1 for v in values)
                    if has_up and has_down:
                        contradictions.append(Contradiction(
                            description=f"Opposing {tf} regulation for {channel}→{cytokine}",
                            papers_involved=[e[0] for e in entries],
                            channel=channel,
                            cytokine=cytokine,
                            condition=tf,
                            severity="high",
                            details={
                                "tf": tf,
                                "values": values,
                                "entries": entries,
                            }
                        ))

            # Check for contradictory cytokine direction
            cyt_directions = []
            for paper_id, title, tf_acts, stimulus, cell_type in entries:
                # Check if cytokine was measured
                for chain in next(p for p in papers if str(p.id) == paper_id).causal_chains:
                    for c_out in chain.cytokine_outputs:
                        if c_out.cytokine.value == cytokine and c_out.fold_change is not None:
                            cyt_directions.append((paper_id, c_out.fold_change))

            if len(cyt_directions) >= 2:
                has_up = any(fc > 1 for _, fc in cyt_directions)
                has_down = any(fc < 1 for _, fc in cyt_directions)
                if has_up and has_down:
                    contradictions.append(Contradiction(
                        description=f"Opposing {cytokine} regulation downstream of {channel}",
                        papers_involved=[p for p, _ in cyt_directions],
                        channel=channel,
                        cytokine=cytokine,
                        severity="high",
                        details={"directions": cyt_directions}
                    ))

        # Check for cell-type specific contradictions
        cell_type_groups: Dict[str, List[tuple]] = {}
        for paper in papers:
            ct = paper.cell_types[0].value if paper.cell_types else "unknown"
            if ct not in cell_type_groups:
                cell_type_groups[ct] = []
            for chain in paper.causal_chains:
                for t in chain.transducers:
                    for c_out in chain.cytokine_outputs:
                        if c_out.fold_change is not None:
                            cell_type_groups[ct].append((
                                str(paper.id),
                                t.channel.value,
                                c_out.cytokine.value,
                                c_out.fold_change,
                            ))

        for ct, entries in cell_type_groups.items():
            if len(entries) < 2:
                continue
            # Group by channel-cytokine
            by_pair: Dict[tuple, List[tuple]] = {}
            for paper_id, channel, cytokine, fc in entries:
                key = (channel, cytokine)
                if key not in by_pair:
                    by_pair[key] = []
                by_pair[key].append((paper_id, fc))

            for (channel, cytokine), pair_entries in by_pair.items():
                if len(pair_entries) >= 2:
                    values = [fc for _, fc in pair_entries]
                    has_up = any(v > 1 for v in values)
                    has_down = any(v < 1 for v in values)
                    if has_up and has_down:
                        contradictions.append(Contradiction(
                            description=f"Cell-type {ct}: opposing {cytokine} response to {channel}",
                            papers_involved=[p for p, _ in pair_entries],
                            channel=channel,
                            cytokine=cytokine,
                            condition=f"cell_type:{ct}",
                            severity="medium",
                            details={"cell_type": ct, "values": values}
                        ))

        logger.info(f"Detected {len(contradictions)} potential contradictions")
        return contradictions

    async def generate_literature_review(
        self,
        papers: List[PaperMetadata],
        topic: str,
        target_sections: Optional[List[str]] = None,
    ) -> List[LiteratureReviewSection]:
        """Generate a structured literature review."""

        default_sections = [
            "Introduction: Mechanosensitive Ion Channels in Joint Pathophysiology",
            "PIEZO1 in Osteoarthritis and Rheumatoid Arthritis",
            "PIEZO2 in Joint Mechanosensation and Inflammation",
            "TRPV4 as a Mechanotransducer in Synovial Fibroblasts",
            "Downstream Signaling: Calcium, NF-κB, and Cytokine Production",
            "Barometric Pressure Changes and Joint Pain Mechanisms",
            "Therapeutic Implications and Future Directions",
        ]

        sections_to_write = target_sections or default_sections
        review_sections = []

        # Build context from papers
        paper_summaries = []
        for paper in papers:
            summary_parts = [f"[{paper.pmid or paper.doi or str(paper.id)[:8]}] {paper.title}"]
            if paper.abstract:
                summary_parts.append(paper.abstract[:500])
            for chain in paper.causal_chains[:2]:
                trace = " → ".join(chain.trace_pathway())
                summary_parts.append(f"  Chain: {trace}")
            paper_summaries.append("\n".join(summary_parts))

        context = "\n\n---\n\n".join(paper_summaries)

        for section_title in sections_to_write:
            prompt = self._build_review_prompt(section_title, topic, context, papers)

            try:
                content = await self.client.complete(prompt, temperature=0.3, max_tokens=2048)

                # Extract citations from content
                citations = self._extract_citations(content, papers)

                section = LiteratureReviewSection(
                    title=section_title,
                    content=content,
                    citations=citations,
                    word_count=len(content.split()),
                )
                review_sections.append(section)

            except Exception as e:
                logger.error(f"Failed to generate section '{section_title}' via LLM: {e}")
                # Fallback: generate a structured section from paper data without LLM
                content = self._build_fallback_section(section_title, topic, papers)
                citations = self._extract_citations(content, papers)
                section = LiteratureReviewSection(
                    title=section_title,
                    content=content,
                    citations=citations,
                    word_count=len(content.split()),
                )
                review_sections.append(section)

        return review_sections

    def _build_review_prompt(
        self,
        section_title: str,
        topic: str,
        context: str,
        papers: List[PaperMetadata],
    ) -> ExtractionPrompt:
        """Build prompt for literature review section generation."""

        system = f"""You are an expert biomedical researcher writing a literature review on {topic}.
Write a well-structured, scientifically accurate section titled "{section_title}".

Guidelines:
- Use formal academic tone
- Cite papers using [PMID/DOI/ID] format from the provided context
- Synthesize findings across papers, don't just list them
- Highlight agreements, contradictions, and gaps
- Include specific quantitative data (fold-changes, p-values, magnitudes) when available
- Note cell types, disease models, and experimental conditions
- Keep to ~400-600 words per section"""

        user = f"""Section: {section_title}

Topic: {topic}

Available Papers:
{context}

Write the section "{section_title}" with proper citations."""

        return ExtractionPrompt(system=system, user=user)

    def _build_fallback_section(
        self,
        section_title: str,
        topic: str,
        papers: List[PaperMetadata],
    ) -> str:
        """Build a literature review section from paper data without LLM.

        Used as a fallback when the local Qwen endpoint is unavailable.
        """
        lines = []
        lines.append(
            f"*Note: This section was generated from paper metadata without AI assistance "
            f"(local LLM endpoint unavailable).*\n"
        )

        # Group papers by relevance to the section
        relevant_papers = []
        section_lower = section_title.lower()
        for paper in papers:
            text = f"{paper.title} {paper.abstract or ''}".lower()
            # Check if any keywords from the section title appear in the paper
            keywords = [w for w in section_lower.split() if len(w) > 3]
            if any(k in text for k in keywords):
                relevant_papers.append(paper)

        if not relevant_papers:
            relevant_papers = papers[:5]

        lines.append(f"## {section_title}\n")
        lines.append(
            f"This section covers {len(relevant_papers)} papers relevant to '{section_title}' "
            f"within the broader topic of {topic}.\n"
        )

        lines.append("### Key Papers\n")
        for paper in relevant_papers:
            cite = paper.pmid or paper.doi or str(paper.id)[:8]
            lines.append(f"- **[{cite}]** {paper.title}")
            if paper.publication_year:
                lines.append(f"  - Published: {paper.publication_year}")
            if paper.cell_types:
                lines.append(f"  - Cell types: {', '.join(c.value if hasattr(c, 'value') else str(c) for c in paper.cell_types[:3])}")
            if paper.disease_contexts:
                lines.append(f"  - Disease context: {', '.join(c.value if hasattr(c, 'value') else str(c) for c in paper.disease_contexts[:3])}")
            if paper.abstract:
                lines.append(f"  - Abstract: {paper.abstract[:300]}...")
            # Summarize causal chains
            if paper.causal_chains:
                lines.append(f"  - Causal chains: {len(paper.causal_chains)} identified")
                for chain in paper.causal_chains[:2]:
                    trace = " → ".join(chain.trace_pathway())
                    lines.append(f"    - Pathway: {trace}")
            lines.append("")

        lines.append("### Synthesis\n")
        lines.append(
            f"The papers above collectively contribute to understanding {topic}. "
            f"Common themes include mechanosensitive ion channel activation, downstream "
            f"signaling through transcription factors such as NF-κB, and cytokine-mediated "
            f"inflammatory responses in joint tissues.\n"
        )

        return "\n".join(lines)

    def _extract_citations(self, text: str, papers: List[PaperMetadata]) -> List[str]:
        """Extract citation keys from generated text."""
        citations = []
        # Look for [ID] patterns
        import re
        matches = re.findall(r'\[([A-Z0-9\.\-]{4,})\]', text)
        for match in matches:
            # Verify it matches a paper
            for paper in papers:
                if (paper.pmid and paper.pmid.startswith(match)) or \
                   (paper.doi and paper.doi.startswith(match)) or \
                   str(paper.id).startswith(match):
                    if match not in citations:
                        citations.append(match)
        return citations

    async def export_academic_markdown(
        self,
        review_sections: List[LiteratureReviewSection],
        title: str,
        authors: List[str],
        abstract: str = "",
        bibliography: Optional[List[PaperMetadata]] = None,
    ) -> str:
        """Export review as structured academic Markdown."""

        lines = []

        # Front matter
        lines.append("---")
        lines.append(f"title: \"{title}\"")
        lines.append(f"authors: {json.dumps(authors)}")
        lines.append(f"date: {datetime.utcnow().strftime('%Y-%m-%d')}")
        lines.append(f"keywords: [mechanotransduction, PIEZO1, PIEZO2, TRPV4, osteoarthritis, inflammation]")
        lines.append("---\n")

        # Abstract
        if abstract:
            lines.append("## Abstract\n")
            lines.append(abstract + "\n")

        # Table of contents
        lines.append("## Table of Contents\n")
        for i, section in enumerate(review_sections, 1):
            lines.append(f"{i}. [{section.title}](#{section.title.lower().replace(' ', '-').replace(':', '')})")
        lines.append("")

        # Sections
        for section in review_sections:
            lines.append(f"## {section.title}\n")
            lines.append(section.content + "\n")

            if section.citations:
                lines.append("**Citations:** " + ", ".join(f"[{c}]" for c in section.citations) + "\n")

        # Bibliography
        if bibliography:
            lines.append("## References\n")
            for i, paper in enumerate(bibliography, 1):
                authors_str = ", ".join(paper.authors[:3])
                if len(paper.authors) > 3:
                    authors_str += " et al."
                year = f"({paper.publication_year})" if paper.publication_year else ""
                journal = f"*{paper.journal}*" if paper.journal else ""
                pmid = f"PMID: {paper.pmid}" if paper.pmid else ""
                doi = f"DOI: {paper.doi}" if paper.doi else ""

                ref = f"{i}. {authors_str} {year}. {paper.title}. {journal}. {pmid} {doi}".strip()
                lines.append(ref)

        return "\n".join(lines)

    async def close(self):
        await self.client.close()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


# Convenience functions
async def generate_comparison_table(
    papers: List[PaperMetadata],
    focus_channels: Optional[List[ChannelType]] = None,
    focus_cytokines: Optional[List[Cytokine]] = None,
) -> str:
    """Generate and format a comparison table."""
    async with SynthesisAgent() as agent:
        rows = await agent.generate_comparison_table(papers, focus_channels, focus_cytokines)
        return agent.format_comparison_table_markdown(rows)


async def detect_contradictions(papers: List[PaperMetadata]) -> List[Contradiction]:
    """Detect contradictions across papers."""
    async with SynthesisAgent() as agent:
        return await agent.detect_contradictions(papers)


async def generate_literature_review(
    papers: List[PaperMetadata],
    topic: str = "Mechanosensitive Ion Channels in Rheumatic Conditions",
    sections: Optional[List[str]] = None,
) -> List[LiteratureReviewSection]:
    """Generate a full literature review."""
    async with SynthesisAgent() as agent:
        return await agent.generate_literature_review(papers, topic, sections)


async def export_review_markdown(
    review_sections: List[LiteratureReviewSection],
    title: str,
    authors: List[str],
    abstract: str = "",
    bibliography: Optional[List[PaperMetadata]] = None,
) -> str:
    """Export review to academic Markdown."""
    async with SynthesisAgent() as agent:
        return await agent.export_academic_markdown(
            review_sections, title, authors, abstract, bibliography
        )
