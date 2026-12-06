"""FastAPI application for Mechanotransduction Workbench."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

import uvicorn
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from loguru import logger
from pydantic import BaseModel

from mechanotransduction_workbench.ai.orchestration import (
    run_full_pipeline,
)
from mechanotransduction_workbench.ai.pubmed_client import PubMedClient
from mechanotransduction_workbench.ai.semantic_scholar_client import SemanticScholarClient
from mechanotransduction_workbench.ai.synthesis import (
    detect_contradictions,
    export_review_markdown,
    generate_comparison_table,
    generate_literature_review,
)
from mechanotransduction_workbench.core.config import settings
from mechanotransduction_workbench.core.database import (
    CausalChainORM,
    CytokineOutputORM,
    PaperORM,
    TransducerORM,
    get_db,
    init_db,
)
from mechanotransduction_workbench.core.models import (
    ChannelType,
    Cytokine,
)
from mechanotransduction_workbench.core.vector_store import get_vector_store
from mechanotransduction_workbench.interface.routes import (
    analysis,
    extraction,
    model,
    papers,
    visualization,
)


# Request/Response models
class PaperSearchRequest(BaseModel):
    query: str
    max_results: int = 20
    source: str = "both"  # pubmed, semantic_scholar, both


class PaperResponse(BaseModel):
    id: str
    pmid: str | None
    doi: str | None
    title: str
    authors: list[str]
    journal: str | None
    publication_year: int | None
    abstract: str | None
    url: str | None
    keywords: list[str]
    cell_types: list[str]
    disease_contexts: list[str]
    chain_count: int


class ChainResponse(BaseModel):
    id: str
    paper_id: str
    stimulus_type: str
    stimulus_magnitude: float
    stimulus_unit: str
    channels: list[str]
    transcription_factors: list[str]
    cytokines: list[str]
    cell_type: str | None
    disease_context: str | None
    is_validated: bool


class PipelineRequest(BaseModel):
    queries: list[str] = []
    max_results: int = 50
    pdf_dir: str | None = None


class PipelineResponse(BaseModel):
    success: bool
    stats: dict
    errors: list[str] = []


# Settings models
class SettingsRequest(BaseModel):
    apiEndpoint: str | None = None
    model: str | None = None
    apiKey: str | None = None
    voiceEnabled: bool | None = None
    voiceLanguage: str | None = None
    autoSave: bool | None = None
    focusMode: bool | None = None
    currentView: str | None = None


class SettingsResponse(BaseModel):
    apiEndpoint: str
    model: str
    apiKey: str
    voiceEnabled: bool
    voiceLanguage: str
    autoSave: bool
    focusMode: bool
    currentView: str


class ComparisonTableRequest(BaseModel):
    paper_ids: list[str] | None = None
    focus_channels: list[str] | None = None
    focus_cytokines: list[str] | None = None


class ReviewRequest(BaseModel):
    paper_ids: list[str] | None = None
    topic: str = "Mechanosensitive Ion Channels in Rheumatic Conditions"
    sections: list[str] | None = None


class ReviewExportRequest(BaseModel):
    title: str
    authors: list[str]
    abstract: str = ""
    sections: list[dict]  # List of {title, content, citations}


# Global state
_vector_store = None
_pipeline_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    global _vector_store

    # Startup
    logger.info("Starting Mechanotransduction Workbench API")
    init_db()
    _vector_store = get_vector_store()
    logger.info("Database and vector store initialized")

    yield

    # Shutdown
    logger.info("Shutting down")
    # Do NOT close _vector_store — it's a shared singleton used by API endpoints
    # _vector_store.close()  # removed: causes "closed database" for searches


app = FastAPI(
    title="Mechanotransduction Workbench",
    description="AI-powered workspace for mechanosensitive ion channels & gene expression in rheumatic conditions",
    version="0.1.0",
    lifespan=lifespan,
)

# Mount static files
static_path = Path(__file__).parent / "static"
if static_path.exists():
    app.mount("/static", StaticFiles(directory=static_path), name="static")

# Templates
templates_path = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=templates_path) if templates_path.exists() else None

# Include routers
app.include_router(papers.router, prefix="/api/papers", tags=["papers"])
app.include_router(extraction.router, prefix="/api/extraction", tags=["extraction"])
app.include_router(analysis.router, prefix="/api/analysis", tags=["analysis"])
app.include_router(visualization.router, prefix="/api/visualization", tags=["visualization"])
app.include_router(model.router, prefix="/api/model", tags=["model"])


# Dependency
def get_db_session():
    db = next(get_db())
    try:
        yield db
    finally:
        db.close()


# Health check
@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "0.1.0"}


# Settings endpoints
SETTINGS_FILE = Path(__file__).parent / "settings.json"


def _load_settings():
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _save_settings(data: dict):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


@app.get("/api/settings", response_model=SettingsResponse)
async def get_settings():
    """Get current application settings."""
    data = _load_settings()
    return SettingsResponse(
        apiEndpoint=data.get("apiEndpoint", "http://127.0.0.1:8000"),
        model=data.get("model", ""),
        apiKey=data.get("apiKey", ""),
        voiceEnabled=data.get("voiceEnabled", False),
        voiceLanguage=data.get("voiceLanguage", "en-US"),
        autoSave=data.get("autoSave", True),
        focusMode=data.get("focusMode", False),
        currentView=data.get("currentView", "overview"),
    )


@app.post("/api/settings", response_model=SettingsResponse)
async def update_settings(req: SettingsRequest):
    """Update application settings."""
    data = _load_settings()
    if req.apiEndpoint is not None:
        data["apiEndpoint"] = req.apiEndpoint
    if req.model is not None:
        data["model"] = req.model
    if req.apiKey is not None:
        data["apiKey"] = req.apiKey
    if req.voiceEnabled is not None:
        data["voiceEnabled"] = req.voiceEnabled
    if req.voiceLanguage is not None:
        data["voiceLanguage"] = req.voiceLanguage
    if req.autoSave is not None:
        data["autoSave"] = req.autoSave
    if req.focusMode is not None:
        data["focusMode"] = req.focusMode
    if req.currentView is not None:
        data["currentView"] = req.currentView
    _save_settings(data)
    return SettingsResponse(
        apiEndpoint=data.get("apiEndpoint", "http://127.0.0.1:8000"),
        model=data.get("model", ""),
        apiKey=data.get("apiKey", ""),
        voiceEnabled=data.get("voiceEnabled", False),
        voiceLanguage=data.get("voiceLanguage", "en-US"),
        autoSave=data.get("autoSave", True),
        focusMode=data.get("focusMode", False),
        currentView=data.get("currentView", "overview"),
    )


# Paper endpoints
@app.get("/api/papers", response_model=list[PaperResponse])
async def list_papers(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    cell_type: str | None = None,
    disease_context: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
    db=Depends(get_db_session),
):
    """List papers with optional filters."""
    query = db.query(PaperORM)

    if cell_type:
        # JSON contains query
        query = query.filter(PaperORM.cell_types.contains([cell_type]))
    if disease_context:
        query = query.filter(PaperORM.disease_contexts.contains([disease_context]))
    if year_from:
        query = query.filter(PaperORM.publication_year >= year_from)
    if year_to:
        query = query.filter(PaperORM.publication_year <= year_to)

    papers = query.order_by(PaperORM.publication_year.desc().nullslast()).offset(offset).limit(limit).all()

    result = []
    for p in papers:
        # Count chains
        chain_count = db.query(CausalChainORM).filter(CausalChainORM.paper_id == p.id).count()

        result.append(PaperResponse(
            id=p.id,
            pmid=p.pmid,
            doi=p.doi,
            title=p.title,
            authors=p.authors or [],
            journal=p.journal,
            publication_year=p.publication_year,
            abstract=p.abstract,
            url=p.url,
            keywords=p.keywords or [],
            cell_types=p.cell_types or [],
            disease_contexts=p.disease_contexts or [],
            chain_count=chain_count,
        ))

    return result


@app.get("/api/papers/{paper_id}", response_model=PaperResponse)
async def get_paper(paper_id: str, db=Depends(get_db_session)):
    """Get a single paper by ID."""
    paper = db.query(PaperORM).filter(PaperORM.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    chain_count = db.query(CausalChainORM).filter(CausalChainORM.paper_id == paper.id).count()

    return PaperResponse(
        id=paper.id,
        pmid=paper.pmid,
        doi=paper.doi,
        title=paper.title,
        authors=paper.authors or [],
        journal=paper.journal,
        publication_year=paper.publication_year,
        abstract=paper.abstract,
        url=paper.url,
        keywords=paper.keywords or [],
        cell_types=paper.cell_types or [],
        disease_contexts=paper.disease_contexts or [],
        chain_count=chain_count,
    )


@app.post("/api/papers/search")
async def search_papers(request: PaperSearchRequest):
    """Search papers via PubMed and/or Semantic Scholar."""
    papers = []
    errors = []

    if request.source in ["pubmed", "both"]:
        try:
            async with PubMedClient() as client:
                pmids = await client.search(request.query, max_results=request.max_results)
                pubmed_papers = await client.fetch_details(pmids)
                papers.extend(pubmed_papers)
        except Exception as e:
            logger.error(f"PubMed search failed: {e}")
            errors.append("PubMed: search failed")

    if request.source in ["semantic_scholar", "both"]:
        try:
            async with SemanticScholarClient() as client:
                scholar_papers = await client.search(request.query, max_results=request.max_results)
                papers.extend(scholar_papers)
        except Exception as e:
            logger.error(f"Semantic Scholar search failed: {e}")
            errors.append("Semantic Scholar: search failed")

    # Deduplicate
    seen = set()
    unique = []
    for p in papers:
        key = p.pmid or p.doi or p.title[:50]
        if key not in seen:
            seen.add(key)
            unique.append(p)

    return {
        "query": request.query,
        "source": request.source,
        "count": len(unique),
        "papers": [
            {
                "id": str(p.id),
                "pmid": p.pmid,
                "doi": p.doi,
                "title": p.title,
                "authors": p.authors,
                "journal": p.journal,
                "year": p.publication_year,
                "abstract": p.abstract,
            }
            for p in unique
        ],
        "errors": errors,
    }


# Causal chain endpoints
@app.get("/api/chains", response_model=list[ChainResponse])
async def list_chains(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    channel: str | None = None,
    cytokine: str | None = None,
    cell_type: str | None = None,
    validated_only: bool = False,
    db=Depends(get_db_session),
):
    """List causal chains with filters."""
    query = db.query(CausalChainORM).join(PaperORM)

    if channel:
        query = query.filter(CausalChainORM.transducers.any(
            TransducerORM.channel == channel
        ))
    if cytokine:
        query = query.filter(CausalChainORM.cytokine_outputs.any(
            CytokineOutputORM.cytokine == cytokine
        ))
    if cell_type:
        query = query.filter(CausalChainORM.cell_type == cell_type)
    if validated_only:
        query = query.filter(CausalChainORM.is_validated == True)

    chains = query.offset(offset).limit(limit).all()

    result = []
    for c in chains:
        # Get related data
        transducers = [t.channel.value for t in c.transducers]
        tfs = [tf.factor.value for tf in c.transcription_factors]
        cytokines = [cyt.cytokine.value for cyt in c.cytokine_outputs]

        result.append(ChainResponse(
            id=c.id,
            paper_id=c.paper_id,
            stimulus_type=c.stimulus_type.value,
            stimulus_magnitude=c.stimulus_magnitude,
            stimulus_unit=c.stimulus_unit,
            channels=transducers,
            transcription_factors=tfs,
            cytokines=cytokines,
            cell_type=c.cell_type.value if c.cell_type else None,
            disease_context=c.disease_context.value if c.disease_context else None,
            is_validated=c.is_validated,
        ))

    return result


@app.get("/api/chains/{chain_id}")
async def get_chain(chain_id: str, db=Depends(get_db_session)):
    """Get detailed causal chain."""
    chain = db.query(CausalChainORM).filter(CausalChainORM.id == chain_id).first()
    if not chain:
        raise HTTPException(status_code=404, detail="Chain not found")

    # Build full trace
    trace_steps = []
    trace_steps.append(f"Stimulus: {chain.stimulus_type.value} ({chain.stimulus_magnitude} {chain.stimulus_unit})")
    for t in chain.transducers:
        mod = ""
        if t.pharmacological_modulation:
            mod = f" [{t.pharmacological_modulation}]"
        elif t.genetic_modulation:
            mod = f" [{t.genetic_modulation}]"
        trace_steps.append(f"  → Channel: {t.channel.value}{mod}")
    for s in chain.signals:
        trace_steps.append(f"  → Signal: {s.signal_type}")
    for tf in chain.transcription_factors:
        trace_steps.append(f"  → TF: {tf.factor.value} ({tf.activation_method or 'activated'})")
    for c in chain.cytokine_outputs:
        fc = f" {c.fold_change:.1f}x" if c.fold_change else ""
        trace_steps.append(f"  → Output: {c.cytokine.value} ({c.measurement_type}{fc})")

    return {
        "id": chain.id,
        "paper_id": chain.paper_id,
        "trace": trace_steps,
        "stimulus": {
            "type": chain.stimulus_type.value,
            "magnitude": chain.stimulus_magnitude,
            "unit": chain.stimulus_unit,
            "duration_seconds": chain.stimulus_duration,
            "frequency_hz": chain.stimulus_frequency,
            "waveform": chain.stimulus_waveform,
            "description": chain.stimulus_description,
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
        "signals": [
            {
                "signal_type": s.signal_type,
                "magnitude": s.magnitude,
                "unit": s.unit,
                "time_to_peak_seconds": s.time_to_peak,
                "duration_seconds": s.duration,
                "inhibitor_used": s.inhibitor_used,
                "notes": s.notes,
            }
            for s in chain.signals
        ],
        "transcription_factors": [
            {
                "factor": tf.factor.value,
                "activation_method": tf.activation_method,
                "fold_change": tf.fold_change,
                "p_value": tf.p_value,
                "timepoint_hours": tf.timepoint_hours,
                "inhibitor_used": tf.inhibitor_used,
                "notes": tf.notes,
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
                "notes": c.notes,
            }
            for c in chain.cytokine_outputs
        ],
        "cell_type": chain.cell_type.value if chain.cell_type else None,
        "disease_context": chain.disease_context.value if chain.disease_context else None,
        "species": chain.species,
        "in_vivo": chain.in_vivo,
        "is_validated": chain.is_validated,
        "validation_notes": chain.validation_notes,
    }


# PRISMA 2020 flow endpoints
@app.get("/api/prisma/flow")
async def prisma_flow():
    """Get PRISMA 2020 flow counts from the seeded store."""
    from mechanotransduction_workbench.honors.prisma import PrismaStore, DEFAULT_PRISMA_PATH
    store = PrismaStore(DEFAULT_PRISMA_PATH)
    data = store.flow_diagram_data()
    data["text"] = store.render_flow_text()
    data["svg"] = store.render_flow_svg()
    return data


@app.post("/api/prisma/seed")
async def prisma_seed():
    """Seed the PRISMA store with the honors search strings."""
    from mechanotransduction_workbench.honors.prisma import PrismaStore, DEFAULT_PRISMA_PATH, load_seed, load_seed_supplementary
    store = PrismaStore(DEFAULT_PRISMA_PATH)
    main_loaded = load_seed(store)
    supp_loaded = load_seed_supplementary(store)
    return {"main_searches_loaded": main_loaded, "supplementary_searches_loaded": supp_loaded}


@app.post("/api/prisma/dedup")
async def prisma_dedup(main_only: bool = True):
    """Run PubMed searches from seed, deduplicate by PMID/DOI, and return PRISMA counts."""
    from mechanotransduction_workbench.honors.prisma import run_prisma_dedup
    result = await run_prisma_dedup(main_only=main_only)
    return result


@app.get("/api/prisma/flowdiagram")
async def prisma_flowdiagram():
    """Export PRISMA flow-diagram JSON compatible with https://estech.shinyapps.io/prisma_flowdiagram/."""
    from mechanotransduction_workbench.honors.prisma import PrismaStore, DEFAULT_PRISMA_PATH, build_flowdiagram_json
    store = PrismaStore(DEFAULT_PRISMA_PATH)
    counts = store.flow_counts()
    flow = build_flowdiagram_json(
        identification_total=counts["identified"],
        duplicates_removed=counts["duplicates_removed"],
        screening_total=counts["records_screened"],
        screening_excluded=counts["records_excluded_screening"],
        screening_reasons=[{"reason": k, "count": v} for k, v in counts.get("exclusion_reasons", {}).items() if k != "manual_removal"],
        eligibility_total=counts["reports_assessed"],
        eligibility_excluded=counts["reports_excluded_fulltext"],
        eligibility_reasons=[],
        cap_exclusions=counts.get("exclusion_reasons", {}).get("cold_atmospheric_plasma", 0),
        included_studies=counts["studies_included"],
    )
    return flow


@app.get("/api/prisma/flowdiagram/export")
async def prisma_flowdiagram_export():
    """Export PRISMA flow-diagram JSON to file."""
    from mechanotransduction_workbench.honors.prisma import PrismaStore, DEFAULT_PRISMA_PATH, build_flowdiagram_json, export_flowdiagram_json
    store = PrismaStore(DEFAULT_PRISMA_PATH)
    counts = store.flow_counts()
    flow = build_flowdiagram_json(
        identification_total=counts["identified"],
        duplicates_removed=counts["duplicates_removed"],
        screening_total=counts["records_screened"],
        screening_excluded=counts["records_excluded_screening"],
        screening_reasons=[{"reason": k, "count": v} for k, v in counts.get("exclusion_reasons", {}).items() if k != "manual_removal"],
        eligibility_total=counts["reports_assessed"],
        eligibility_excluded=counts["reports_excluded_fulltext"],
        eligibility_reasons=[],
        cap_exclusions=counts.get("exclusion_reasons", {}).get("cold_atmospheric_plasma", 0),
        included_studies=counts["studies_included"],
    )
    output_path = DEFAULT_PRISMA_PATH.parent / "prisma_flowdiagram.json"
    export_flowdiagram_json(output_path, **flow)
    return {"status": "exported", "path": str(output_path)}


# Source library endpoints
@app.get("/api/sources/stats")
async def sources_stats():
    """Get source library statistics against contract requirements."""
    from mechanotransduction_workbench.honors.sources import SourceStore, DEFAULT_SOURCES_PATH, load_seed_sources
    store = SourceStore(DEFAULT_SOURCES_PATH)
    load_seed_sources(store)
    return store.stats()


@app.get("/api/sources/export")
async def sources_export(format: str = "apa"):
    """Export bibliography in APA format or as JSON/CSV."""
    from mechanotransduction_workbench.honors.sources import SourceStore, DEFAULT_SOURCES_PATH, load_seed_sources
    store = SourceStore(DEFAULT_SOURCES_PATH)
    load_seed_sources(store)

    if format == "apa":
        return {"format": "apa", "bibliography": store.export_bibliography()}
    elif format == "json":
        return {"format": "json", "sources": [s.model_dump(mode="json") for s in store.sources]}
    elif format == "csv":
        import csv
        from io import StringIO
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(["authors", "year", "title", "venue", "doi", "pmid", "url", "peer_reviewed", "source_type", "peer_reviewed_basis", "verification_route", "module", "raven_status", "raven_flags"])
        for s in store.sources:
            raven_status = s.raven.overall if s.raven else "unassessed"
            raven_flags = "; ".join(f"{k}: {v}" for k, v in s.raven.flags().items()) if s.raven else ""
            writer.writerow([
                "; ".join(s.authors),
                s.year,
                s.title,
                s.venue,
                s.doi or "",
                s.pmid or "",
                s.url or "",
                s.peer_reviewed,
                s.source_type,
                s.peer_reviewed_basis,
                s.verification_route,
                s.module or "",
                raven_status,
                raven_flags,
            ])
        return {"format": "csv", "content": output.getvalue()}
    else:
        return {"error": "Invalid format. Use 'apa', 'json', or 'csv'."}


@app.get("/api/sources/raven-flagged")
async def sources_raven_flagged():
    """Get RAVEN-flagged sources with their failing criteria."""
    from mechanotransduction_workbench.honors.sources import SourceStore, DEFAULT_SOURCES_PATH, load_seed_sources
    store = SourceStore(DEFAULT_SOURCES_PATH)
    load_seed_sources(store)

    flagged = []
    for source in store.sources:
        if source.raven and source.raven.overall == "flagged":
            flagged.append({
                "label": source.authors[0].split()[-1] + f" ({source.year})" if source.authors else f"({source.year})",
                "title": source.title,
                "pmid": source.pmid,
                "doi": source.doi,
                "peer_reviewed": source.peer_reviewed,
                "flags": source.raven.flags(),
            })
    return {"flagged_sources": flagged, "count": len(flagged)}


# GEO caveats endpoints
@app.get("/api/geo/caveats")
async def geo_caveats():
    """Get caveats and notes for each wired GEO dataset."""
    from mechanotransduction_workbench.honors.geo import DATASETS, COUNTS_DATASETS

    caveats = {}

    # Jena cohort family caveats
    for accession in ["GSE55235", "GSE55457", "GSE12021"]:
        if accession in DATASETS:
            d = DATASETS[accession]
            caveats[accession] = {
                "accession": accession,
                "platform": d.get("platform"),
                "tissue": d.get("tissue"),
                "samples": d.get("samples"),
                "notes": [
                    "Part of the Jena cohort family: GSE55235, GSE55457, and GSE12021 share the same Woetzel et al. 2014 patient pool (PMID 24690414).",
                    "GSE55457 is the Jena-centre partition of the same pool as GSE55235.",
                    "GSE12021 re-uses the same Jena patient identifiers.",
                    "Agreement across these three counts as cross-centre/cross-chip consistency within one cohort family — NOT independent replication.",
                ],
            }

    # GSE82107 - OA-only caveat
    if "GSE82107" in DATASETS:
        d = DATASETS["GSE82107"]
        caveats["GSE82107"] = {
            "accession": "GSE82107",
            "platform": d.get("platform"),
            "tissue": d.get("tissue"),
            "samples": d.get("samples"),
            "notes": [
                "OA-only cohort: No RA group, so healthy is the reference.",
                "The 7 healthy controls are titled and described exactly like GSE77298's healthy arm and give identical cytokine means.",
                "GSE82107 and GSE77298 very likely share the same control samples — do not treat them as independent healthy cohorts.",
                "This dataset speaks to the OA end of the panel only; the RA question is answered by OA-vs-healthy contrast.",
            ],
        }

    # GSE77298 - paired-RA caveat
    if "GSE77298" in DATASETS:
        d = DATASETS["GSE77298"]
        caveats["GSE77298"] = {
            "accession": "GSE77298",
            "platform": d.get("platform"),
            "tissue": d.get("tissue"),
            "samples": d.get("samples"),
            "notes": [
                "Paired RA design: synovial biopsies from paired RA patients (healthy vs RA).",
                "The 7 healthy controls are likely shared with GSE82107 (identical means).",
                "Do not treat GSE77298 and GSE82107 healthy arms as independent.",
            ],
        }

    # Other datasets
    for accession in ["GSE1919", "GSE48780", "GSE206848", "GSE36700", "GSE55584"]:
        if accession in DATASETS:
            d = DATASETS[accession]
            caveats[accession] = {
                "accession": accession,
                "platform": d.get("platform"),
                "tissue": d.get("tissue"),
                "samples": d.get("samples"),
                "notes": [d.get("note")] if d.get("note") else [],
            }

    # Counts datasets
    for accession in ["GSE89408"]:
        if accession in COUNTS_DATASETS:
            d = COUNTS_DATASETS[accession]
            caveats[accession] = {
                "accession": accession,
                "platform": d.get("platform"),
                "type": d.get("type"),
                "tissue": d.get("tissue"),
                "samples": d.get("samples"),
                "notes": [
                    "RNA-seq dataset using supplementary count matrix (no series matrix expression table).",
                    "GPL11154 has no GEO FTP annotation file.",
                    "Gene-symbol indexed; groups assigned by column-name prefix.",
                    "Values are GEO-distributed normalised counts with log2(x + 1) transform.",
                    "Also carries arthralgia (AG_tissue, 10) and undifferentiated arthritis (undiff_tissue, 6) columns — excluded from Healthy/OA/RA comparison.",
                ],
            }

    return {"caveats": caveats}


# Vector search endpoints
@app.get("/api/search/papers")
async def search_papers_vector(
    query: str = Query(..., min_length=3),
    k: int = Query(10, ge=1, le=50),
):
    """Semantic search for papers."""
    vector_store = get_vector_store()
    results = vector_store.search_papers(query, k=k)

    db = next(get_db_session())
    try:
        papers = []
        for paper_id, distance in results:
            paper = db.query(PaperORM).filter(PaperORM.id == paper_id).first()
            if paper:
                # Ensure distance is native float for JSON serialization
                dist = float(distance) if distance is not None else 1.0
                papers.append({
                    "id": paper.id,
                    "title": paper.title,
                    "pmid": paper.pmid,
                    "year": paper.publication_year,
                    "similarity": 1.0 - dist,
                })
        return {"query": query, "results": papers}
    finally:
        db.close()


@app.get("/api/search/chains")
async def search_chains_vector(
    query: str = Query(..., min_length=3),
    k: int = Query(10, ge=1, le=50),
):
    """Semantic search for causal chains."""
    vector_store = get_vector_store()
    results = vector_store.search_chains(query, k=k)

    db = next(get_db_session())
    try:
        def _to_float(val):
            """Convert numpy numeric types to native Python float."""
            if val is None:
                return None
            if hasattr(val, 'item'):  # numpy scalar
                return val.item()
            return float(val)

        chains = []
        for chain_id, distance in results:
            chain = db.query(CausalChainORM).filter(CausalChainORM.id == chain_id).first()
            if chain:
                # Ensure distance is native float for JSON serialization
                dist = _to_float(distance) if distance is not None else 1.0
                # Ensure all numeric fields are native Python floats
                stimulus_magnitude = _to_float(chain.stimulus_magnitude) if chain.stimulus_magnitude is not None else 0.0
                chains.append({
                    "id": chain.id,
                    "paper_id": chain.paper_id,
                    "stimulus": f"{chain.stimulus_type.value} ({stimulus_magnitude} {chain.stimulus_unit})",
                    "channels": [t.channel.value for t in chain.transducers],
                    "cytokines": [c.cytokine.value for c in chain.cytokine_outputs],
                    "similarity": 1.0 - dist,
                })
        return {"query": query, "results": chains}
    finally:
        db.close()


# Pipeline endpoints
#
# Live state of the most recent background pipeline run, surfaced via
# GET /api/pipeline/status so the UI can poll and show real progress
# (current stage, papers found/processed, chains) while a run is in flight.
_pipeline_run_state: dict = {
    "status": "idle",  # idle | running | completed | failed
    "stage": None,
    "queries": [],
    "max_results": 0,
    "papers_found": 0,
    "papers_by_source": {},
    "papers_processed": 0,
    "papers_failed": 0,
    "chains_extracted": 0,
    "chains_stored": 0,
    "extraction_done": 0,
    "extraction_total": 0,
    "errors": [],
    "started_at": None,
    "duration_seconds": None,
}


def _snapshot_pipeline_stats(stats) -> dict:
    """Copy the live counters out of a PipelineStats object."""
    return {
        "papers_found": stats.papers_found,
        "papers_by_source": dict(stats.papers_by_source),
        "papers_processed": stats.papers_processed,
        "papers_failed": stats.papers_failed,
        "chains_extracted": stats.chains_extracted,
        "chains_stored": stats.chains_stored,
    }


def _record_pipeline_stage(stage_name: str, stats) -> None:
    _pipeline_run_state["stage"] = stage_name
    _pipeline_run_state.update(_snapshot_pipeline_stats(stats))


def _record_extract_progress(done: int, total: int, chains: int = 0) -> None:
    _pipeline_run_state["extraction_done"] = done
    _pipeline_run_state["extraction_total"] = total
    _pipeline_run_state["chains_extracted"] = chains


@app.get("/api/pipeline/status")
async def pipeline_status():
    """Progress of the most recent background pipeline run."""
    return dict(_pipeline_run_state)


@app.get("/api/pipeline/search-strings")
async def pipeline_search_strings():
    """The stored PRISMA search strings (honors seed data), verbatim.

    Serves the PubMed searches from seed_data.json — the main Strings
    1A/1B/2 and the supplementary Strings 3a-3c — so the UI can offer
    one-click loading instead of retyping long Boolean strings. The
    Scopus draft in the seed is omitted: it is not a PubMed string and
    was never run.
    """
    from mechanotransduction_workbench.honors.prisma import SEED_PATH

    data = json.loads(Path(SEED_PATH).read_text())
    main_names = ["String 1A", "String 1B", "String 2"]
    strings = []
    main = [s for s in data.get("searches", []) if s.get("database") == "PubMed"]
    for i, s in enumerate(main):
        strings.append({
            "name": main_names[i] if i < len(main_names) else s["label"],
            "label": s["label"],
            "database": s["database"],
            "query": s["query"],
            "hits": s["hits"],
            "date_run": s["date_run"],
        })
    for s in data.get("supplementary_searches", []):
        short = s["label"].split("(")[0].replace("Supplementary ", "").strip()
        strings.append({
            "name": short,
            "label": s["label"],
            "database": s["database"],
            "query": s["query"],
            "hits": s["hits"],
            "date_run": s["date_run"],
        })
    return {"strings": strings}


@app.post("/api/pipeline/run", response_model=PipelineResponse)
async def run_pipeline(request: PipelineRequest, background_tasks: BackgroundTasks):
    """Run the full literature pipeline."""
    global _pipeline_task
    pdf_dir = Path(request.pdf_dir) if request.pdf_dir else None

    _pipeline_run_state.update({
        "status": "running",
        "stage": None,
        "queries": list(request.queries),
        "max_results": request.max_results,
        "papers_found": 0,
        "papers_by_source": {},
        "papers_processed": 0,
        "papers_failed": 0,
        "chains_extracted": 0,
        "chains_stored": 0,
        "extraction_done": 0,
        "extraction_total": 0,
        "errors": [],
        "started_at": datetime.utcnow().isoformat(),
        "duration_seconds": None,
    })

    # Run in background for long operations; progress is recorded into
    # _pipeline_run_state via the callbacks and polled at /api/pipeline/status.
    async def run_pipeline_task():
        try:
            result = await run_full_pipeline(
                queries=request.queries,
                max_results=request.max_results,
                pdf_dir=pdf_dir,
                on_stage_start=_record_pipeline_stage,
                extract_progress_callback=_record_extract_progress,
            )
            stats = result["stats"]
            _pipeline_run_state.update(_snapshot_pipeline_stats(stats))
            _pipeline_run_state["errors"] = list(result.get("errors", []))
            _pipeline_run_state["duration_seconds"] = stats.duration_seconds()
            _pipeline_run_state["status"] = "completed"
            logger.info(f"Pipeline completed: {stats.__dict__}")
        except asyncio.CancelledError:
            _pipeline_run_state["status"] = "cancelled"
            _pipeline_run_state["errors"] = ["Pipeline cancelled by user"]
            logger.info("Pipeline cancelled by user")
            raise
        except Exception as e:
            _pipeline_run_state["status"] = "failed"
            _pipeline_run_state["errors"] = [str(e)]
            logger.error(f"Pipeline failed: {e}")

    # Use asyncio.create_task (not BackgroundTasks) so the task handle is
    # retained and /api/pipeline/cancel can actually cancel it.
    _pipeline_task = asyncio.create_task(run_pipeline_task())

    return PipelineResponse(
        success=True,
        stats={"status": "started", "message": "Pipeline running in background"},
        errors=[],
    )


@app.post("/api/pipeline/cancel")
async def cancel_pipeline():
    """Cancel the currently running pipeline."""
    global _pipeline_task
    if _pipeline_task is not None and not _pipeline_task.done():
        _pipeline_task.cancel()
        try:
            await _pipeline_task
        except asyncio.CancelledError:
            pass
        _pipeline_run_state["status"] = "cancelled"
        _pipeline_run_state["errors"] = ["Pipeline cancelled by user"]
        logger.info("Pipeline cancelled via API")
        return {"status": "cancelled", "message": "Pipeline cancellation requested"}
    return {"status": "idle", "message": "No pipeline running to cancel"}


@app.post("/api/pipeline/run-sync", response_model=PipelineResponse)
async def run_pipeline_sync(request: PipelineRequest):
    """Run the full literature pipeline synchronously."""
    pdf_dir = Path(request.pdf_dir) if request.pdf_dir else None

    try:
        result = await asyncio.wait_for(
            run_full_pipeline(
                queries=request.queries,
                max_results=request.max_results,
                pdf_dir=pdf_dir,
            ),
            timeout=60.0,
        )
        stats = result["stats"]
        return PipelineResponse(
            success=True,
            stats={
                "papers_found": stats.papers_found,
                "papers_processed": stats.papers_processed,
                "papers_failed": stats.papers_failed,
                "chains_extracted": stats.chains_extracted,
                "chains_stored": stats.chains_stored,
                "duration_seconds": stats.duration_seconds(),
            },
            errors=result.get("errors", []),
        )
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        return PipelineResponse(
            success=False,
            stats={},
            errors=["Pipeline failed"],
        )


# Synthesis endpoints
@app.post("/api/synthesis/comparison-table")
async def create_comparison_table(request: ComparisonTableRequest):
    """Generate comparative table across papers."""
    db = next(get_db_session())
    try:
        query = db.query(PaperORM)
        if request.paper_ids:
            query = query.filter(PaperORM.id.in_(request.paper_ids))
        papers_orm = query.all()

        # Convert to PaperMetadata
        from mechanotransduction_workbench.core.database import orm_to_paper
        papers = [orm_to_paper(p) for p in papers_orm]

        # Parse focus filters
        focus_channels = None
        if request.focus_channels:
            focus_channels = [ChannelType(c) for c in request.focus_channels]
        focus_cytokines = None
        if request.focus_cytokines:
            focus_cytokines = [Cytokine(c) for c in request.focus_cytokines]

        table_md = await generate_comparison_table(papers, focus_channels, focus_cytokines)

        return {"table_markdown": table_md, "paper_count": len(papers)}
    finally:
        db.close()


@app.post("/api/synthesis/contradictions")
async def find_contradictions(request: ComparisonTableRequest):
    """Detect contradictions across papers."""
    db = next(get_db_session())
    try:
        query = db.query(PaperORM)
        if request.paper_ids:
            query = query.filter(PaperORM.id.in_(request.paper_ids))
        papers_orm = query.all()

        from mechanotransduction_workbench.core.database import orm_to_paper
        papers = [orm_to_paper(p) for p in papers_orm]

        contradictions = await detect_contradictions(papers)

        return {
            "contradictions": [
                {
                    "description": c.description,
                    "papers_involved": c.papers_involved,
                    "channel": c.channel,
                    "cytokine": c.cytokine,
                    "condition": c.condition,
                    "severity": c.severity,
                    "details": c.details,
                }
                for c in contradictions
            ],
            "count": len(contradictions),
        }
    finally:
        db.close()


@app.post("/api/synthesis/literature-review")
async def create_literature_review(request: ReviewRequest):
    """Generate a literature review."""
    db = next(get_db_session())
    try:
        query = db.query(PaperORM)
        if request.paper_ids:
            query = query.filter(PaperORM.id.in_(request.paper_ids))
        papers_orm = query.all()

        from mechanotransduction_workbench.core.database import orm_to_paper
        papers = [orm_to_paper(p) for p in papers_orm]

        try:
            sections = await asyncio.wait_for(
                generate_literature_review(papers, request.topic, request.sections),
                timeout=60.0,
            )
        except TimeoutError:
            logger.error("Literature review generation timed out after 60s")
            sections = []

        return {
            "topic": request.topic,
            "sections": [
                {
                    "title": s.title,
                    "content": s.content,
                    "citations": s.citations,
                    "word_count": s.word_count,
                }
                for s in sections
            ],
            "total_words": sum(s.word_count for s in sections),
        }
    finally:
        db.close()


@app.post("/api/synthesis/export-markdown")
async def export_markdown(request: ReviewExportRequest):
    """Export literature review as academic Markdown."""
    # Convert request sections to LiteratureReviewSection objects
    from mechanotransduction_workbench.ai.synthesis import LiteratureReviewSection

    sections = [
        LiteratureReviewSection(
            title=s["title"],
            content=s["content"],
            citations=s.get("citations", []),
            word_count=len(s["content"].split()),
        )
        for s in request.sections
    ]

    # Get bibliography if paper IDs provided
    bibliography = None
    # (would need paper IDs from request)

    markdown = await export_review_markdown(
        sections, request.title, request.authors, request.abstract, bibliography
    )

    return {"markdown": markdown}


# Frontend routes
@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main HTML interface from static files."""
    index_path = Path(__file__).parent / "static" / "index.html"
    if index_path.exists():
        return index_path.read_text()
    return """
    <html>
    <head><title>Mechanotransduction Workbench</title></head>
    <body>
        <h1>Mechanotransduction Workbench API</h1>
        <p>API is running. See <a href="/docs">/docs</a> for OpenAPI documentation.</p>
        <p>Static frontend not found at: {index_path}</p>
    </body>
    </html>
    """


if __name__ == "__main__":
    uvicorn.run(
        "mechanotransduction_workbench.interface.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
