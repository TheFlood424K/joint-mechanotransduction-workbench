"""Calculation utility to isolate pressure transduction from HIF factors.

Phase 3 implementation: Provides mathematical formulas and computation
utilities to decompose pathway outputs into mechanical vs hypoxia-driven
components. Key capability: barometric pressure → joint pain analysis
that isolates mechanical pressure transduction from HIF-1α-mediated effects.
"""

from __future__ import annotations
from typing import List, Dict, Any, Optional, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum
import math
from loguru import logger

from mechanotransduction_workbench.core.models import (
    CausalChain, StimulusType, ChannelType, TranscriptionFactor, Cytokine,
    DiseaseContext, CellType,
)
from mechanotransduction_workbench.ai.pathway_tracer import (
    MechanotransductionPathway, PressurePathwayTracer, TraceResult,
    PRESSURE_PATHWAY_TARGETS, PRESSURE_CYTOKINE_TARGETS,
)


# ─── Isolation model definition ───────────────────────────────────────────────

class RegulationType(str, Enum):
    """Source of gene regulation."""
    MECHANICAL = "mechanical"
    HYPoxia = "hypoxia"
    HIF = "hif"
    INFLAMMATORY = "inflammatory"
    UNKNOWN = "unknown"


@dataclass
class RegulationComponent:
    """A single regulatory component in the isolation model."""
    name: str
    type: RegulationType
    weight: float  # 0-1, how strongly this component drives the output
    hif_independence: float  # 0-1, how independent from HIF (1 = fully mechanical)
    references: List[str] = field(default_factory=list)


@dataclass
class IsolationResult:
    """Result of decomposing a cytokine output into mechanical vs HIF components."""
    cytokine: str
    total_fold_change: float
    mechanical_component: float
    hif_component: float
    mechanical_proportion: float  # 0-1
    hif_proportion: float  # 0-1
    confidence: str  # "high", "medium", "low"
    details: Dict[str, Any] = field(default_factory=dict)


# ─── Component definitions for the isolation model ────────────────────────────

MECHANICAL_COMPONENTS: List[RegulationComponent] = [
    # Channels
    RegulationComponent("PIEZO1", RegulationType.MECHANICAL, 0.95, 0.98,
                        references=["evidence from pressure drop studies"]),
    RegulationComponent("PIEZO2", RegulationType.MECHANICAL, 0.90, 0.95,
                        references=["evidence from barometric pressure studies"]),
    RegulationComponent("TRPV4", RegulationType.MECHANICAL, 0.85, 0.85,
                        references=["evidence from mechanical loading studies"]),

    # Mechanical signals
    RegulationComponent("Ca2+_influx", RegulationType.MECHANICAL, 0.90, 0.80,
                        references=["calcium influx downstream of PIEZO channels"]),
    RegulationComponent("MAPK", RegulationType.MECHANICAL, 0.75, 0.60,
                        references=["mechanically activated MAPK pathway"]),
    RegulationComponent("RHO_GTPASE", RegulationType.MECHANICAL, 0.70, 0.55,
                        references=["mechanotransduction via Rho kinase"]),

    # Mechanical TFs (NF-κB can be both mechanical and HIF, but we consider the mechanical component)
    RegulationComponent("NF-κB_mechanical", RegulationType.MECHANICAL, 0.80, 0.70,
                        references=["NF-κB activation via calcium/calcineurin pathway"]),
    RegulationComponent("AP-1", RegulationType.MECHANICAL, 0.75, 0.65,
                        references=["AP-1 activation via MAPK cascade"]),
    RegulationComponent("YAP/TAZ", RegulationType.MECHANICAL, 0.75, 0.50,
                        references=["YAP/TAZ mechanical activation via cytoskeleton"]),
]

HIF_COMPONENTS: List[RegulationComponent] = [
    RegulationComponent("HIF-1α", RegulationType.HIF, 0.95, 0.10,
                        references=["hypoxia-inducible factor-1 alpha"]),
    RegulationComponent("HIF-1α_stabilization", RegulationType.HYPoxia, 0.90, 0.05,
                        references=["hypoxia-induced HIF-1α stabilization"]),
    RegulationComponent("STAT3_hypoxia", RegulationType.HYPoxia, 0.70, 0.20,
                        references=["STAT3 activation in hypoxia"]),
    RegulationComponent("HIF_target_genes", RegulationType.HIF, 0.90, 0.10,
                        references=["HIF downstream targets"]),
]

# Cytokine classification: is it primarily mechanically regulated vs HIF-regulated?
CYTOKINE_CLASSIFICATION: Dict[str, Dict[str, float]] = {
    "IL-6": {"mechanical": 0.80, "hif": 0.30},
    "IL-1β": {"mechanical": 0.85, "hif": 0.20},
    "TNF-α": {"mechanical": 0.75, "hif": 0.25},
    "IL-17": {"mechanical": 0.70, "hif": 0.35},
    "COX-2": {"mechanical": 0.85, "hif": 0.40},
    "PGE2": {"mechanical": 0.80, "hif": 0.30},
    "MMP-1": {"mechanical": 0.65, "hif": 0.45},
    "MMP-3": {"mechanical": 0.60, "hif": 0.40},
    "MMP-13": {"mechanical": 0.70, "hif": 0.50},
    "CCL2": {"mechanical": 0.60, "hif": 0.50},
    "CXCL8": {"mechanical": 0.50, "hif": 0.60},
    "IL-10": {"mechanical": 0.40, "hif": 0.65},
    "TGF-β": {"mechanical": 0.45, "hif": 0.70},
    "IL-23": {"mechanical": 0.55, "hif": 0.40},
    "IL-2": {"mechanical": 0.60, "hif": 0.30},
}


class HIFIsolationCalculator:
    """Calculates the proportion of cytokine regulation attributable to
    mechanical vs HIF/hypoxia-driven pathways.

    Uses a weighted model based on:
    1. Direct evidence of mechanical regulation (channel/TF presence)
    2. HIF-1α pathway involvement
    3. Cytokine-specific classification weights
    4. Known pathway interaction factors

    Formula:
        mech_strength = sum(channel_weights) * hif_independence(channel)
                      + tf_mechanical_weight * tf_hif_independence
        hif_strength = hif_component_weight * hif_proportion_in_pathway
        mechanical_proportion = mech_strength / (mech_strength + hif_strength)
    """

    def __init__(
        self,
        mechanical_components: Optional[List[RegulationComponent]] = None,
        hif_components: Optional[List[RegulationComponent]] = None,
        cytokine_classification: Optional[Dict[str, Dict[str, float]]] = None,
    ):
        self.mechanical_components = mechanical_components or MECHANICAL_COMPONENTS
        self.hif_components = hif_components or HIF_COMPONENTS
        self.cytokine_classification = cytokine_classification or CYTOKINE_CLASSIFICATION
        self._mech_lookup = {c.name: c for c in self.mechanical_components}
        self._hif_lookup = {c.name: c for c in self.hif_components}

    def isolate_pressure_transduction(
        self,
        fold_change: float,
        channels: List[str],
        tfs: List[str],
        signals: List[str],
        cytokine: str,
        hif_tf_present: bool = False,
        hif_tf_fold_change: Optional[float] = None,
    ) -> IsolationResult:
        """Isolate mechanical pressure transduction from HIF factors.

        Args:
            fold_change: Observed fold change of the cytokine
            channels: List of mechanosensitive channel names involved
            tfs: List of transcription factor names involved
            signals: List of intracellular signal names involved
            cytokine: Target cytokine name
            hif_tf_present: Whether HIF-1α was observed
            hif_tf_fold_change: Fold change of HIF-1α if present

        Returns:
            IsolationResult with decomposed mechanical/HIF contributions
        """
        # Calculate mechanical strength
        mech_strength = 0.0
        mech_contributions = []

        for ch in channels:
            comp = self._mech_lookup.get(ch)
            if comp:
                contribution = comp.weight * comp.hif_independence
                mech_strength += contribution
                mech_contributions.append({"channel": ch, "weight": comp.weight, "contribution": contribution})

        for sig in signals:
            comp = self._mech_lookup.get(sig)
            if comp:
                contribution = comp.weight * comp.hif_independence
                mech_strength += contribution
                mech_contributions.append({"signal": sig, "weight": comp.weight, "contribution": contribution})

        for tf in tfs:
            # Check mechanical TF component
            mech_tf_name = f"{tf}_mechanical"
            comp = self._mech_lookup.get(mech_tf_name)
            if not comp:
                # Try matching by name
                for mc in self.mechanical_components:
                    if mc.name.startswith(tf):
                        comp = mc
                        break

            if comp:
                contribution = comp.weight * comp.hif_independence
                mech_strength += contribution
                mech_contributions.append({"tf": tf, "weight": comp.weight, "contribution": contribution})

        # Calculate HIF strength
        hif_strength = 0.0
        hif_contributions = []

        if hif_tf_present:
            hif_comp = self._hif_lookup.get("HIF-1α")
            if hif_comp:
                hif_strength += hif_comp.weight * (1.0 - hif_comp.hif_independence)
                # Scale by HIF-1α fold change if available
                if hif_tf_fold_change:
                    hif_strength *= min(hif_tf_fold_change / 2.0, 2.0)  # cap at 2x
                hif_contributions.append({"hif_tf": "HIF-1α", "weight": hif_comp.weight})

        # Add cytokine-specific HIF component
        cyt_class = self.cytokine_classification.get(cytokine, {})
        hif_prop = cyt_class.get("hif", 0.5)
        if hif_tf_present or hif_prop > 0:
            hif_strength += hif_prop * 0.5  # base HIF contribution from cytokine classification

        mech_prop = cyt_class.get("mechanical", 0.7)

        # Combine evidence-based and classification-based weights
        total_mech = mech_strength + mech_prop * 0.5
        total_hif = hif_strength + hif_prop * 0.5

        # Normalize to proportions
        total = total_mech + total_hif
        if total == 0:
            # Default: assume 80% mechanical, 20% HIF if no HIF TF detected
            mech_prop_final = 0.80 if not hif_tf_present else 0.60
            hif_prop_final = 1.0 - mech_prop_final
        else:
            mech_prop_final = total_mech / total
            hif_prop_final = total_hif / total

        # Clamp HIF proportion to avoid extremes when HIF TF not detected
        if not hif_tf_present:
            hif_prop_final = min(hif_prop_final, 0.30)
            mech_prop_final = 1.0 - hif_prop_final

        # Compute absolute contributions
        mechanical_fc = fold_change * mech_prop_final
        hif_fc = fold_change * hif_prop_final

        # Determine confidence
        evidence_count = len(mech_contributions) + len(hif_contributions)
        if evidence_count >= 3:
            confidence = "high"
        elif evidence_count >= 1:
            confidence = "medium"
        else:
            confidence = "low"

        return IsolationResult(
            cytokine=cytokine,
            total_fold_change=round(fold_change, 3),
            mechanical_component=round(mechanical_fc, 3),
            hif_component=round(hif_fc, 3),
            mechanical_proportion=round(mech_prop_final, 3),
            hif_proportion=round(hif_prop_final, 3),
            confidence=confidence,
            details={
                "mechanical_contributions": mech_contributions,
                "hif_contributions": hif_contributions,
                "cytokine_classification": cyt_class,
                "evidence_count": evidence_count,
                "total_mech_score": round(total_mech, 3),
                "total_hif_score": round(total_hif, 3),
            },
        )

    def isolate_chain(
        self,
        chain: CausalChain,
        cytokine_index: int = 0,
    ) -> IsolationResult:
        """Run isolation on a single causal chain's cytokine output."""
        channels = [t.channel.value for t in chain.transducers]
        tfs = [tf.factor.value for tf in chain.transcription_factors]
        signals = [s.signal_type for s in chain.intracellular_signals]

        hif_tf_present = any(tf.factor == TranscriptionFactor.HIF1A for tf in chain.transcription_factors)
        hif_tf = next((tf for tf in chain.transcription_factors if tf.factor == TranscriptionFactor.HIF1A), None)
        hif_fc = hif_tf.fold_change if hif_tf else None

        if cytokine_index < len(chain.cytokine_outputs):
            cyt = chain.cytokine_outputs[cytokine_index]
            return self.isolate_pressure_transduction(
                fold_change=cyt.fold_change or 0.0,
                channels=channels,
                tfs=tfs,
                signals=signals,
                cytokine=cyt.cytokine.value,
                hif_tf_present=hif_tf_present,
                hif_tf_fold_change=hif_fc,
            )

        return IsolationResult(
            cytokine="unknown",
            total_fold_change=0.0,
            mechanical_component=0.0,
            hif_component=0.0,
            mechanical_proportion=0.5,
            hif_proportion=0.5,
            confidence="low",
        )

    def isolate_multiple_chains(
        self,
        chains: List[CausalChain],
    ) -> List[IsolationResult]:
        """Run isolation analysis across multiple chains."""
        results = []
        for chain in chains:
            for i in range(len(chain.cytokine_outputs)):
                result = self.isolate_chain(chain, cytokine_index=i)
                results.append(result)
        return results

    def compute_pressure_pain_index(
        self,
        isolation_results: List[IsolationResult],
        stimulus_type: StimulusType = StimulusType.BAROMETRIC_PRESSURE_DROP,
    ) -> float:
        """Compute a composite index of pressure-mediated pain potential.

        Higher values indicate greater contribution of mechanical transduction
        to inflammatory pain (vs HIF-driven inflammation).

        Formula: avg(mechanical_proportion * log(fold_change + 1)) for all results
        """
        if not isolation_results:
            return 0.0

        scores = []
        for r in isolation_results:
            if r.total_fold_change > 0:
                score = r.mechanical_proportion * math.log(r.total_fold_change + 1)
                scores.append(score)

        if not scores:
            return 0.0

        return round(sum(scores) / len(scores), 4)


# ─── Convenience functions ────────────────────────────────────────────────────

_calculator: Optional[HIFIsolationCalculator] = None


def get_isolation_calculator() -> HIFIsolationCalculator:
    """Get or create global HIF isolation calculator."""
    global _calculator
    if _calculator is None:
        _calculator = HIFIsolationCalculator()
    return _calculator


def isolate_from_chain(
    chain: CausalChain,
    calculator: Optional[HIFIsolationCalculator] = None,
) -> List[IsolationResult]:
    """Convenience: isolate mechanical vs HIF contributions from a single chain."""
    calc = calculator or get_isolation_calculator()
    return calc.isolate_multiple_chains([chain])


def isolate_from_chains(
    chains: List[CausalChain],
    calculator: Optional[HIFIsolationCalculator] = None,
) -> List[IsolationResult]:
    """Convenience: isolate mechanical vs HIF contributions from multiple chains."""
    calc = calculator or get_isolation_calculator()
    return calc.isolate_multiple_chains(chains)


def compute_pressure_pain_index(
    chains: List[CausalChain],
    calculator: Optional[HIFIsolationCalculator] = None,
) -> float:
    """Compute the pressure pain index from causal chains.

    A high index indicates that inflammatory cytokine production is
    predominantly driven by mechanical (pressure) transduction rather
    than HIF/hypoxia pathways.
    """
    calc = calculator or get_isolation_calculator()
    results = calc.isolate_multiple_chains(chains)
    return calc.compute_pressure_pain_index(results)
