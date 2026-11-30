"""Computational pathway analysis API routes."""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from mechanotransduction_workbench.core.database import (
    CausalChainORM,
    CytokineOutputORM,
    TranscriptionFactorORM,
    TransducerORM,
    get_db,
)

logger = logging.getLogger(__name__)

router = APIRouter()


class PathwayAnalysisRequest(BaseModel):
    channels: list[str] | None = None
    cell_types: list[str] | None = None
    disease_contexts: list[str] | None = None
    stimulus_types: list[str] | None = None


class ChannelExpressionProfile(BaseModel):
    channel: str
    total_chains: int
    expression_levels: dict[str, int]
    modulation_types: dict[str, int]
    by_cell_type: dict[str, int]
    by_disease: dict[str, int]


class PathwayTrace(BaseModel):
    stimulus: dict[str, Any]
    transducers: list[dict[str, Any]]
    signals: list[dict[str, Any]]
    transcription_factors: list[dict[str, Any]]
    cytokine_outputs: list[dict[str, Any]]
    cell_type: str | None
    disease_context: str | None


class NetworkNode(BaseModel):
    id: str
    label: str
    type: str  # stimulus, channel, signal, tf, cytokine
    count: int


class NetworkEdge(BaseModel):
    source: str
    target: str
    count: int
    interaction_type: str | None = None


class PathwayNetwork(BaseModel):
    nodes: list[NetworkNode]
    edges: list[NetworkEdge]


class DifferentialExpressionRequest(BaseModel):
    channel: str
    condition_a: str  # e.g., "healthy"
    condition_b: str  # e.g., "osteoarthritis"
    cell_type: str | None = None


class DifferentialExpressionResult(BaseModel):
    channel: str
    condition_a: str
    condition_b: str
    cell_type: str | None
    condition_a_stats: dict[str, Any]
    condition_b_stats: dict[str, Any]
    fold_change: float | None
    p_value: float | None
    significant: bool


@router.post("/channel-profile", response_model=list[ChannelExpressionProfile])
async def get_channel_profiles(
    request: PathwayAnalysisRequest,
    db: Session = Depends(get_db)
):
    """Get expression profiles for mechanosensitive channels."""
    query = db.query(TransducerORM).join(CausalChainORM)

    if request.channels:
        query = query.filter(TransducerORM.channel.in_(request.channels))
    if request.cell_types:
        query = query.filter(CausalChainORM.cell_type.in_(request.cell_types))
    if request.disease_contexts:
        query = query.filter(CausalChainORM.disease_context.in_(request.disease_contexts))
    if request.stimulus_types:
        query = query.filter(CausalChainORM.stimulus_type.in_(request.stimulus_types))

    transducers = query.all()

    # Aggregate by channel
    profiles = defaultdict(lambda: {
        "total": 0,
        "expression_levels": defaultdict(int),
        "modulation_types": defaultdict(int),
        "by_cell_type": defaultdict(int),
        "by_disease": defaultdict(int),
    })

    for t in transducers:
        channel = t.channel.value if t.channel else "UNKNOWN"
        chain = t.chain

        profiles[channel]["total"] += 1

        if t.expression_level:
            profiles[channel]["expression_levels"][t.expression_level] += 1

        if t.pharmacological_modulation:
            profiles[channel]["modulation_types"][f"pharma:{t.pharmacological_modulation}"] += 1
        if t.genetic_modulation:
            profiles[channel]["modulation_types"][f"genetic:{t.genetic_modulation}"] += 1

        if chain.cell_type:
            profiles[channel]["by_cell_type"][chain.cell_type.value] += 1
        if chain.disease_context:
            profiles[channel]["by_disease"][chain.disease_context.value] += 1

    return [
        ChannelExpressionProfile(
            channel=channel,
            total_chains=data["total"],
            expression_levels=dict(data["expression_levels"]),
            modulation_types=dict(data["modulation_types"]),
            by_cell_type=dict(data["by_cell_type"]),
            by_disease=dict(data["by_disease"]),
        )
        for channel, data in profiles.items()
    ]


@router.get("/pathway-traces", response_model=list[PathwayTrace])
async def get_pathway_traces(
    channel: str | None = None,
    cell_type: str | None = None,
    disease_context: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db)
):
    """Get complete pathway traces."""
    query = db.query(CausalChainORM)

    if channel:
        query = query.join(TransducerORM).filter(TransducerORM.channel == channel)
    if cell_type:
        query = query.filter(CausalChainORM.cell_type == cell_type)
    if disease_context:
        query = query.filter(CausalChainORM.disease_context == disease_context)

    chains = query.limit(limit).all()

    traces = []
    for chain in chains:
        traces.append(PathwayTrace(
            stimulus={
                "type": chain.stimulus_type.value if chain.stimulus_type else None,
                "magnitude": chain.stimulus_magnitude,
                "unit": chain.stimulus_unit,
                "duration_seconds": chain.stimulus_duration,
                "frequency_hz": chain.stimulus_frequency,
                "waveform": chain.stimulus_waveform,
            },
            transducers=[
                {
                    "channel": t.channel.value if t.channel else None,
                    "expression_level": t.expression_level,
                    "pharmacological_modulation": t.pharmacological_modulation,
                    "genetic_modulation": t.genetic_modulation,
                }
                for t in chain.transducers
            ],
            signals=[
                {
                    "signal_type": s.signal_type,
                    "magnitude": s.magnitude,
                    "unit": s.unit,
                    "time_to_peak_seconds": s.time_to_peak,
                    "duration_seconds": s.duration,
                    "inhibitor_used": s.inhibitor_used,
                }
                for s in chain.signals
            ],
            transcription_factors=[
                {
                    "factor": tf.factor.value if tf.factor else None,
                    "activation_method": tf.activation_method,
                    "fold_change": tf.fold_change,
                    "p_value": tf.p_value,
                    "timepoint_hours": tf.timepoint_hours,
                    "inhibitor_used": tf.inhibitor_used,
                }
                for tf in chain.transcription_factors
            ],
            cytokine_outputs=[
                {
                    "cytokine": c.cytokine.value if c.cytokine else None,
                    "measurement_type": c.measurement_type,
                    "fold_change": c.fold_change,
                    "absolute_value": c.absolute_value,
                    "unit": c.unit,
                    "p_value": c.p_value,
                    "timepoint_hours": c.timepoint_hours,
                }
                for c in chain.cytokine_outputs
            ],
            cell_type=chain.cell_type.value if chain.cell_type else None,
            disease_context=chain.disease_context.value if chain.disease_context else None,
        ))

    return traces


@router.get("/network", response_model=PathwayNetwork)
async def get_pathway_network(
    channel: str | None = None,
    cell_type: str | None = None,
    disease_context: str | None = None,
    min_edge_weight: int = Query(2, ge=1),
    db: Session = Depends(get_db)
):
    """Build pathway network graph from causal chains."""
    query = db.query(CausalChainORM)

    if channel:
        query = query.join(TransducerORM).filter(TransducerORM.channel == channel)
    if cell_type:
        query = query.filter(CausalChainORM.cell_type == cell_type)
    if disease_context:
        query = query.filter(CausalChainORM.disease_context == disease_context)

    chains = query.all()

    # Count node occurrences
    node_counts = defaultdict(lambda: {"count": 0, "type": "", "label": ""})
    edge_counts = defaultdict(int)

    for chain in chains:
        # Stimulus node
        stim_id = f"stim_{chain.stimulus_type.value if chain.stimulus_type else 'unknown'}"
        node_counts[stim_id]["count"] += 1
        node_counts[stim_id]["type"] = "stimulus"
        node_counts[stim_id]["label"] = chain.stimulus_type.value if chain.stimulus_type else "Unknown"

        prev_id = stim_id

        # Transducer nodes
        for t in chain.transducers:
            t_id = f"channel_{t.channel.value if t.channel else 'unknown'}"
            node_counts[t_id]["count"] += 1
            node_counts[t_id]["type"] = "channel"
            node_counts[t_id]["label"] = t.channel.value if t.channel else "Unknown"

            edge_counts[(prev_id, t_id)] += 1
            prev_id = t_id

        # Signal nodes
        for s in chain.signals:
            s_id = f"signal_{s.signal_type}"
            node_counts[s_id]["count"] += 1
            node_counts[s_id]["type"] = "signal"
            node_counts[s_id]["label"] = s.signal_type

            edge_counts[(prev_id, s_id)] += 1
            prev_id = s_id

        # TF nodes
        for tf in chain.transcription_factors:
            tf_id = f"tf_{tf.factor.value if tf.factor else 'unknown'}"
            node_counts[tf_id]["count"] += 1
            node_counts[tf_id]["type"] = "transcription_factor"
            node_counts[tf_id]["label"] = tf.factor.value if tf.factor else "Unknown"

            edge_counts[(prev_id, tf_id)] += 1
            prev_id = tf_id

        # Cytokine nodes
        for c in chain.cytokine_outputs:
            c_id = f"cytokine_{c.cytokine.value if c.cytokine else 'unknown'}"
            node_counts[c_id]["count"] += 1
            node_counts[c_id]["type"] = "cytokine"
            node_counts[c_id]["label"] = c.cytokine.value if c.cytokine else "Unknown"

            edge_counts[(prev_id, c_id)] += 1

    # Filter edges by minimum weight
    filtered_edges = [
        NetworkEdge(source=s, target=t, count=c)
        for (s, t), c in edge_counts.items()
        if c >= min_edge_weight
    ]

    nodes = [
        NetworkNode(id=k, label=v["label"], type=v["type"], count=v["count"])
        for k, v in node_counts.items()
    ]

    return PathwayNetwork(nodes=nodes, edges=filtered_edges)


@router.post("/differential-expression", response_model=DifferentialExpressionResult)
async def get_differential_expression(
    request: DifferentialExpressionRequest,
    db: Session = Depends(get_db)
):
    """Compare channel expression between two conditions."""
    # Get chains for condition A
    query_a = db.query(CausalChainORM).join(TransducerORM).filter(
        TransducerORM.channel == request.channel,
        CausalChainORM.disease_context == request.condition_a
    )
    if request.cell_type:
        query_a = query_a.filter(CausalChainORM.cell_type == request.cell_type)
    chains_a = query_a.all()

    # Get chains for condition B
    query_b = db.query(CausalChainORM).join(TransducerORM).filter(
        TransducerORM.channel == request.channel,
        CausalChainORM.disease_context == request.condition_b
    )
    if request.cell_type:
        query_b = query_b.filter(CausalChainORM.cell_type == request.cell_type)
    chains_b = query_b.all()

    # Calculate expression statistics
    def calc_stats(chains):
        expr_levels = [c.transducers[0].expression_level for c in chains if c.transducers and c.transducers[0].expression_level]
        fold_changes = []
        for c in chains:
            for t in c.transducers:
                if t.expression_level and "fold" in t.expression_level.lower():
                    try:
                        # Try to parse fold change from expression level
                        import re
                        match = re.search(r'(\d+\.?\d*)\s*[xX]', t.expression_level)
                        if match:
                            fold_changes.append(float(match.group(1)))
                    except Exception:
                        logger.debug(
                            "Failed to parse fold change from expression level %r",
                            t.expression_level,
                            exc_info=True,
                        )

        return {
            "count": len(chains),
            "expression_levels": expr_levels,
            "fold_changes": fold_changes,
            "mean_fold_change": np.mean(fold_changes) if fold_changes else None,
        }

    stats_a = calc_stats(chains_a)
    stats_b = calc_stats(chains_b)

    # Calculate fold change between conditions
    fold_change = None
    if stats_a["mean_fold_change"] and stats_b["mean_fold_change"] and stats_a["mean_fold_change"] > 0:
        fold_change = stats_b["mean_fold_change"] / stats_a["mean_fold_change"]

    # Simple significance test (t-test would be better with raw data)
    significant = False
    p_value = None
    if len(chains_a) >= 3 and len(chains_b) >= 3:
        from scipy import stats
        fc_a = stats_a["fold_changes"]
        fc_b = stats_b["fold_changes"]
        if fc_a and fc_b:
            try:
                t_stat, p_value = stats.ttest_ind(fc_a, fc_b)
                significant = p_value < 0.05
            except Exception:
                logger.debug(
                    "Significance t-test failed for channel %s",
                    request.channel,
                    exc_info=True,
                )

    return DifferentialExpressionResult(
        channel=request.channel,
        condition_a=request.condition_a,
        condition_b=request.condition_b,
        cell_type=request.cell_type,
        condition_a_stats=stats_a,
        condition_b_stats=stats_b,
        fold_change=fold_change,
        p_value=p_value,
        significant=significant,
    )


@router.get("/stimulus-response")
async def get_stimulus_response(
    channel: str,
    stimulus_type: str | None = None,
    db: Session = Depends(get_db)
):
    """Get stimulus-response relationships for a channel."""
    query = db.query(CausalChainORM).join(TransducerORM).filter(
        TransducerORM.channel == channel
    )
    if stimulus_type:
        query = query.filter(CausalChainORM.stimulus_type == stimulus_type)

    chains = query.all()

    responses = []
    for chain in chains:
        # Get cytokine outputs
        for c in chain.cytokine_outputs:
            responses.append({
                "stimulus_type": chain.stimulus_type.value if chain.stimulus_type else None,
                "stimulus_magnitude": chain.stimulus_magnitude,
                "stimulus_unit": chain.stimulus_unit,
                "cytokine": c.cytokine.value if c.cytokine else None,
                "fold_change": c.fold_change,
                "measurement_type": c.measurement_type,
                "cell_type": chain.cell_type.value if chain.cell_type else None,
                "disease_context": chain.disease_context.value if chain.disease_context else None,
            })

    return {
        "channel": channel,
        "total_chains": len(chains),
        "responses": responses,
    }


@router.get("/statistics/summary")
async def get_analysis_statistics(db: Session = Depends(get_db)):
    """Get overall analysis statistics."""
    from mechanotransduction_workbench.core.database import PaperORM

    total_papers = db.query(func.count(PaperORM.id)).scalar()
    total_chains = db.query(func.count(CausalChainORM.id)).scalar()
    total_transducers = db.query(func.count(TransducerORM.id)).scalar()
    db.query(func.count(TransducerORM.id)).scalar()  # placeholder count (unused)
    total_tfs = db.query(func.count(TranscriptionFactorORM.id)).scalar()
    total_cytokines = db.query(func.count(CytokineOutputORM.id)).scalar()

    # Channels distribution
    channel_dist = db.query(
        TransducerORM.channel,
        func.count(TransducerORM.id)
    ).group_by(TransducerORM.channel).all()

    # TF distribution
    tf_dist = db.query(
        TranscriptionFactorORM.factor,
        func.count(TranscriptionFactorORM.id)
    ).group_by(TranscriptionFactorORM.factor).all()

    # Cytokine distribution
    cytokine_dist = db.query(
        CytokineOutputORM.cytokine,
        func.count(CytokineOutputORM.id)
    ).group_by(CytokineOutputORM.cytokine).all()

    # Stimulus distribution
    stim_dist = db.query(
        CausalChainORM.stimulus_type,
        func.count(CausalChainORM.id)
    ).group_by(CausalChainORM.stimulus_type).all()

    return {
        "total_papers": total_papers,
        "total_causal_chains": total_chains,
        "total_transducers": total_transducers,
        "total_transcription_factors": total_tfs,
        "total_cytokine_outputs": total_cytokines,
        "by_channel": {k.value if k else "unknown": v for k, v in channel_dist},
        "by_transcription_factor": {k.value if k else "unknown": v for k, v in tf_dist},
        "by_cytokine": {k.value if k else "unknown": v for k, v in cytokine_dist},
        "by_stimulus": {k.value if k else "unknown": v for k, v in stim_dist},
    }


# ─── Phase 2: Target Channel Differential Expression ──────────────────────────

# Phase 2 target channels
PHASE2_CHANNELS = ["PIEZO1", "PIEZO2", "TRPV4"]
HEALTHY_CONTEXTS = ["healthy", "normal", "control"]
INFLAMED_CONTEXTS = ["osteoarthritis", "rheumatoid_arthritis", "inflamed", "inflammation", "psoriatic_arthritis", "ankylosing_spondylitis"]


class ChannelComparisonData(BaseModel):
    """Comparison data for a single channel."""
    channel: str
    healthy: dict[str, Any]
    inflamed: dict[str, Any]
    fold_change_ratio: float | None
    p_value: float | None
    significant: bool
    n_healthy: int
    n_inflamed: int
    cell_types: list[str]
    cytokines: list[str]


@router.get("/phase2-differential-expression", response_model=list[ChannelComparisonData])
async def phase2_differential_expression(
    cell_type: str | None = None,
    db: Session = Depends(get_db)
):
    """Phase 2 differential expression for PIEZO1, PIEZO2, TRPV4.

    Compares healthy vs inflamed (OA/RA/inflamed) conditions for the three
    target mechanosensitive channels. Returns fold changes, significance,
    and cytokine breakdown.
    """
    import numpy as np
    from scipy import stats as scipy_stats

    results = []

    for channel in PHASE2_CHANNELS:
        # Get chains for healthy conditions
        healthy_chains = db.query(CausalChainORM).join(TransducerORM).filter(
            TransducerORM.channel == channel,
            CausalChainORM.disease_context.in_(HEALTHY_CONTEXTS)
        )
        if cell_type:
            healthy_chains = healthy_chains.filter(CausalChainORM.cell_type == cell_type)

        # Get chains for inflamed conditions
        inflamed_chains = db.query(CausalChainORM).join(TransducerORM).filter(
            TransducerORM.channel == channel,
            CausalChainORM.disease_context.in_(INFLAMED_CONTEXTS)
        )
        if cell_type:
            inflamed_chains = inflamed_chains.filter(CausalChainORM.cell_type == cell_type)

        # Collect fold changes and metadata from cytokine outputs
        healthy_fcs = []
        inflamed_fcs = []
        healthy_cell_types = set()
        inflamed_cell_types = set()
        healthy_cytokines = set()
        inflamed_cytokines = set()

        for chain in healthy_chains.all():
            if chain.cell_type:
                healthy_cell_types.add(chain.cell_type.value)
            for cyt in chain.cytokine_outputs:
                if cyt.fold_change is not None:
                    healthy_fcs.append(cyt.fold_change)
                if cyt.cytokine:
                    healthy_cytokines.add(cyt.cytokine.value)

        for chain in inflamed_chains.all():
            if chain.cell_type:
                inflamed_cell_types.add(chain.cell_type.value)
            for cyt in chain.cytokine_outputs:
                if cyt.fold_change is not None:
                    inflamed_fcs.append(cyt.fold_change)
                if cyt.cytokine:
                    inflamed_cytokines.add(cyt.cytokine.value)

        # Calculate statistics
        healthy_mean = float(np.mean(healthy_fcs)) if healthy_fcs else 0.0
        inflamed_mean = float(np.mean(inflamed_fcs)) if inflamed_fcs else 0.0
        healthy_std = float(np.std(healthy_fcs)) if healthy_fcs else 0.0
        inflamed_std = float(np.std(inflamed_fcs)) if inflamed_fcs else 0.0

        fold_change_ratio = None
        p_value = None
        significant = False

        if healthy_fcs and inflamed_fcs:
            if healthy_mean != 0:
                fold_change_ratio = float(inflamed_mean / healthy_mean)
            # t-test for significance
            try:
                t_stat, p_value = scipy_stats.ttest_ind(healthy_fcs, inflamed_fcs)
                p_value = float(p_value)
                significant = p_value < 0.05
            except Exception:
                logger.debug(
                    "Significance t-test failed for channel %s",
                    channel,
                    exc_info=True,
                )

        results.append(ChannelComparisonData(
            channel=channel,
            healthy={
                "mean_fold_change": round(healthy_mean, 3),
                "std_fold_change": round(healthy_std, 3),
                "median_fold_change": round(float(np.median(healthy_fcs)), 3) if healthy_fcs else 0.0,
                "measurements": healthy_fcs,
            },
            inflamed={
                "mean_fold_change": round(inflamed_mean, 3),
                "std_fold_change": round(inflamed_std, 3),
                "median_fold_change": round(float(np.median(inflamed_fcs)), 3) if inflamed_fcs else 0.0,
                "measurements": inflamed_fcs,
            },
            fold_change_ratio=round(fold_change_ratio, 3) if fold_change_ratio else None,
            p_value=round(p_value, 4) if p_value else None,
            significant=significant,
            n_healthy=len(healthy_fcs),
            n_inflamed=len(inflamed_fcs),
            cell_types=sorted(healthy_cell_types | inflamed_cell_types),
            cytokines=sorted(healthy_cytokines | inflamed_cytokines),
        ))

    return results


@router.get("/phase2-expression-summary")
async def phase2_expression_summary(db: Session = Depends(get_db)):
    """Summary statistics for Phase 2 target channels."""
    import numpy as np

    summary = {}

    for channel in PHASE2_CHANNELS:
        chains = db.query(CausalChainORM).join(TransducerORM).filter(
            TransducerORM.channel == channel
        ).all()

        # Count by condition
        by_condition = defaultdict(int)
        by_cell_type = defaultdict(int)
        total_fcs = []

        for chain in chains:
            if chain.disease_context:
                by_condition[chain.disease_context.value] += 1
            if chain.cell_type:
                by_cell_type[chain.cell_type.value] += 1
            for cyt in chain.cytokine_outputs:
                if cyt.fold_change is not None:
                    total_fcs.append(cyt.fold_change)

        summary[channel] = {
            "total_chains": len(chains),
            "by_condition": dict(by_condition),
            "by_cell_type": dict(by_cell_type),
            "fold_change_stats": {
                "count": len(total_fcs),
                "mean": round(float(np.mean(total_fcs)), 3) if total_fcs else 0,
                "std": round(float(np.std(total_fcs)), 3) if total_fcs else 0,
                "min": round(float(np.min(total_fcs)), 3) if total_fcs else 0,
                "max": round(float(np.max(total_fcs)), 3) if total_fcs else 0,
            } if total_fcs else None,
        }

    return {
        "channels": summary,
        "target_channels": PHASE2_CHANNELS,
    }
