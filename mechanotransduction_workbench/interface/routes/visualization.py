"""Visualization API routes for charts and pathway diagrams."""

from __future__ import annotations
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func
from collections import defaultdict
import logging

from mechanotransduction_workbench.core.database import get_db, CausalChainORM, TransducerORM, TranscriptionFactorORM, CytokineOutputORM
from mechanotransduction_workbench.core.models import ChannelType, TranscriptionFactor, Cytokine, StimulusType, CellType, DiseaseContext

logger = logging.getLogger(__name__)

router = APIRouter()


class ChartDataPoint(BaseModel):
    x: Any
    y: Any
    label: Optional[str] = None
    color: Optional[str] = None


class ChartDataset(BaseModel):
    label: str
    data: List[ChartDataPoint]
    backgroundColor: Optional[str] = None
    borderColor: Optional[str] = None


class ChartResponse(BaseModel):
    type: str  # bar, line, scatter, heatmap, sankey
    title: str
    datasets: List[ChartDataset]
    options: Dict[str, Any] = {}


class SankeyData(BaseModel):
    nodes: List[Dict[str, Any]]
    links: List[Dict[str, Any]]


@router.get("/channel-expression-bar", response_model=ChartResponse)
async def channel_expression_bar(
    disease_context: Optional[str] = None,
    cell_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Bar chart of channel expression across conditions."""
    query = db.query(
        TransducerORM.channel,
        TransducerORM.expression_level,
        func.count(TransducerORM.id)
    ).join(CausalChainORM).group_by(
        TransducerORM.channel,
        TransducerORM.expression_level
    )

    if disease_context:
        query = query.filter(CausalChainORM.disease_context == disease_context)
    if cell_type:
        query = query.filter(CausalChainORM.cell_type == cell_type)

    results = query.all()

    # Organize by channel
    channel_data = defaultdict(lambda: defaultdict(int))
    for channel, expr_level, count in results:
        ch = channel.value if channel else "UNKNOWN"
        el = expr_level or "unknown"
        channel_data[ch][el] += count

    # Create datasets per expression level
    all_levels = set()
    for data in channel_data.values():
        all_levels.update(data.keys())

    colors = {
        "high": "#06b6d4", "induced": "#22d3ee", "normal": "#67e8f9",
        "low": "#f59e0b", "reduced": "#fbbf24", "knockdown": "#ef4444",
        "knockout": "#dc2626", "overexpression": "#a855f7", "unknown": "#64748b"
    }

    datasets = []
    for level in sorted(all_levels):
        data = []
        for channel in sorted(channel_data.keys()):
            data.append(ChartDataPoint(
                x=channel,
                y=channel_data[channel].get(level, 0),
                label=f"{channel}: {level}"
            ))
        datasets.append(ChartDataset(
            label=level,
            data=data,
            backgroundColor=colors.get(level, "#64748b"),
            borderColor=colors.get(level, "#64748b"),
        ))

    return ChartResponse(
        type="bar",
        title="Channel Expression Levels",
        datasets=datasets,
        options={
            "responsive": True,
            "plugins": {
                "legend": {"position": "top"},
                "title": {"display": True, "text": "Expression Level Distribution by Channel"}
            },
            "scales": {
                "x": {"stacked": True, "title": {"display": True, "text": "Channel"}},
                "y": {"stacked": True, "title": {"display": True, "text": "Count"}}
            }
        }
    )


@router.get("/cytokine-heatmap", response_model=ChartResponse)
async def cytokine_heatmap(
    channel: Optional[str] = None,
    cell_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Heatmap of cytokine fold changes by disease context."""
    query = db.query(
        CytokineOutputORM.cytokine,
        CausalChainORM.disease_context,
        func.avg(CytokineOutputORM.fold_change),
        func.count(CytokineOutputORM.id)
    ).join(CausalChainORM).join(TransducerORM).filter(
        CytokineOutputORM.fold_change.isnot(None)
    ).group_by(
        CytokineOutputORM.cytokine,
        CausalChainORM.disease_context
    )

    if channel:
        query = query.filter(TransducerORM.channel == channel)
    if cell_type:
        query = query.filter(CausalChainORM.cell_type == cell_type)

    results = query.all()

    # Build matrix
    cytokines = sorted(set(r[0].value if r[0] else "UNKNOWN" for r in results))
    diseases = sorted(set(r[1].value if r[1] else "UNKNOWN" for r in results))

    matrix = {}
    counts = {}
    for cyto, disease, avg_fc, count in results:
        c = cyto.value if cyto else "UNKNOWN"
        d = disease.value if disease else "UNKNOWN"
        matrix[(c, d)] = round(avg_fc, 2)
        counts[(c, d)] = count

    # Create dataset for heatmap (using scatter with rect)
    data = []
    for c in cytokines:
        for d in diseases:
            val = matrix.get((c, d))
            if val is not None:
                data.append(ChartDataPoint(
                    x=d,
                    y=c,
                    label=f"{c} in {d}: {val}x (n={counts.get((c,d), 0)})",
                ))

    return ChartResponse(
        type="heatmap",
        title="Cytokine Fold Change by Disease Context",
        datasets=[ChartDataset(
            label="Fold Change",
            data=data,
            backgroundColor="rgba(6, 182, 212, 0.8)",
        )],
        options={
            "responsive": True,
            "plugins": {
                "title": {"display": True, "text": "Mean Cytokine Fold Change"}
            },
            "scales": {
                "x": {"title": {"display": True, "text": "Disease Context"}},
                "y": {"title": {"display": True, "text": "Cytokine"}, "reverse": True}
            }
        }
    )


@router.get("/stimulus-response-scatter", response_model=ChartResponse)
async def stimulus_response_scatter(
    channel: str,
    cytokine: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Scatter plot of stimulus magnitude vs cytokine response."""
    query = db.query(
        CausalChainORM.stimulus_type,
        CausalChainORM.stimulus_magnitude,
        CausalChainORM.stimulus_unit,
        CytokineOutputORM.cytokine,
        CytokineOutputORM.fold_change,
        CytokineOutputORM.measurement_type,
        CausalChainORM.cell_type,
        CausalChainORM.disease_context
    ).join(TransducerORM).join(CytokineOutputORM).filter(
        TransducerORM.channel == channel,
        CytokineOutputORM.fold_change.isnot(None)
    )

    if cytokine:
        query = query.filter(CytokineOutputORM.cytokine == cytokine)

    results = query.all()

    # Group by stimulus type
    stim_data = defaultdict(list)
    for stim_type, mag, unit, cyto, fc, meas_type, cell, disease in results:
        st = stim_type.value if stim_type else "UNKNOWN"
        c = cyto.value if cyto else "UNKNOWN"
        stim_data[st].append(ChartDataPoint(
            x=mag,
            y=fc,
            label=f"{c} ({meas_type}) | {cell or '?'} | {disease or '?'}"
        ))

    colors = {
        "mechanical_loading": "#06b6d4",
        "fluid_shear_stress": "#22d3ee",
        "cyclic_strain": "#67e8f9",
        "static_compression": "#a5f3fc",
        "substrate_stiffness": "#0e7490",
        "cell_stretch": "#155e75",
        "osmotic_stress": "#164e63",
        "barometric_pressure_drop": "#083344",
    }

    datasets = []
    for stim, points in stim_data.items():
        datasets.append(ChartDataset(
            label=stim,
            data=points,
            backgroundColor=colors.get(stim, "#64748b"),
            borderColor=colors.get(stim, "#64748b"),
        ))

    return ChartResponse(
        type="scatter",
        title=f"Stimulus-Response: {channel}",
        datasets=datasets,
        options={
            "responsive": True,
            "plugins": {
                "title": {"display": True, "text": f"Stimulus Magnitude vs Cytokine Fold Change ({channel})"}
            },
            "scales": {
                "x": {"title": {"display": True, "text": "Stimulus Magnitude"}, "type": "logarithmic"},
                "y": {"title": {"display": True, "text": "Cytokine Fold Change"}, "type": "logarithmic"}
            }
        }
    )


@router.get("/pathway-sankey", response_model=SankeyData)
async def pathway_sankey(
    channel: Optional[str] = None,
    cell_type: Optional[str] = None,
    disease_context: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Sankey diagram data for pathway flows."""
    query = db.query(CausalChainORM)

    if channel:
        query = query.join(TransducerORM).filter(TransducerORM.channel == channel)
    if cell_type:
        query = query.filter(CausalChainORM.cell_type == cell_type)
    if disease_context:
        query = query.filter(CausalChainORM.disease_context == disease_context)

    chains = query.all()

    # Build flow counts
    flows = defaultdict(lambda: defaultdict(int))
    node_set = set()

    for chain in chains:
        # Stimulus -> Channel
        stim = f"Stim: {chain.stimulus_type.value if chain.stimulus_type else 'Unknown'}"
        for t in chain.transducers:
            ch = f"Channel: {t.channel.value if t.channel else 'Unknown'}"
            flows[stim][ch] += 1
            node_set.add(stim)
            node_set.add(ch)

            prev = ch

            # Channel -> Signal
            for s in chain.signals:
                sig = f"Signal: {s.signal_type}"
                flows[prev][sig] += 1
                node_set.add(sig)
                prev = sig

            # Signal -> TF
            for tf in chain.transcription_factors:
                tfn = f"TF: {tf.factor.value if tf.factor else 'Unknown'}"
                flows[prev][tfn] += 1
                node_set.add(tfn)
                prev = tfn

            # TF -> Cytokine
            for c in chain.cytokine_outputs:
                cyt = f"Cytokine: {c.cytokine.value if c.cytokine else 'Unknown'}"
                flows[prev][cyt] += 1
                node_set.add(cyt)

    # Create nodes
    nodes = [{"id": i, "name": n} for i, n in enumerate(sorted(node_set))]
    node_map = {n: i for i, n in enumerate(sorted(node_set))}

    # Create links
    links = []
    for source, targets in flows.items():
        for target, count in targets.items():
            if count >= 2:  # Minimum flow threshold
                links.append({
                    "source": node_map[source],
                    "target": node_map[target],
                    "value": count,
                })

    return SankeyData(nodes=nodes, links=links)


@router.get("/time-course", response_model=ChartResponse)
async def time_course(
    cytokine: str,
    channel: Optional[str] = None,
    cell_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Time course of cytokine expression."""
    query = db.query(
        CytokineOutputORM.timepoint_hours,
        func.avg(CytokineOutputORM.fold_change),
        func.count(CytokineOutputORM.id),
        CausalChainORM.cell_type,
        CausalChainORM.disease_context
    ).join(CausalChainORM).join(TransducerORM).filter(
        CytokineOutputORM.cytokine == cytokine,
        CytokineOutputORM.timepoint_hours.isnot(None),
        CytokineOutputORM.fold_change.isnot(None)
    ).group_by(
        CytokineOutputORM.timepoint_hours,
        CausalChainORM.cell_type,
        CausalChainORM.disease_context
    )

    if channel:
        query = query.filter(TransducerORM.channel == channel)
    if cell_type:
        query = query.filter(CausalChainORM.cell_type == cell_type)

    results = query.all()

    # Group by cell type + disease
    grouped = defaultdict(list)
    for tp, avg_fc, count, cell, disease in results:
        key = f"{cell.value if cell else 'Unknown'} / {disease.value if disease else 'Unknown'}"
        grouped[key].append(ChartDataPoint(
            x=tp,
            y=round(avg_fc, 2),
            label=f"{key}: {round(avg_fc, 2)}x (n={count})"
        ))

    colors = ["#06b6d4", "#f59e0b", "#ef4444", "#22c55e", "#a855f7", "#ec4899", "#f97316", "#06b6d4"]
    datasets = []
    for i, (key, points) in enumerate(sorted(grouped.items())):
        points.sort(key=lambda p: p.x)
        datasets.append(ChartDataset(
            label=key,
            data=points,
            borderColor=colors[i % len(colors)],
            backgroundColor=colors[i % len(colors)],
        ))

    return ChartResponse(
        type="line",
        title=f"Time Course: {cytokine}",
        datasets=datasets,
        options={
            "responsive": True,
            "plugins": {
                "title": {"display": True, "text": f"{cytokine} Expression Over Time"}
            },
            "scales": {
                "x": {"title": {"display": True, "text": "Time (hours)"}},
                "y": {"title": {"display": True, "text": "Fold Change"}, "type": "logarithmic"}
            }
        }
    )


@router.get("/differential-bar", response_model=ChartResponse)
async def differential_bar(
    channel: str,
    condition_a: str = "healthy",
    condition_b: str = "osteoarthritis",
    cell_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Bar chart comparing expression between two conditions."""
    def get_stats(cond):
        query = db.query(
            TransducerORM.expression_level,
            func.count(TransducerORM.id)
        ).join(CausalChainORM).filter(
            TransducerORM.channel == channel,
            CausalChainORM.disease_context == cond
        )
        if cell_type:
            query = query.filter(CausalChainORM.cell_type == cell_type)
        return query.group_by(TransducerORM.expression_level).all()

    stats_a = get_stats(condition_a)
    stats_b = get_stats(condition_b)

    # Collect all expression levels
    all_levels = set()
    for expr, _ in stats_a + stats_b:
        all_levels.add(expr or "unknown")

    data_a = []
    data_b = []
    for level in sorted(all_levels):
        count_a = next((c for e, c in stats_a if (e or "unknown") == level), 0)
        count_b = next((c for e, c in stats_b if (e or "unknown") == level), 0)
        data_a.append(ChartDataPoint(x=level, y=count_a))
        data_b.append(ChartDataPoint(x=level, y=count_b))

    return ChartResponse(
        type="bar",
        title=f"{channel}: {condition_a} vs {condition_b}",
        datasets=[
            ChartDataset(label=condition_a, data=data_a, backgroundColor="#22c55e", borderColor="#16a34a"),
            ChartDataset(label=condition_b, data=data_b, backgroundColor="#ef4444", borderColor="#dc2626"),
        ],
        options={
            "responsive": True,
            "plugins": {
                "title": {"display": True, "text": f"Expression Level Comparison: {channel}"}
            },
            "scales": {
                "x": {"title": {"display": True, "text": "Expression Level"}},
                "y": {"title": {"display": True, "text": "Number of Chains"}}
            }
        }
    )


@router.get("/network-cytoscape", response_model=Dict[str, Any])
async def network_cytoscape(
    channel: Optional[str] = None,
    cell_type: Optional[str] = None,
    disease_context: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Cytoscape.js compatible network data."""
    query = db.query(CausalChainORM)

    if channel:
        query = query.join(TransducerORM).filter(TransducerORM.channel == channel)
    if cell_type:
        query = query.filter(CausalChainORM.cell_type == cell_type)
    if disease_context:
        query = query.filter(CausalChainORM.disease_context == disease_context)

    chains = query.all()

    nodes = []
    edges = []
    node_ids = set()
    edge_counts = defaultdict(int)

    type_colors = {
        "stimulus": "#06b6d4",
        "channel": "#f59e0b",
        "signal": "#22c55e",
        "transcription_factor": "#a855f7",
        "cytokine": "#ef4444",
    }

    for chain in chains:
        # Stimulus
        stim_id = f"stim_{chain.stimulus_type.value if chain.stimulus_type else 'unknown'}"
        if stim_id not in node_ids:
            nodes.append({
                "data": {"id": stim_id, "label": chain.stimulus_type.value if chain.stimulus_type else "Stimulus"},
                "classes": "stimulus"
            })
            node_ids.add(stim_id)

        prev = stim_id

        # Transducers
        for t in chain.transducers:
            t_id = f"ch_{t.channel.value if t.channel else 'unknown'}"
            if t_id not in node_ids:
                nodes.append({
                    "data": {"id": t_id, "label": t.channel.value if t.channel else "Channel"},
                    "classes": "channel"
                })
                node_ids.add(t_id)
            edge_counts[(prev, t_id)] += 1
            prev = t_id

        # Signals
        for s in chain.signals:
            s_id = f"sig_{s.signal_type}"
            if s_id not in node_ids:
                nodes.append({
                    "data": {"id": s_id, "label": s.signal_type},
                    "classes": "signal"
                })
                node_ids.add(s_id)
            edge_counts[(prev, s_id)] += 1
            prev = s_id

        # TFs
        for tf in chain.transcription_factors:
            tf_id = f"tf_{tf.factor.value if tf.factor else 'unknown'}"
            if tf_id not in node_ids:
                nodes.append({
                    "data": {"id": tf_id, "label": tf.factor.value if tf.factor else "TF"},
                    "classes": "transcription_factor"
                })
                node_ids.add(tf_id)
            edge_counts[(prev, tf_id)] += 1
            prev = tf_id

        # Cytokines
        for c in chain.cytokine_outputs:
            c_id = f"cyt_{c.cytokine.value if c.cytokine else 'unknown'}"
            if c_id not in node_ids:
                nodes.append({
                    "data": {"id": c_id, "label": c.cytokine.value if c.cytokine else "Cytokine"},
                    "classes": "cytokine"
                })
                node_ids.add(c_id)
            edge_counts[(prev, c_id)] += 1

    # Build edges
    for (source, target), weight in edge_counts.items():
        if weight >= 2:
            edges.append({
                "data": {"id": f"e_{source}_{target}", "source": source, "target": target, "weight": weight}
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
            {"selector": "edge", "style": {"width": "mapData(weight, 2, 20, 1, 5)", "curve-style": "bezier", "target-arrow-shape": "triangle"}},
        ]
    }


@router.get("/summary-cards")
async def summary_cards(db: Session = Depends(get_db)):
    """Summary statistics for dashboard cards."""
    from mechanotransduction_workbench.core.database import PaperORM
    from sqlalchemy import func

    total_papers = db.query(func.count(PaperORM.id)).scalar()
    total_chains = db.query(func.count(CausalChainORM.id)).scalar()

    # Unique channels studied
    channels = db.query(func.count(func.distinct(TransducerORM.channel))).scalar()

    # Unique cell types
    cell_types = db.query(func.count(func.distinct(CausalChainORM.cell_type))).scalar()

    # Unique diseases
    diseases = db.query(func.count(func.distinct(CausalChainORM.disease_context))).scalar()

    # Most studied channel
    top_channel = db.query(
        TransducerORM.channel,
        func.count(TransducerORM.id)
    ).group_by(TransducerORM.channel).order_by(func.count(TransducerORM.id).desc()).first()

    # Most common cytokine
    top_cytokine = db.query(
        CytokineOutputORM.cytokine,
        func.count(CytokineOutputORM.id)
    ).group_by(CytokineOutputORM.cytokine).order_by(func.count(CytokineOutputORM.id).desc()).first()

    return {
        "papers": total_papers,
        "causal_chains": total_chains,
        "channels_studied": channels,
        "cell_types": cell_types,
        "disease_contexts": diseases,
        "top_channel": {"channel": top_channel[0].value if top_channel and top_channel[0] else "N/A", "count": top_channel[1] if top_channel else 0},
        "top_cytokine": {"cytokine": top_cytokine[0].value if top_cytokine and top_cytokine[0] else "N/A", "count": top_cytokine[1] if top_cytokine else 0},
    }


# ─── Phase 2: Enhanced Differential Expression Visualizations ─────────────────

# Target channels for Phase 2
TARGET_CHANNELS = ["PIEZO1", "PIEZO2", "TRPV4"]
HEALTHY_CONDITIONS = ["healthy", "normal", "control"]
INFLAMED_CONDITIONS = ["osteoarthritis", "rheumatoid_arthritis", "inflamed", "inflammation"]


class FoldChangeDataPoint(BaseModel):
    """Fold change measurement with statistics."""
    channel: str
    condition: str
    cell_type: str
    disease_context: str
    fold_change: float
    p_value: Optional[float] = None
    sample_size: Optional[str] = None
    timepoint_hours: Optional[float] = None
    measurement_type: Optional[str] = None


class DifferentialExpressionSummary(BaseModel):
    """Summary of differential expression for a channel between healthy and inflamed."""
    channel: str
    healthy_stats: Dict[str, Any]
    inflamed_stats: Dict[str, Any]
    fold_change_ratio: Optional[float]  # inflamed / healthy
    significant: bool
    p_value: Optional[float] = None


@router.get("/differential-expression-comprehensive", response_model=Dict[str, Any])
async def differential_expression_comprehensive(
    cell_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Comprehensive differential expression analysis for PIEZO1, PIEZO2, TRPV4.
    
    Compares healthy vs inflamed (osteoarthritis/rheumatoid_arthritis/inflamed) conditions
    across all three target channels. Returns fold change ratios and significance.
    """
    from mechanotransduction_workbench.core.database import CytokineOutputORM
    import numpy as np
    from scipy import stats as scipy_stats

    results = {}
    
    for channel in TARGET_CHANNELS:
        # Get cytokine outputs for this channel in healthy conditions
        healthy_chains = db.query(CausalChainORM).join(TransducerORM).filter(
            TransducerORM.channel == channel,
            CausalChainORM.disease_context.in_(HEALTHY_CONDITIONS)
        )
        if cell_type:
            healthy_chains = healthy_chains.filter(CausalChainORM.cell_type == cell_type)
        
        # Get cytokine outputs for this channel in inflamed conditions
        inflamed_chains = db.query(CausalChainORM).join(TransducerORM).filter(
            TransducerORM.channel == channel,
            CausalChainORM.disease_context.in_(INFLAMED_CONDITIONS)
        )
        if cell_type:
            inflamed_chains = inflamed_chains.filter(CausalChainORM.cell_type == cell_type)

        # Collect fold changes from cytokine outputs
        healthy_fcs = []
        inflamed_fcs = []
        
        for chain in healthy_chains.all():
            for cyt in chain.cytokine_outputs:
                if cyt.fold_change is not None:
                    healthy_fcs.append(cyt.fold_change)
        
        for chain in inflamed_chains.all():
            for cyt in chain.cytokine_outputs:
                if cyt.fold_change is not None:
                    inflamed_fcs.append(cyt.fold_change)

        # Calculate statistics
        healthy_mean = np.mean(healthy_fcs) if healthy_fcs else 0
        inflamed_mean = np.mean(inflamed_fcs) if inflamed_fcs else 0
        
        fold_change_ratio = None
        p_value = None
        significant = False
        
        if healthy_fcs and inflamed_fcs:
            fold_change_ratio = inflamed_mean / healthy_mean if healthy_mean != 0 else None
            # t-test for significance
            try:
                t_stat, p_value = scipy_stats.ttest_ind(healthy_fcs, inflamed_fcs)
                significant = p_value < 0.05
            except Exception:
                pass

        results[channel] = DifferentialExpressionSummary(
            channel=channel,
            healthy_stats={
                "mean_fold_change": round(healthy_mean, 3),
                "count": len(healthy_fcs),
                "std": round(np.std(healthy_fcs), 3) if healthy_fcs else 0,
                "measurements": healthy_fcs,
            },
            inflamed_stats={
                "mean_fold_change": round(inflamed_mean, 3),
                "count": len(inflamed_fcs),
                "std": round(np.std(inflamed_fcs), 3) if inflamed_fcs else 0,
                "measurements": inflamed_fcs,
            },
            fold_change_ratio=round(fold_change_ratio, 3) if fold_change_ratio else None,
            significant=significant,
            p_value=round(p_value, 4) if p_value else None,
        )

    return {
        "cell_type": cell_type or "all",
        "channels": {ch: results[ch].model_dump() for ch in TARGET_CHANNELS},
        "summary": {
            "total_healthy_measurements": sum(len(r.healthy_stats["measurements"]) for r in results.values()),
            "total_inflamed_measurements": sum(len(r.inflamed_stats["measurements"]) for r in results.values()),
        }
    }


@router.get("/differential-expression-boxplot", response_model=ChartResponse)
async def differential_expression_boxplot(
    channels: Optional[str] = Query(None, description="Comma-separated channels (default: PIEZO1,PIEZO2,TRPV4)"),
    cell_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Box plot data for fold change distributions: healthy vs inflamed."""
    from mechanotransduction_workbench.core.database import CytokineOutputORM
    
    channel_list = channels.split(",") if channels else TARGET_CHANNELS
    
    all_data = []
    colors = {"healthy": "#22c55e", "inflamed": "#ef4444"}
    
    for channel in channel_list:
        # Healthy
        healthy_chains = db.query(CausalChainORM).join(TransducerORM).filter(
            TransducerORM.channel == channel,
            CausalChainORM.disease_context.in_(HEALTHY_CONDITIONS)
        )
        if cell_type:
            healthy_chains = healthy_chains.filter(CausalChainORM.cell_type == cell_type)
        
        healthy_fcs = []
        for chain in healthy_chains.all():
            for cyt in chain.cytokine_outputs:
                if cyt.fold_change is not None:
                    healthy_fcs.append(cyt.fold_change)
        
        # Inflamed
        inflamed_chains = db.query(CausalChainORM).join(TransducerORM).filter(
            TransducerORM.channel == channel,
            CausalChainORM.disease_context.in_(INFLAMED_CONDITIONS)
        )
        if cell_type:
            inflamed_chains = inflamed_chains.filter(CausalChainORM.cell_type == cell_type)
        
        inflamed_fcs = []
        for chain in inflamed_chains.all():
            for cyt in chain.cytokine_outputs:
                if cyt.fold_change is not None:
                    inflamed_fcs.append(cyt.fold_change)
        
        # Add as box plot data points
        for fc in healthy_fcs:
            all_data.append(ChartDataPoint(
                x=channel, y=fc, 
                label=f"{channel} healthy: {fc:.2f}x",
                color=colors["healthy"]
            ))
        for fc in inflamed_fcs:
            all_data.append(ChartDataPoint(
                x=channel, y=fc,
                label=f"{channel} inflamed: {fc:.2f}x",
                color=colors["inflamed"]
            ))

    return ChartResponse(
        type="boxplot",
        title="Fold Change Distribution: Healthy vs Inflamed",
        datasets=[
            ChartDataset(
                label="Healthy",
                data=[p for p in all_data if "healthy" in (p.label or "")],
                backgroundColor="rgba(34, 197, 94, 0.5)",
                borderColor="#16a34a",
            ),
            ChartDataset(
                label="Inflamed",
                data=[p for p in all_data if "inflamed" in (p.label or "")],
                backgroundColor="rgba(239, 68, 68, 0.5)",
                borderColor="#dc2626",
            ),
        ],
        options={
            "responsive": True,
            "plugins": {
                "title": {"display": True, "text": "Cytokine Fold Change Distribution by Channel and Condition"}
            },
            "scales": {
                "x": {"title": {"display": True, "text": "Channel"}},
                "y": {"title": {"display": True, "text": "Fold Change"}, "type": "logarithmic"}
            }
        }
    )


@router.get("/expression-profile-radar", response_model=ChartResponse)
async def expression_profile_radar(
    channel: str,
    cell_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Radar chart showing expression profile across conditions for a channel."""
    from mechanotransduction_workbench.core.database import CytokineOutputORM
    import numpy as np
    
    # Get all unique cytokines for this channel
    chains = db.query(CausalChainORM).join(TransducerORM).filter(
        TransducerORM.channel == channel
    )
    if cell_type:
        chains = chains.filter(CausalChainORM.cell_type == cell_type)
    
    chains = chains.all()
    
    # Collect cytokines and their average fold changes per condition
    condition_cytokines = defaultdict(lambda: defaultdict(list))
    
    for chain in chains:
        condition = chain.disease_context.value if chain.disease_context else "unknown"
        for cyt in chain.cytokine_outputs:
            if cyt.fold_change is not None:
                condition_cytokines[condition][cyt.cytokine.value if cyt.cytokine else "UNKNOWN"].append(cyt.fold_change)
    
    # Get all unique cytokines
    all_cytokines = set()
    for cond_data in condition_cytokines.values():
        all_cytokines.update(cond_data.keys())
    all_cytokines = sorted(all_cytokines)
    
    if not all_cytokines:
        # Return empty chart
        return ChartResponse(
            type="radar",
            title=f"Expression Profile: {channel} (no data)",
            datasets=[],
            options={}
        )
    
    # Build datasets per condition
    datasets = []
    colors = ["#06b6d4", "#f59e0b", "#ef4444", "#22c55e", "#a855f7", "#ec4899"]
    
    for i, (condition, cyto_data) in enumerate(condition_cytokines.items()):
        if condition in HEALTHY_CONDITIONS + INFLAMED_CONDITIONS:
            data = []
            for cyto in all_cytokines:
                fcs = cyto_data.get(cyto, [])
                mean_fc = np.mean(fcs) if fcs else 0
                data.append(ChartDataPoint(x=cyto, y=mean_fc, label=f"{condition}: {cyto} {mean_fc:.2f}x"))
            
            datasets.append(ChartDataset(
                label=condition,
                data=data,
                backgroundColor=colors[i % len(colors)] + "40",  # 25% opacity
                borderColor=colors[i % len(colors)],
            ))
    
    return ChartResponse(
        type="radar",
        title=f"Cytokine Expression Profile: {channel}",
        datasets=datasets,
        options={
            "responsive": True,
            "plugins": {
                "title": {"display": True, "text": f"Average Cytokine Fold Change by Condition ({channel})"},
                "legend": {"position": "top"}
            },
            "scales": {
                "r": {
                    "beginAtZero": True,
                    "type": "logarithmic",
                    "min": 0.1,
                    "max": 100
                }
            }
        }
    )
