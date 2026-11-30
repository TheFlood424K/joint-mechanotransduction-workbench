"""FastAPI application for Mechanotransduction Workbench."""

from __future__ import annotations
from contextlib import asynccontextmanager
from typing import Optional, List
from pathlib import Path
import json
import asyncio
import uvicorn
from fastapi import FastAPI, HTTPException, Depends, Query, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from loguru import logger

from mechanotransduction_workbench.core.config import settings
from mechanotransduction_workbench.core.database import init_db, get_db, PaperORM, CausalChainORM
from mechanotransduction_workbench.core.vector_store import get_vector_store
from mechanotransduction_workbench.core.models import PaperMetadata, CausalChain, ChannelType, Cytokine
from mechanotransduction_workbench.ai.pubmed_client import PubMedClient
from mechanotransduction_workbench.ai.semantic_scholar_client import SemanticScholarClient
from mechanotransduction_workbench.ai.orchestration import (
    run_full_pipeline, create_literature_pipeline, DEFAULT_QUERIES
)
from mechanotransduction_workbench.ai.synthesis import (
    SynthesisAgent, generate_comparison_table, detect_contradictions,
    generate_literature_review, export_review_markdown
)
from mechanotransduction_workbench.ai import DEFAULT_QUERIES
from mechanotransduction_workbench.interface.routes import papers, extraction, analysis, visualization, model


# Request/Response models
class PaperSearchRequest(BaseModel):
    query: str
    max_results: int = 20
    source: str = "both"  # pubmed, semantic_scholar, both


class PaperResponse(BaseModel):
    id: str
    pmid: Optional[str]
    doi: Optional[str]
    title: str
    authors: List[str]
    journal: Optional[str]
    publication_year: Optional[int]
    abstract: Optional[str]
    url: Optional[str]
    keywords: List[str]
    cell_types: List[str]
    disease_contexts: List[str]
    chain_count: int


class ChainResponse(BaseModel):
    id: str
    paper_id: str
    stimulus_type: str
    stimulus_magnitude: float
    stimulus_unit: str
    channels: List[str]
    transcription_factors: List[str]
    cytokines: List[str]
    cell_type: Optional[str]
    disease_context: Optional[str]
    is_validated: bool


class PipelineRequest(BaseModel):
    queries: List[str] = []
    max_results: int = 50
    pdf_dir: Optional[str] = None


class PipelineResponse(BaseModel):
    success: bool
    stats: dict
    errors: List[str] = []


# Settings models
class SettingsRequest(BaseModel):
    apiEndpoint: Optional[str] = None
    model: Optional[str] = None
    apiKey: Optional[str] = None
    voiceEnabled: Optional[bool] = None
    voiceLanguage: Optional[str] = None
    autoSave: Optional[bool] = None
    focusMode: Optional[bool] = None
    currentView: Optional[str] = None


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
    paper_ids: Optional[List[str]] = None
    focus_channels: Optional[List[str]] = None
    focus_cytokines: Optional[List[str]] = None


class ReviewRequest(BaseModel):
    paper_ids: Optional[List[str]] = None
    topic: str = "Mechanosensitive Ion Channels in Rheumatic Conditions"
    sections: Optional[List[str]] = None


class ReviewExportRequest(BaseModel):
    title: str
    authors: List[str]
    abstract: str = ""
    sections: List[dict]  # List of {title, content, citations}


# Global state
_vector_store = None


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
    if _vector_store:
        _vector_store.close()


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
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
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
@app.get("/api/papers", response_model=List[PaperResponse])
async def list_papers(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    cell_type: Optional[str] = None,
    disease_context: Optional[str] = None,
    year_from: Optional[int] = None,
    year_to: Optional[int] = None,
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
            errors.append(f"PubMed: {str(e)}")

    if request.source in ["semantic_scholar", "both"]:
        try:
            async with SemanticScholarClient() as client:
                scholar_papers = await client.search(request.query, max_results=request.max_results)
                papers.extend(scholar_papers)
        except Exception as e:
            errors.append(f"Semantic Scholar: {str(e)}")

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
@app.get("/api/chains", response_model=List[ChainResponse])
async def list_chains(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    channel: Optional[str] = None,
    cytokine: Optional[str] = None,
    cell_type: Optional[str] = None,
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
                papers.append({
                    "id": paper.id,
                    "title": paper.title,
                    "pmid": paper.pmid,
                    "year": paper.publication_year,
                    "similarity": 1.0 - distance,  # Convert distance to similarity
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
        chains = []
        for chain_id, distance in results:
            chain = db.query(CausalChainORM).filter(CausalChainORM.id == chain_id).first()
            if chain:
                chains.append({
                    "id": chain.id,
                    "paper_id": chain.paper_id,
                    "stimulus": f"{chain.stimulus_type.value} ({chain.stimulus_magnitude} {chain.stimulus_unit})",
                    "channels": [t.channel.value for t in chain.transducers],
                    "cytokines": [c.cytokine.value for c in chain.cytokine_outputs],
                    "similarity": 1.0 - distance,
                })
        return {"query": query, "results": chains}
    finally:
        db.close()


# Pipeline endpoints
@app.post("/api/pipeline/run", response_model=PipelineResponse)
async def run_pipeline(request: PipelineRequest, background_tasks: BackgroundTasks):
    """Run the full literature pipeline."""
    pdf_dir = Path(request.pdf_dir) if request.pdf_dir else None

    # Run in background for long operations
    async def run_pipeline_task():
        try:
            result = await run_full_pipeline(
                queries=request.queries,
                max_results=request.max_results,
                pdf_dir=pdf_dir,
            )
            logger.info(f"Pipeline completed: {result['stats'].__dict__}")
        except Exception as e:
            logger.error(f"Pipeline failed: {e}")

    background_tasks.add_task(run_pipeline_task)

    return PipelineResponse(
        success=True,
        stats={"status": "started", "message": "Pipeline running in background"},
        errors=[],
    )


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
            errors=[str(e)],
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
        except asyncio.TimeoutError:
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
