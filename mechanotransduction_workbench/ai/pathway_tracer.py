"""Mathematical/deterministic pathway tracing for mechanotransduction signaling.

Phase 3 implementation: Models signal progression from mechanical stimuli
through ion channels, intracellular signals, transcription factors,
to cytokine outputs. Includes pathway probability scoring, signal
amplification factors, and quantitative modeling.
"""

from __future__ import annotations
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict
import math
import json
from loguru import logger

from mechanotransduction_workbench.core.models import (
    CausalChain, Stimulus, Transducer, IntracellularSignal,
    TranscriptionFactorActivation, CytokineOutput,
    StimulusType, ChannelType, CellType, TranscriptionFactor,
    Cytokine, DiseaseContext,
)


# ─── Pathway component categories ─────────────────────────────────────────────

class ComponentType(str, Enum):
    STIMULUS = "stimulus"
    CHANNEL = "channel"
    SIGNAL = "signal"
    TRANSCRIPTION_FACTOR = "transcription_factor"
    CYTOKINE = "cytokine"


@dataclass
class PathwayComponent:
    """A node in the mechanotransduction pathway graph."""
    component_type: ComponentType
    name: str
    identifiers: List[str] = field(default_factory=list)  # aliases, gene names, etc.
    weight: float = 1.0  # base probability/weight of this component being involved


@dataclass
class PathwayEdge:
    """An edge connecting two pathway components with a transition probability."""
    source: str
    target: str
    interaction_type: str  # "activates", "inhibits", "binds", "modulates"
    transition_probability: float = 1.0
    evidence_count: int = 0  # number of papers supporting this edge


@dataclass
class PathwayTrace:
    """A computed path through the pathway graph."""
    components: List[str] = field(default_factory=list)
    edges: List[Tuple[str, str, str]] = field(default_factory=list)  # (source, target, interaction)
    total_probability: float = 0.0
    amplification_factor: float = 1.0
    cytokine_output: List[str] = field(default_factory=list)
    notes: Optional[str] = None


# ─── Core pathway graph definition ───────────────────────────────────────────

class MechanotransductionPathway:
    """
    Deterministic pathway graph for mechanotransduction signaling.

    Models the flow: Stimulus → Channel → Signal → TF → Cytokine

    Uses evidence-based transition probabilities derived from the paper corpus.
    """

    # Default component definitions with weights
    DEFAULT_COMPONENTS = [
        # Stimuli
        PathwayComponent(ComponentType.STIMULUS, "mechanical_loading", ["mechanical_loading", "mechanical"], 0.9),
        PathwayComponent(ComponentType.STIMULUS, "fluid_shear_stress", ["fluid_shear_stress", "shear"], 0.8),
        PathwayComponent(ComponentType.STIMULUS, "cyclic_strain", ["cyclic_strain", "strain"], 0.8),
        PathwayComponent(ComponentType.STIMULUS, "barometric_pressure_drop", ["barometric_pressure_drop", "pressure"], 0.95),
        PathwayComponent(ComponentType.STIMULUS, "static_compression", ["static_compression", "compression"], 0.85),

        # Channels
        PathwayComponent(ComponentType.CHANNEL, "PIEZO1", ["PIEZO1", "Piezo1"], 0.95),
        PathwayComponent(ComponentType.CHANNEL, "PIEZO2", ["PIEZO2", "Piezo2"], 0.95),
        PathwayComponent(ComponentType.CHANNEL, "TRPV4", ["TRPV4", "Trpv4"], 0.98),
        PathwayComponent(ComponentType.CHANNEL, "TRPV1", ["TRPV1"], 0.7),
        PathwayComponent(ComponentType.CHANNEL, "TRPA1", ["TRPA1"], 0.6),
        PathwayComponent(ComponentType.CHANNEL, "TRPC1", ["TRPC1"], 0.7),
        PathwayComponent(ComponentType.CHANNEL, "TRPC6", ["TRPC6"], 0.7),

        # Intracellular signals
        PathwayComponent(ComponentType.SIGNAL, "Ca2+_influx", ["Ca2+_influx", "calcium influx", "Ca2+"], 0.9),
        PathwayComponent(ComponentType.SIGNAL, "Ca2+_release", ["Ca2+_release", "calcium release"], 0.8),
        PathwayComponent(ComponentType.SIGNAL, "ROS", ["ROS", "reactive oxygen species"], 0.75),
        PathwayComponent(ComponentType.SIGNAL, "MAPK", ["MAPK", "ERK", "p38"], 0.85),
        PathwayComponent(ComponentType.SIGNAL, "PI3K_AKT", ["PI3K_AKT", "AKT", "PI3K"], 0.8),
        PathwayComponent(ComponentType.SIGNAL, "RHO_GTPASE", ["RHO_GTPASE", "RhoA", "Rho kinase"], 0.7),

        # Transcription factors
        PathwayComponent(ComponentType.TRANSCRIPTION_FACTOR, "NF-κB", ["NF-κB", "NF-kB", "NFKB", "nuclear factor", "NFkappaB"], 0.95),
        PathwayComponent(ComponentType.TRANSCRIPTION_FACTOR, "AP-1", ["AP-1", "c-Jun", "c-Fos"], 0.85),
        PathwayComponent(ComponentType.TRANSCRIPTION_FACTOR, "STAT3", ["STAT3"], 0.75),
        PathwayComponent(ComponentType.TRANSCRIPTION_FACTOR, "HIF-1α", ["HIF-1α", "HIF1A", "hypoxia", "HIF1alpha"], 0.9),
        PathwayComponent(ComponentType.TRANSCRIPTION_FACTOR, "YAP/TAZ", ["YAP/TAZ", "YAP", "TAZ"], 0.7),
        PathwayComponent(ComponentType.TRANSCRIPTION_FACTOR, "NFAT", ["NFAT"], 0.65),
        PathwayComponent(ComponentType.TRANSCRIPTION_FACTOR, "CREB", ["CREB"], 0.6),

        # Cytokines
        PathwayComponent(ComponentType.CYTOKINE, "IL-6", ["IL-6", "Interleukin-6"], 0.95),
        PathwayComponent(ComponentType.CYTOKINE, "IL-1β", ["IL-1β", "IL1B", "Interleukin-1", "IL1beta"], 0.9),
        PathwayComponent(ComponentType.CYTOKINE, "TNF-α", ["TNF-α", "TNF", "TNFa", "TNFalpha"], 0.9),
        PathwayComponent(ComponentType.CYTOKINE, "IL-17", ["IL-17", "Interleukin-17"], 0.8),
        PathwayComponent(ComponentType.CYTOKINE, "IL-23", ["IL-23"], 0.7),
        PathwayComponent(ComponentType.CYTOKINE, "COX-2", ["COX-2", "PTGS2", "COX2"], 0.85),
        PathwayComponent(ComponentType.CYTOKINE, "PGE2", ["PGE2", "prostaglandin E2"], 0.8),
        PathwayComponent(ComponentType.CYTOKINE, "MMP-1", ["MMP-1", "MMP1"], 0.75),
        PathwayComponent(ComponentType.CYTOKINE, "MMP-3", ["MMP-3", "MMP3"], 0.75),
        PathwayComponent(ComponentType.CYTOKINE, "MMP-13", ["MMP-13", "MMP13"], 0.8),
        PathwayComponent(ComponentType.CYTOKINE, "IL-10", ["IL-10", "Interleukin-10"], 0.7),
        PathwayComponent(ComponentType.CYTOKINE, "TGF-β", ["TGF-β", "TGFB"], 0.7),
        PathwayComponent(ComponentType.CYTOKINE, "CCL2", ["CCL2", "MCP-1"], 0.65),
        PathwayComponent(ComponentType.CYTOKINE, "CXCL8", ["CXCL8", "IL-8"], 0.7),
    ]

    # Default transition probabilities (evidence-based priors)
    DEFAULT_TRANSITIONS = [
        # Stimulus → Channel
        PathwayEdge("mechanical_loading", "PIEZO1", "activates", 0.85),
        PathwayEdge("mechanical_loading", "TRPV4", "activates", 0.80),
        PathwayEdge("mechanical_loading", "PIEZO2", "activates", 0.75),
        PathwayEdge("fluid_shear_stress", "PIEZO1", "activates", 0.90),
        PathwayEdge("fluid_shear_stress", "TRPV4", "activates", 0.75),
        PathwayEdge("fluid_shear_stress", "PIEZO2", "activates", 0.65),
        PathwayEdge("cyclic_strain", "PIEZO1", "activates", 0.85),
        PathwayEdge("cyclic_strain", "PIEZO2", "activates", 0.80),
        PathwayEdge("cyclic_strain", "TRPV4", "activates", 0.70),
        PathwayEdge("barometric_pressure_drop", "PIEZO1", "activates", 0.90),
        PathwayEdge("barometric_pressure_drop", "PIEZO2", "activates", 0.85),
        PathwayEdge("static_compression", "TRPV4", "activates", 0.85),
        PathwayEdge("static_compression", "PIEZO1", "activates", 0.80),

        # Channel → Signal
        PathwayEdge("PIEZO1", "Ca2+_influx", "activates", 0.95),
        PathwayEdge("PIEZO1", "ROS", "activates", 0.6),
        PathwayEdge("PIEZO2", "Ca2+_influx", "activates", 0.95),
        PathwayEdge("PIEZO2", "MAPK", "activates", 0.7),
        PathwayEdge("TRPV4", "Ca2+_influx", "activates", 0.95),
        PathwayEdge("TRVA1", "Ca2+_influx", "activates", 0.90),
        PathwayEdge("TRPA1", "Ca2+_influx", "activates", 0.85),
        PathwayEdge("TRPC1", "Ca2+_release", "activates", 0.80),
        PathwayEdge("TRPC6", "Ca2+_influx", "activates", 0.85),
        PathwayEdge("Ca2+_influx", "MAPK", "activates", 0.75),
        PathwayEdge("Ca2+_influx", "PI3K_AKT", "activates", 0.70),
        PathwayEdge("Ca2+_influx", "RHO_GTPASE", "activates", 0.65),

        # Signal → TF
        PathwayEdge("Ca2+_influx", "NF-κB", "activates", 0.85),
        PathwayEdge("Ca2+_influx", "NFAT", "activates", 0.90),
        PathwayEdge("Ca2+_influx", "CREB", "activates", 0.70),
        PathwayEdge("MAPK", "AP-1", "activates", 0.95),
        PathwayEdge("MAPK", "NF-κB", "activates", 0.80),
        PathwayEdge("MAPK", "STAT3", "activates", 0.65),
        PathwayEdge("PI3K_AKT", "NF-κB", "activates", 0.80),
        PathwayEdge("PI3K_AKT", "STAT3", "activates", 0.75),
        PathwayEdge("PI3K_AKT", "HIF-1α", "activates", 0.85),
        PathwayEdge("ROS", "NF-κB", "activates", 0.80),
        PathwayEdge("ROS", "HIF-1α", "stabilizes", 0.75),
        PathwayEdge("RHO_GTPASE", "YAP/TAZ", "activates", 0.80),
        PathwayEdge("RHO_GTPASE", "NF-κB", "activates", 0.60),

        # TF → Cytokine
        PathwayEdge("NF-κB", "IL-6", "activates", 0.95),
        PathwayEdge("NF-κB", "IL-1β", "activates", 0.90),
        PathwayEdge("NF-κB", "TNF-α", "activates", 0.95),
        PathwayEdge("NF-κB", "IL-17", "activates", 0.70),
        PathwayEdge("NF-κB", "COX-2", "activates", 0.85),
        PathwayEdge("NF-κB", "MMP-1", "activates", 0.75),
        PathwayEdge("NF-κB", "MMP-3", "activates", 0.75),
        PathwayEdge("NF-κB", "MMP-13", "activates", 0.80),
        PathwayEdge("NF-κB", "CCL2", "activates", 0.70),
        PathwayEdge("NF-κB", "CXCL8", "activates", 0.70),
        PathwayEdge("AP-1", "IL-6", "activates", 0.80),
        PathwayEdge("AP-1", "MMP-1", "activates", 0.85),
        PathwayEdge("AP-1", "MMP-13", "activates", 0.80),
        PathwayEdge("AP-1", "COX-2", "activates", 0.75),
        PathwayEdge("STAT3", "IL-6", "activates", 0.90),
        PathwayEdge("STAT3", "IL-17", "activates", 0.75),
        PathwayEdge("STAT3", "IL-23", "activates", 0.65),
        PathwayEdge("STAT3", "IL-10", "activates", 0.70),
        PathwayEdge("HIF-1α", "IL-6", "activates", 0.70),
        PathwayEdge("HIF-1α", "TGF-β", "activates", 0.65),
        PathwayEdge("HIF-1α", "VEGF", "activates", 0.80),
        PathwayEdge("YAP/TAZ", "IL-6", "activates", 0.60),
        PathwayEdge("NFAT", "IL-2", "activates", 0.80),
        PathwayEdge("NFAT", "TNF-α", "activates", 0.60),
        PathwayEdge("CREB", "IL-10", "activates", 0.75),
        PathwayEdge("COX-2", "PGE2", "produces", 0.95),
    ]

    def __init__(self):
        self.components: Dict[str, PathwayComponent] = {}
        self.edges: Dict[Tuple[str, str], PathwayEdge] = {}
        self.adjacency: Dict[str, List[str]] = defaultdict(list)

        # Initialize with defaults
        self._load_defaults()

    def _load_defaults(self):
        """Load default components and edges."""
        for comp in self.DEFAULT_COMPONENTS:
            # Store by canonical name
            self.components[comp.name] = comp
            # Store lowercase version for case-insensitive lookup
            self.components[comp.name.lower()] = comp
            for ident in comp.identifiers:
                if ident not in self.components:
                    self.components[ident] = comp
                # Also store lowercase
                self.components[ident.lower()] = comp

        for edge in self.DEFAULT_TRANSITIONS:
            self.edges[(edge.source, edge.target)] = edge
            self.adjacency[edge.source].append(edge.target)
            # Also store lowercase key for case-insensitive lookup
            self.edges[(edge.source.lower(), edge.target.lower())] = edge
            self.adjacency[edge.source.lower()].append(edge.target.lower())

        logger.info(f"Pathway graph loaded: {len(self.components)} components, {len(self.edges)} edges")

    def update_from_chains(self, chains: List[CausalChain]):
        """Update transition probabilities based on evidence from extracted chains."""
        for chain in chains:
            # Extract component names from chain
            components = self._chain_to_components(chain)

            # Update edges between consecutive components
            for i in range(len(components) - 1):
                source = components[i]
                target = components[i + 1]
                edge_key = (source, target)

                if edge_key in self.edges:
                    edge = self.edges[edge_key]
                    edge.evidence_count += 1
                    # Update transition probability using Bayesian updating
                    n = edge.evidence_count
                    if n > 0:
                        # Weight observed evidence with prior
                        edge.transition_probability = (
                            (n * 1.0 + (n - 1) * edge.transition_probability) / n
                        ) if n > 1 else 1.0
                else:
                    # New edge observed
                    self.edges[edge_key] = PathwayEdge(
                        source=source, target=target,
                        interaction_type="activates",
                        transition_probability=1.0,
                        evidence_count=1
                    )
                    self.adjacency[source].append(target)

        logger.info(f"Pathway updated with {len(chains)} chains")

    def _chain_to_components(self, chain: CausalChain) -> List[str]:
        """Convert a CausalChain to ordered component names."""
        components = []

        # Stimulus
        if chain.stimulus:
            components.append(chain.stimulus.type.value)

        # Transducers (channels)
        for t in chain.transducers:
            components.append(t.channel.value)

        # Signals
        for s in chain.intracellular_signals:
            components.append(s.signal_type)

        # Transcription factors
        for tf in chain.transcription_factors:
            components.append(tf.factor.value)

        # Cytokines
        for c in chain.cytokine_outputs:
            components.append(c.cytokine.value)

        return components

    def trace_pathway(
        self,
        start: str,
        end: str,
        min_probability: float = 0.3,
        max_depth: int = 10,
    ) -> List[PathwayTrace]:
        """Find all paths from start to end component with probability threshold.

        Uses a depth-first search with probability multiplication.
        """
        # Normalize to lowercase for case-insensitive lookup
        start_lower = start.lower()
        end_lower = end.lower()
        traces = []
        self._dfs_trace(start_lower, end_lower, [start_lower], [], 1.0, min_probability, max_depth, traces)

        # Normalize edge keys back to canonical names for output
        normalized_traces = []
        for trace in traces:
            canonical_components = []
            for comp in trace.components:
                if comp in self.components:
                    canonical_components.append(self.components[comp].name)
                else:
                    canonical_components.append(comp)
            trace.components = canonical_components
            normalized_traces.append(trace)

        return normalized_traces

    def _dfs_trace(
        self,
        current: str,
        target: str,
        visited: List[str],
        edge_list: List[Tuple[str, str, str]],
        prob: float,
        min_prob: float,
        max_depth: int,
        results: List[PathwayTrace],
    ):
        """Depth-first search for pathway traces."""
        if len(visited) > max_depth:
            return

        if prob < min_prob:
            return

        if current == target:
            trace = PathwayTrace(
                components=visited.copy(),
                edges=edge_list.copy(),
                total_probability=prob,
            )
            results.append(trace)
            return

        for next_comp in self.adjacency.get(current.lower(), []):
            if next_comp in visited:
                continue  # avoid cycles

            edge_key = (current, next_comp)
            if edge_key in self.edges:
                edge = self.edges[edge_key]
                new_prob = prob * edge.transition_probability
                new_edges = edge_list + [(current, next_comp, edge.interaction_type)]

                self._dfs_trace(
                    next_comp, target, visited + [next_comp],
                    edge_list=new_edges,
                    prob=new_prob, min_prob=min_prob, max_depth=max_depth,
                    results=results,
                )

    def compute_pathway_probability(
        self,
        stimulus: str,
        channel: str,
        signal: Optional[str],
        tf: str,
        cytokine: str,
    ) -> Tuple[float, List[Tuple[str, str, str]]]:
        """Compute the probability of a specific pathway: stimulus → channel → signal → TF → cytokine."""
        path = [stimulus, channel]
        if signal:
            path.append(signal)
        path.extend([tf, cytokine])

        # Normalize each component to its canonical name
        canonical_path = []
        for comp_name in path:
            comp = self.components.get(comp_name.lower())
            if comp:
                canonical_path.append(comp.name)
            else:
                canonical_path.append(comp_name)

        total_prob = 1.0
        edges = []

        for i in range(len(canonical_path) - 1):
            edge = self.edges.get((canonical_path[i], canonical_path[i + 1]))
            if edge:
                total_prob *= edge.transition_probability
                edges.append((canonical_path[i], canonical_path[i + 1], edge.interaction_type))
            else:
                # Unknown edge
                total_prob *= 0.1  # penalize unknown connections

        return total_prob, edges

    def get_amplification_factor(
        self,
        stimulus_type: str,
        cytokine: str,
    ) -> float:
        """Estimate signal amplification factor from stimulus to cytokine output.

        Based on biological literature values for typical signaling cascades.
        """
        # Base amplification per step (typical for biochemical cascades)
        step_amplification = {
            "Ca2+_influx": 2.0,  # calcium signals amplify
            "MAPK": 3.0,         # kinase cascade amplification
            "PI3K_AKT": 2.5,
            "ROS": 1.5,          # moderate amplification
            "RHO_GTPASE": 2.0,
        }

        # Amplification from stimulus to cytokine
        # Simplified model: amplifier = sum of step amplifiers along path
        traces = self.trace_pathway(stimulus_type, cytokine, min_probability=0.1)

        if not traces:
            return 1.0

        # Use the highest probability path for amplification calculation
        best_trace = max(traces, key=lambda t: t.total_probability)
        amplification = 1.0

        for component in best_trace.components:
            if component in step_amplification:
                amplification *= step_amplification[component]

        return amplification

    def get_pathway_from_chain(self, chain: CausalChain) -> PathwayTrace:
        """Convert a CausalChain to a PathwayTrace with computed probability."""
        components = self._chain_to_components(chain)

        edges = []
        total_prob = 1.0

        for i in range(len(components) - 1):
            edge = self.edges.get((components[i], components[i + 1]))
            if edge:
                total_prob *= edge.transition_probability
                edges.append((components[i], components[i + 1], edge.interaction_type))
            else:
                total_prob *= 0.1  # unknown connection

        # Compute amplification
        amplification = 1.0
        for comp in components:
            if comp in {"Ca2+_influx", "MAPK", "PI3K_AKT", "ROS", "RHO_GTPASE"}:
                factor = {"Ca2+_influx": 2.0, "MAPK": 3.0, "PI3K_AKT": 2.5,
                         "ROS": 1.5, "RHO_GTPASE": 2.0}
                amplification *= factor[comp]

        cytokines = [c.cytokine.value for c in chain.cytokine_outputs]

        trace = PathwayTrace(
            components=components,
            edges=edges,
            total_probability=total_prob,
            amplification_factor=amplification,
            cytokine_output=cytokines,
        )

        return trace


# ─── Pressure → cytokine canonical pathway ─────────────────────────────────────

# The Phase 3 target pathway: pressure → NF-κB → inflammatory cytokines
PRESSURE_PATHWAY_TARGETS = {
    "barometric_pressure_drop": {
        "channels": ["PIEZO1", "PIEZO2"],
        "signals": ["Ca2+_influx", "MAPK", "ROS"],
        "tfs": ["NF-κB", "AP-1"],
        "cytokines": ["IL-6", "TNF-α", "IL-1β", "COX-2", "PTGS2", "PGE2"],
    },
    "mechanical_loading": {
        "channels": ["PIEZO1", "TRPV4"],
        "signals": ["Ca2+_influx", "MAPK", "PI3K_AKT"],
        "tfs": ["NF-κB", "AP-1", "YAP/TAZ"],
        "cytokines": ["IL-6", "TNF-α", "COX-2", "PGE2", "MMP-1", "MMP-13"],
    },
    "fluid_shear_stress": {
        "channels": ["PIEZO1", "TRPV4"],
        "signals": ["Ca2+_influx", "MAPK", "NOX/ROS"],
        "tfs": ["NF-κB", "AP-1", "YAP/TAZ"],
        "cytokines": ["IL-6", "IL-8", "COX-2", "PGE2"],
    },
    "cyclic_strain": {
        "channels": ["PIEZO1", "PIEZO2", "TRPV4"],
        "signals": ["Ca2+_influx", "MAPK"],
        "tfs": ["NF-κB", "AP-1", "STAT3"],
        "cytokines": ["IL-6", "TNF-α", "MMP-1", "MMP-13"],
    },
}

# Cytokines of interest for the pressure inflammation pathway
PRESSURE_CYTOKINE_TARGETS = ["IL-6", "IL-1β", "TNF-α", "COX-2", "PTGS2", "PGE2", "MMP-1", "MMP-13", "CCL2", "CXCL8"]

# HIF-1α target genes (for isolation computation)
HIF_TARGETS = {
    "IL-6", "TNF-α", "TGF-β",   # can be HIF-regulated
}

# Pure HIF-regulated genes (not mechanically regulated)
PURE_HIF_GENES = {"VEGF", "EPO", "GCSF", "SCF"}


# ─── Pathway tracer ───────────────────────────────────────────────────────────

@dataclass
class TraceResult:
    """Result of pathway tracing from stimulus to cytokine."""
    stimulus: str
    channel: str
    signals: List[str]
    transcription_factors: List[str]
    cytokine_output: List[str]
    probability: float
    confidence: str  # "high", "medium", "low"
    amplification: float
    pathway_steps: List[str] = field(default_factory=list)
    evidence_count: int = 0


class PressurePathwayTracer:
    """Traces deterministic pathways from barometric pressure / mechanical stimuli
    to inflammatory cytokines via NF-κB and other transcription factors.
    """

    def __init__(self, pathway: Optional[MechanotransductionPathway] = None):
        self.pathway = pathway or MechanotransductionPathway()

    def trace_pressure_to_cytokine(
        self,
        cytokine: str = "IL-6",
        channel: str = "PIEZO1",
        tf: str = "NF-κB",
        signal: str = "Ca2+_influx",
    ) -> TraceResult:
        """Trace the canonical pressure → channel → signal → NF-κB → cytokine pathway."""
        path = ["barometric_pressure_drop", channel, signal, tf, cytokine]

        probability, edges = self.pathway.compute_pathway_probability(
            "barometric_pressure_drop", channel, signal, tf, cytokine
        )

        amplification = self.pathway.get_amplification_factor(
            "barometric_pressure_drop", cytokine
        )

        components = [e[0] for e in edges] + [edges[-1][1] if edges else cytokine] if edges else path

        confidence = "high" if probability > 0.5 else "medium" if probability > 0.2 else "low"

        # Sum evidence counts from the edges along the path
        evidence_count = sum(
            self.pathway.edges.get((path[i], path[i + 1]), PathwayEdge("", "", "", 0, 0)).evidence_count
            for i in range(len(path) - 1)
        )

        return TraceResult(
            stimulus="barometric_pressure_drop",
            channel=channel,
            signals=[signal],
            transcription_factors=[tf],
            cytokine_output=[cytokine],
            probability=probability,
            confidence=confidence,
            amplification=amplification,
            pathway_steps=path,
            evidence_count=evidence_count,
        )

    def trace_all_pressure_pathways(self) -> Dict[str, List[TraceResult]]:
        """Trace all canonical pressure → cytokine pathways for target cytokines."""
        results = {}

        for cytokine in PRESSURE_CYTOKINE_TARGETS:
            traces = []
            for channel in ["PIEZO1", "PIEZO2", "TRPV4"]:
                for tf in ["NF-κB", "AP-1"]:
                    for signal in ["Ca2+_influx", "MAPK", "ROS"]:
                        trace = self.trace_pressure_to_cytokine(cytokine, channel, tf, signal)
                        traces.append(trace)
            results[cytokine] = traces

        return results

    def rank_pathways(
        self,
        traces: List[TraceResult],
        top_n: int = 10,
    ) -> List[TraceResult]:
        """Rank pathway traces by probability × amplification."""
        scored = []
        for t in traces:
            score = t.probability * math.log(t.amplification + 1)
            scored.append((score, t))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [t for _, t in scored[:top_n]]


# ─── Convenience functions ────────────────────────────────────────────────────

def get_default_pathway() -> MechanotransductionPathway:
    """Get the default pathway graph (cached singleton)."""
    global _default_pathway
    if _default_pathway is None:
        _default_pathway = MechanotransductionPathway()
    return _default_pathway


def trace_pressure_pathway(
    cytokine: str = "IL-6",
    channel: str = "PIEZO1",
) -> TraceResult:
    """Quick trace of pressure → channel → NF-κB → cytokine pathway."""
    tracer = PressurePathwayTracer()
    return tracer.trace_pressure_to_cytokine(cytokine=cytokine, channel=channel)


_default_pathway: Optional[MechanotransductionPathway] = None
