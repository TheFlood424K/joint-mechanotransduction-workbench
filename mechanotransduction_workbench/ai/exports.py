"""Structured exports for signal progression visualization.

Phase 3 implementation: Provides export utilities to convert causal chains
and pathway traces into visualization-ready formats including JSON,
Cytoscape.js networks, time-series data, Sankey diagrams, and model
parameter exports.
"""

from __future__ import annotations
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field, asdict
from collections import defaultdict
from datetime import datetime, UTC
from loguru import logger
import json

from mechanotransduction_workbench.core.models import (
    CausalChain, Stimulus, Transducer, IntracellularSignal,
    TranscriptionFactorActivation, CytokineOutput,
    ChannelType, Cytokine, TranscriptionFactor, StimulusType,
    CellType, DiseaseContext,
)
from mechanotransduction_workbench.ai.pathway_tracer import (
    MechanotransductionPathway, PathwayTrace, TraceResult,
    PressurePathwayTracer,
)


# ─── Data models for exports ──────────────────────────────────────────────────

@dataclass
class PathwayNodeData:
    """Node data for pathway visualization."""
    id: str
    label: str
    type: str  # stimulus, channel, signal, tf, cytokine
    x: Optional[float] = None  # position (for layout)
    y: Optional[float] = None
    size: float = 1.0
    count: int = 1
    fold_change: Optional[float] = None
    p_value: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PathwayEdgeData:
    """Edge data for pathway visualization."""
    source: str
    target: str
    type: str  # interaction type
    weight: float = 1.0
    probability: Optional[float] = None
    evidence_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TimeSeriesDataPoint:
    """Time series data point for signal progression."""
    timepoint_hours: float
    fold_change: Optional[float] = None
    absolute_value: Optional[float] = None
    component: str = ""
    component_type: str = ""
    condition: Optional[str] = None
    p_value: Optional[float] = None
    sample_size: Optional[str] = None


@dataclass
class ModelParameters:
    """Mathematical model parameters for pathway analysis."""
    channel: str
    amplification_factors: Dict[str, float]  # signal_type -> amplification factor
    transition_probabilities: Dict[str, float]  # edge -> probability
    hill_coefficients: Dict[str, float]  # channel -> Hill coefficient
    kinetic_constants: Dict[str, float]  # channel -> k_on, k_off, etc.


# ─── Export format: JSON pathway trace ────────────────────────────────────────

class PathwayJSONExporter:
    """Export causal chains to structured JSON for visualization."""

    @staticmethod
    def export_chain(chain: CausalChain) -> Dict[str, Any]:
        """Export a single chain to JSON-serializable dict."""
        return {
            "id": str(chain.id),
            "stimulus": {
                "type": chain.stimulus.type.value,
                "magnitude": chain.stimulus.magnitude,
                "unit": chain.stimulus.unit,
                "duration_seconds": chain.stimulus.duration_seconds,
                "frequency_hz": chain.stimulus.frequency_hz,
                "waveform": chain.stimulus.waveform,
                "description": chain.stimulus.description,
            },
            "transducers": [
                {
                    "channel": t.channel.value,
                    "expression_level": t.expression_level,
                    "pharmacological_modulation": t.pharmacological_modulation,
                    "genetic_modulation": t.genetic_modulation,
                    "notes": t.notes,
                }
                for t in chain.transducers
            ],
            "intracellular_signals": [
                {
                    "signal_type": s.signal_type,
                    "magnitude": s.magnitude,
                    "unit": s.unit,
                    "time_to_peak_seconds": s.time_to_peak_seconds,
                    "duration_seconds": s.duration_seconds,
                    "inhibitor_used": s.inhibitor_used,
                }
                for s in chain.intracellular_signals
            ],
            "transcription_factors": [
                {
                    "factor": tf.factor.value,
                    "activation_method": tf.activation_method,
                    "fold_change": tf.fold_change,
                    "p_value": tf.p_value,
                    "timepoint_hours": tf.timepoint_hours,
                    "inhibitor_used": tf.inhibitor_used,
                }
                for tf in chain.transcription_factors
            ],
            "cytokine_outputs": [
                {
                    "cytokine": c.cytokine.value,
                    "measurement_type": c.measurement_type,
                    "fold_change": c.fold_change,
                    "absolute_value": c.absolute_value,
                    "unit": c.unit,
                    "p_value": c.p_value,
                    "timepoint_hours": c.timepoint_hours,
                    "statistical_test": c.statistical_test,
                }
                for c in chain.cytokine_outputs
            ],
            "cell_type": chain.cell_type.value if chain.cell_type else None,
            "disease_context": chain.disease_context.value if chain.disease_context else None,
            "species": chain.species,
            "in_vivo": chain.in_vivo,
            "is_validated": chain.is_validated,
        }

    @staticmethod
    def export_chains(chains: List[CausalChain]) -> Dict[str, Any]:
        """Export multiple chains to a structured JSON bundle."""
        return {
            "export_type": "causal_chains",
            "export_version": "1.0",
            "timestamp": datetime.now(UTC).isoformat(),
            "total_chains": len(chains),
            "chains": [PathwayJSONExporter.export_chain(c) for c in chains],
        }

    @staticmethod
    def export_pathway_trace_result(result: TraceResult) -> Dict[str, Any]:
        """Export a TraceResult to JSON."""
        return {
            "export_type": "pathway_trace",
            "stimulus": result.stimulus,
            "channel": result.channel,
            "signals": result.signals,
            "transcription_factors": result.transcription_factors,
            "cytokine_output": result.cytokine_output,
            "probability": result.probability,
            "confidence": result.confidence,
            "amplification": result.amplification,
            "pathway_steps": result.pathway_steps,
        }

    @staticmethod
    def export_to_file(data: Dict[str, Any], filepath: str) -> str:
        """Export data to a JSON file."""
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.info(f"Exported pathway data to {filepath}")
        return filepath


# ─── Export format: Cytoscape.js network ─────────────────────────────────────

class CytoscapeExporter:
    """Export pathway data to Cytoscape.js compatible format."""

    # Node type styling
    NODE_STYLES = {
        "stimulus": {"shape": "ellipse", "color": "#06b6d4"},
        "channel": {"shape": "diamond", "color": "#f59e0b"},
        "signal": {"shape": "hexagon", "color": "#22c55e"},
        "transcription_factor": {"shape": "star", "color": "#a855f7"},
        "cytokine": {"shape": "triangle", "color": "#ef4444"},
    }

    @staticmethod
    def export_chains(chains: List[CausalChain], min_edge_weight: int = 1) -> Dict[str, Any]:
        """Export chains as a Cytoscape.js network."""
        nodes = []
        edges = []
        node_ids = set()
        edge_counts = defaultdict(int)

        for chain in chains:
            # Stimulus node
            stim_name = chain.stimulus.type.value
            stim_id = f"stim_{stim_name}"
            if stim_id not in node_ids:
                nodes.append({
                    "data": {
                        "id": stim_id,
                        "label": stim_name,
                        "type": "stimulus",
                        "magnitude": chain.stimulus.magnitude,
                        "unit": chain.stimulus.unit,
                    }
                })
                node_ids.add(stim_id)

            prev = stim_id

            # Transducer nodes
            for t in chain.transducers:
                ch_name = t.channel.value
                ch_id = f"ch_{ch_name}"
                if ch_id not in node_ids:
                    nodes.append({
                        "data": {
                            "id": ch_id,
                            "label": ch_name,
                            "type": "channel",
                            "expression_level": t.expression_level,
                        }
                    })
                    node_ids.add(ch_id)
                edge_counts[(prev, ch_id)] += 1
                prev = ch_id

            # Signal nodes
            for s in chain.intracellular_signals:
                s_id = f"sig_{s.signal_type}"
                if s_id not in node_ids:
                    nodes.append({
                        "data": {
                            "id": s_id,
                            "label": s.signal_type,
                            "type": "signal",
                        }
                    })
                    node_ids.add(s_id)
                edge_counts[(prev, s_id)] += 1
                prev = s_id

            # TF nodes
            for tf in chain.transcription_factors:
                tf_name = tf.factor.value
                tf_id = f"tf_{tf_name}"
                if tf_id not in node_ids:
                    nodes.append({
                        "data": {
                            "id": tf_id,
                            "label": tf_name,
                            "type": "transcription_factor",
                        }
                    })
                    node_ids.add(tf_id)
                edge_counts[(prev, tf_id)] += 1
                prev = tf_id

            # Cytokine nodes
            for c in chain.cytokine_outputs:
                cyto_name = c.cytokine.value
                cyto_id = f"cyt_{cyto_name}"
                if cyto_id not in node_ids:
                    nodes.append({
                        "data": {
                            "id": cyto_id,
                            "label": cyto_name,
                            "type": "cytokine",
                            "fold_change": c.fold_change,
                            "p_value": c.p_value,
                        }
                    })
                    node_ids.add(cyto_id)
                edge_counts[(prev, cyto_id)] += 1

        # Build edges
        for (source, target), weight in edge_counts.items():
            if weight >= min_edge_weight:
                edges.append({
                    "data": {
                        "id": f"e_{source}_{target}",
                        "source": source,
                        "target": target,
                        "weight": weight,
                    }
                })

        return {
            "elements": {"nodes": nodes, "edges": edges},
            "style": [
                {"selector": "node", "style": {"label": "data(label)", "font-size": "12px"}},
                {"selector": ".stimulus", "style": {"background-color": "#06b6d4", "shape": "ellipse"}},
                {"selector": ".channel", "style": {"background-color": "#f59e0b", "shape": "diamond"}},
                {"selector": ".signal", "style": {"background-color": "#22c55e", "shape": "hexagon"}},
                {"selector": ".transcription_factor", "style": {"background-color": "#a855f7", "shape": "star"}},
                {"selector": ".cytokine", "style": {"background-color": "#ef4444", "shape": "triangle"}},
                {"selector": "edge", "style": {"width": "mapData(weight, 1, 20, 1, 8)", "curve-style": "bezier", "target-arrow-shape": "triangle"}},
            ],
            "layout": {"name": "cose"},
        }


# ─── Export format: Time-series data ─────────────────────────────────────────

class TimeSeriesExporter:
    """Export time-course data for signal progression visualization."""

    @staticmethod
    def export_time_course(chains: List[CausalChain]) -> Dict[str, Any]:
        """Export time-series data for TF activation and cytokine output."""
        # Group by component and collect timepoints
        timepoints = defaultdict(lambda: defaultdict(list))

        for chain in chains:
            context = chain.cell_type.value if chain.cell_type else "unknown"
            disease = chain.disease_context.value if chain.disease_context else "unknown"

            # TF activations
            for tf in chain.transcription_factors:
                if tf.timepoint_hours is not None:
                    timepoints[f"tf_{tf.factor.value}"][context].append({
                        "timepoint_hours": tf.timepoint_hours,
                        "fold_change": tf.fold_change,
                        "p_value": tf.p_value,
                        "disease_context": disease,
                    })

            # Cytokine outputs
            for cyt in chain.cytokine_outputs:
                if cyt.timepoint_hours is not None:
                    timepoints[f"cyt_{cyt.cytokine.value}"][context].append({
                        "timepoint_hours": cyt.timepoint_hours,
                        "fold_change": cyt.fold_change,
                        "absolute_value": cyt.absolute_value,
                        "p_value": cyt.p_value,
                        "measurement_type": cyt.measurement_type,
                        "disease_context": disease,
                    })

        # Convert to datasets
        datasets = []
        for component_key, contexts in timepoints.items():
            component_name = component_key.replace("tf_", "").replace("cyt_", "")
            comp_type = "transcription_factor" if component_key.startswith("tf_") else "cytokine"

            for context, points in contexts.items():
                points.sort(key=lambda p: p.get("timepoint_hours", 0))
                datasets.append({
                    "label": f"{component_name} ({context})",
                    "component": component_name,
                    "component_type": comp_type,
                    "context": context,
                    "data": points,
                })

        return {
            "export_type": "time_series",
            "export_version": "1.0",
            "timestamp": datetime.now(UTC).isoformat(),
            "datasets": datasets,
        }


# ─── Export format: Sankey diagram data ─────────────────────────────────────

class SankeyExporter:
    """Export pathway flow as Sankey diagram data."""

    @staticmethod
    def export_sankey(chains: List[CausalChain], min_flow: int = 2) -> Dict[str, Any]:
        """Export Sankey data from causal chains."""
        node_set = set()
        flow_counts = defaultdict(int)

        for chain in chains:
            # Build flow: Stimulus → Channel → Signal → TF → Cytokine
            flow = []

            # Stimulus
            stim_name = chain.stimulus.type.value
            flow.append(stim_name)
            node_set.add(stim_name)

            # Transducers
            for t in chain.transducers:
                ch_name = t.channel.value
                flow.append(ch_name)
                node_set.add(ch_name)

            # Signals
            for s in chain.intracellular_signals:
                sig_name = s.signal_type
                flow.append(sig_name)
                node_set.add(sig_name)

            # TFs
            for tf in chain.transcription_factors:
                tf_name = tf.factor.value
                flow.append(tf_name)
                node_set.add(tf_name)

            # Cytokines
            for c in chain.cytokine_outputs:
                cyto_name = c.cytokine.value
                flow.append(cyto_name)
                node_set.add(cyto_name)

            # Count flows
            for i in range(len(flow) - 1):
                flow_counts[(flow[i], flow[i + 1])] += 1

        # Create nodes with types
        type_map = {
            "mechanical_loading": "stimulus", "fluid_shear_stress": "stimulus",
            "cyclic_strain": "stimulus", "barometric_pressure_drop": "stimulus",
            "static_compression": "stimulus", "substrate_stiffness": "stimulus",
            "cell_stretch": "stimulus", "osmotic_stress": "stimulus",
        }

        # Add cytokine type mapping
        cytokine_types = {"IL-6", "IL-1β", "TNF-α", "IL-17", "IL-23", "IL-10",
                         "TGF-β", "COX-2", "PGE2", "MMP-1", "MMP-3", "MMP-13",
                         "ADAMTS-4", "ADAMTS-5", "CCL2", "CXCL8"}

        nodes = []
        for i, name in enumerate(sorted(node_set)):
            ntype = type_map.get(name, "unknown")
            if name in {"PIEZO1", "PIEZO2", "TRPV4", "TRPV1", "TRPA1", "TRPC1", "TRPC6"}:
                ntype = "channel"
            elif name in cytokine_types:
                ntype = "cytokine"
            elif name in {"Ca2+_influx", "Ca2+_release", "ROS", "MAPK", "PI3K_AKT", "RHO_GTPASE"}:
                ntype = "signal"
            elif name.startswith("NF-") or name in {"AP-1", "STAT3", "HIF-1α", "YAP/TAZ", "MRTF-A", "RUNX2", "SOX9", "NFAT", "CREB"}:
                ntype = "transcription_factor"

            nodes.append({"id": i, "name": name, "type": ntype})

        node_map = {n["name"]: n["id"] for n in nodes}

        # Create links
        links = []
        for (source, target), count in flow_counts.items():
            if count >= min_flow:
                links.append({
                    "source": node_map[source],
                    "target": node_map[target],
                    "value": count,
                })

        return {
            "export_type": "sankey",
            "export_version": "1.0",
            "timestamp": datetime.now(UTC).isoformat(),
            "nodes": nodes,
            "links": links,
            "min_flow_threshold": min_flow,
        }


# ─── Export format: Model parameters ─────────────────────────────────────────

class ModelParameterExporter:
    """Export mathematical model parameters for pathway analysis."""

    # Amplification factors per signal type (from literature)
    AMPLIFICATION_FACTORS = {
        "Ca2+_influx": 2.0,
        "Ca2+_release": 2.0,
        "ROS": 1.5,
        "MAPK": 3.0,
        "PI3K_AKT": 2.5,
        "RHO_GTPASE": 2.0,
    }

    # Hill coefficients for channel activation
    HILL_COEFFICIENTS = {
        "PIEZO1": 2.5,
        "PIEZO2": 2.2,
        "TRPV4": 2.0,
        "TRPV1": 1.8,
        "TRPA1": 1.5,
        "TRPC1": 1.7,
        "TRPC6": 1.9,
    }

    # Kinetic rate constants (k_on, k_off in 1/s)
    KINETIC_CONSTANTS = {
        "PIEZO1": {"k_on": 10.0, "k_off": 5.0, "k_cat": 50.0},
        "PIEZO2": {"k_on": 8.0, "k_off": 4.0, "k_cat": 45.0},
        "TRPV4": {"k_on": 12.0, "k_off": 6.0, "k_cat": 55.0},
        "TRPV1": {"k_on": 15.0, "k_off": 8.0, "k_cat": 60.0},
        "TRPA1": {"k_on": 10.0, "k_off": 5.0, "k_cat": 40.0},
    }

    @staticmethod
    def export_channel_parameters(channel: str) -> ModelParameters:
        """Export model parameters for a specific channel."""
        amp_factors = {
            sig: ModelParameterExporter.AMPLIFICATION_FACTORS[sig]
            for sig in ["Ca2+_influx", "Ca2+_release", "ROS", "MAPK", "PI3K_AKT", "RHO_GTPASE"]
            if sig in ModelParameterExporter.AMPLIFICATION_FACTORS
        }

        hill = ModelParameterExporter.HILL_COEFFICIENTS.get(channel, 1.0)
        kinetics = ModelParameterExporter.KINETIC_CONSTANTS.get(channel, {})

        return ModelParameters(
            channel=channel,
            amplification_factors=amp_factors,
            transition_probabilities={},
            hill_coefficients={"activation": hill},
            kinetic_constants=kinetics,
        )

    @staticmethod
    def export_all_parameters() -> Dict[str, Any]:
        """Export all channel model parameters."""
        return {
            "export_type": "model_parameters",
            "export_version": "1.0",
            "timestamp": datetime.now(UTC).isoformat(),
            "channels": {
                ch: {
                    "amplification_factors": ModelParameterExporter.AMPLIFICATION_FACTORS,
                    "hill_coefficient": ModelParameterExporter.HILL_COEFFICIENTS.get(ch, 2.0),
                    "kinetic_constants": ModelParameterExporter.KINETIC_CONSTANTS.get(ch, {}),
                }
                for ch in ["PIEZO1", "PIEZO2", "TRPV4", "TRPV1", "TRPA1", "TRPC1", "TRPC6"]
            },
        }


# ─── Convenience functions ───────────────────────────────────────────────────

def export_chain_json(chain: CausalChain) -> Dict[str, Any]:
    """Export a single causal chain as JSON."""
    return PathwayJSONExporter.export_chain(chain)


def export_chains_json(chains: List[CausalChain]) -> Dict[str, Any]:
    """Export multiple causal chains as JSON."""
    return PathwayJSONExporter.export_chains(chains)


def export_cytoscape_network(chains: List[CausalChain], min_edge_weight: int = 1) -> Dict[str, Any]:
    """Export chains as Cytoscape.js network."""
    return CytoscapeExporter.export_chains(chains, min_edge_weight)


def export_time_course_data(chains: List[CausalChain]) -> Dict[str, Any]:
    """Export time-course data for visualization."""
    return TimeSeriesExporter.export_time_course(chains)


def export_sankey_data(chains: List[CausalChain], min_flow: int = 2) -> Dict[str, Any]:
    """Export Sankey diagram data."""
    return SankeyExporter.export_sankey(chains, min_flow)


def export_model_parameters() -> Dict[str, Any]:
    """Export all model parameters."""
    return ModelParameterExporter.export_all_parameters()


def export_comprehensive(
    chains: List[CausalChain],
    pathways: Optional[List[TraceResult]] = None,
) -> Dict[str, Any]:
    """Export all visualization formats in a single bundle."""
    return {
        "chains_json": export_chains_json(chains),
        "cytoscape_network": export_cytoscape_network(chains),
        "time_course": export_time_course_data(chains),
        "sankey": export_sankey_data(chains),
        "model_parameters": export_model_parameters(),
        "pathway_traces": [
            PathwayJSONExporter.export_pathway_trace_result(p)
            for p in (pathways or [])
        ],
    }
