"""Paper management API routes."""

from __future__ import annotations
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
import logging
import asyncio

from mechanotransduction_workbench.core.database import get_db, PaperORM, CausalChainORM
from mechanotransduction_workbench.core.models import PaperMetadata, StimulusType, ChannelType, CellType, DiseaseContext
from mechanotransduction_workbench.core.vector_store import get_vector_store
from mechanotransduction_workbench.ai.pubmed_client import PubMedClient
from mechanotransduction_workbench.ai.semantic_scholar_client import SemanticScholarClient
from mechanotransduction_workbench.ai import DEFAULT_QUERIES as MECHANOTRANSDUCTION_QUERIES
from mechanotransduction_workbench.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()


# Request/Response models
class PaperSearchRequest(BaseModel):
    query: str
    max_results: int = Field(default=20, ge=1, le=100)
    source: str = Field(default="pubmed", pattern="^(pubmed|semantic_scholar|both)$")
    date_from: Optional[str] = None
    date_to: Optional[str] = None


class PaperSearchResponse(BaseModel):
    papers: List[Dict[str, Any]]
    total: int
    query: str


class PaperResponse(BaseModel):
    id: str
    pmid: Optional[str] = None
    doi: Optional[str] = None
    title: str
    authors: List[str] = []
    journal: Optional[str] = None
    publication_year: Optional[int] = None
    abstract: Optional[str] = None
    keywords: List[str] = []
    study_type: Optional[str] = None
    cell_types: List[str] = []
    disease_contexts: List[str] = []
    species: List[str] = []
    causal_chain_count: int = 0
    has_full_text: bool = False
    has_pdf: bool = False


class PaperDetailResponse(PaperResponse):
    full_text: Optional[str] = None
    pdf_path: Optional[str] = None
    causal_chains: List[Dict[str, Any]] = []


class CollectionRequest(BaseModel):
    queries: Optional[List[str]] = None
    max_per_query: int = Field(default=15, ge=1, le=50)
    pdf_directory: Optional[str] = None


class CollectionResponse(BaseModel):
    status: str
    papers_collected: int
    chains_extracted: int
    errors: List[str] = []
    warnings: List[str] = []


# Helper functions
def orm_to_paper_response(orm: PaperORM, chain_count: int = 0) -> PaperResponse:
    return PaperResponse(
        id=orm.id,
        pmid=orm.pmid,
        doi=orm.doi,
        title=orm.title,
        authors=orm.authors or [],
        journal=orm.journal,
        publication_year=orm.publication_year,
        abstract=orm.abstract,
        keywords=orm.keywords or [],
        study_type=orm.study_type,
        cell_types=orm.cell_types or [],
        disease_contexts=orm.disease_contexts or [],
        species=orm.species or [],
        causal_chain_count=chain_count,
        has_full_text=bool(orm.full_text),
        has_pdf=bool(orm.pdf_path),
    )


def orm_to_paper_detail(orm: PaperORM) -> PaperDetailResponse:
    chains = []
    for chain in orm.causal_chains:
        chains.append({
            "id": chain.id,
            "stimulus_type": chain.stimulus_type.value if chain.stimulus_type else None,
            "stimulus_magnitude": chain.stimulus_magnitude,
            "stimulus_unit": chain.stimulus_unit,
            "cell_type": chain.cell_type.value if chain.cell_type else None,
            "disease_context": chain.disease_context.value if chain.disease_context else None,
            "transducers": [
                {
                    "channel": t.channel.value if t.channel else None,
                    "expression_level": t.expression_level,
                    "pharmacological_modulation": t.pharmacological_modulation,
                }
                for t in chain.transducers
            ],
            "transcription_factors": [
                {
                    "factor": tf.factor.value if tf.factor else None,
                    "activation_method": tf.activation_method,
                    "fold_change": tf.fold_change,
                }
                for tf in chain.transcription_factors
            ],
            "cytokine_outputs": [
                {
                    "cytokine": c.cytokine.value if c.cytokine else None,
                    "measurement_type": c.measurement_type,
                    "fold_change": c.fold_change,
                }
                for c in chain.cytokine_outputs
            ],
            "is_validated": chain.is_validated,
        })

    return PaperDetailResponse(
        id=orm.id,
        pmid=orm.pmid,
        doi=orm.doi,
        title=orm.title,
        authors=orm.authors or [],
        journal=orm.journal,
        publication_year=orm.publication_year,
        abstract=orm.abstract,
        keywords=orm.keywords or [],
        study_type=orm.study_type,
        cell_types=orm.cell_types or [],
        disease_contexts=orm.disease_contexts or [],
        species=orm.species or [],
        causal_chain_count=len(chains),
        has_full_text=bool(orm.full_text),
        has_pdf=bool(orm.pdf_path),
        full_text=orm.full_text,
        pdf_path=orm.pdf_path,
        causal_chains=chains,
    )


# Routes
@router.get("/search", response_model=PaperSearchResponse)
async def search_papers(
    query: str = Query(..., min_length=3),
    max_results: int = Query(20, ge=1, le=100),
    source: str = Query("pubmed", pattern="^(pubmed|semantic_scholar|both)$"),
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Search papers in local database."""
    # Search local database first
    db_query = db.query(PaperORM)

    if query:
        search_term = f"%{query}%"
        db_query = db_query.filter(
            PaperORM.title.ilike(search_term) |
            PaperORM.abstract.ilike(search_term) |
            PaperORM.keywords.like(f'%{query}%')
        )

    if date_from:
        db_query = db_query.filter(PaperORM.publication_year >= int(date_from[:4]))
    if date_to:
        db_query = db_query.filter(PaperORM.publication_year <= int(date_to[:4]))

    db_query = db_query.order_by(desc(PaperORM.publication_year))
    papers = db_query.limit(max_results).all()

    # Get chain counts
    paper_ids = [p.id for p in papers]
    chain_counts = {}
    if paper_ids:
        counts = db.query(
            CausalChainORM.paper_id,
            func.count(CausalChainORM.id)
        ).filter(
            CausalChainORM.paper_id.in_(paper_ids)
        ).group_by(CausalChainORM.paper_id).all()
        chain_counts = {c[0]: c[1] for c in counts}

    results = [
        orm_to_paper_response(p, chain_counts.get(p.id, 0))
        for p in papers
    ]

    return PaperSearchResponse(
        papers=[r.model_dump() for r in results],
        total=len(results),
        query=query
    )


@router.get("/{paper_id}", response_model=PaperDetailResponse)
async def get_paper(paper_id: str, db: Session = Depends(get_db)):
    """Get paper details with causal chains."""
    paper = db.query(PaperORM).filter(PaperORM.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    return orm_to_paper_detail(paper)


@router.get("/{paper_id}/chains")
async def get_paper_chains(paper_id: str, db: Session = Depends(get_db)):
    """Get all causal chains for a paper."""
    paper = db.query(PaperORM).filter(PaperORM.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    chains = []
    for chain in paper.causal_chains:
        chains.append({
            "id": chain.id,
            "stimulus": {
                "type": chain.stimulus_type.value if chain.stimulus_type else None,
                "magnitude": chain.stimulus_magnitude,
                "unit": chain.stimulus_unit,
                "duration_seconds": chain.stimulus_duration,
                "frequency_hz": chain.stimulus_frequency,
                "waveform": chain.stimulus_waveform,
            },
            "transducers": [
                {
                    "channel": t.channel.value if t.channel else None,
                    "expression_level": t.expression_level,
                    "pharmacological_modulation": t.pharmacological_modulation,
                    "genetic_modulation": t.genetic_modulation,
                }
                for t in chain.transducers
            ],
            "signals": [
                {
                    "signal_type": s.signal_type,
                    "magnitude": s.magnitude,
                    "unit": s.unit,
                    "time_to_peak": s.time_to_peak,
                    "inhibitor_used": s.inhibitor_used,
                }
                for s in chain.signals
            ],
            "transcription_factors": [
                {
                    "factor": tf.factor.value if tf.factor else None,
                    "activation_method": tf.activation_method,
                    "fold_change": tf.fold_change,
                    "p_value": tf.p_value,
                    "timepoint_hours": tf.timepoint_hours,
                }
                for tf in chain.transcription_factors
            ],
            "cytokine_outputs": [
                {
                    "cytokine": c.cytokine.value if c.cytokine else None,
                    "measurement_type": c.measurement_type,
                    "fold_change": c.fold_change,
                    "p_value": c.p_value,
                    "timepoint_hours": c.timepoint_hours,
                }
                for c in chain.cytokine_outputs
            ],
            "cell_type": chain.cell_type.value if chain.cell_type else None,
            "disease_context": chain.disease_context.value if chain.disease_context else None,
            "species": chain.species,
            "in_vivo": chain.in_vivo,
            "is_validated": chain.is_validated,
            "validation_notes": chain.validation_notes,
        })

    return {"chains": chains, "total": len(chains)}


@router.post("/collect", response_model=CollectionResponse)
async def collect_literature(request: CollectionRequest):
    """Trigger literature collection pipeline."""
    from mechanotransduction_workbench.ai.orchestration import run_full_pipeline
    from pathlib import Path

    pdf_dir = Path(request.pdf_directory) if request.pdf_directory else None

    try:
        result = await asyncio.wait_for(
            run_full_pipeline(
                queries=request.queries or DEFAULT_QUERIES if request.queries else None,
                max_results=request.max_per_query,
                pdf_dir=pdf_dir
            ),
            timeout=60.0,
        )
        stats = result["stats"]

        return CollectionResponse(
            status="completed",
            papers_collected=stats.papers_found,
            chains_extracted=stats.chains_extracted,
            errors=result.get("errors", []),
            warnings=result.get("warnings", [])
        )
    except Exception as e:
        logger.error(f"Collection failed: {e}")
        return CollectionResponse(
            status="failed",
            papers_collected=0,
            chains_extracted=0,
            errors=[str(e)]
        )


@router.get("/collect/queries")
async def get_default_queries():
    """Get default mechanotransduction search queries."""
    return {"queries": MECHANOTRANSDUCTION_QUERIES}


@router.post("/search/external")
async def search_external(request: PaperSearchRequest):
    """Search external APIs (PubMed/Semantic Scholar)."""
    papers = []

    if request.source in ["pubmed", "both"]:
        try:
            client = PubMedClient(
                api_key=settings.ncbi_api_key,
                email=settings.ncbi_email
            )
            from datetime import datetime
            date_from = datetime.fromisoformat(request.date_from) if request.date_from else None
            date_to = datetime.fromisoformat(request.date_to) if request.date_to else None

            pubmed_papers = await client.search_and_fetch(
                request.query,
                max_results=request.max_results,
                date_from=date_from,
                date_to=date_to
            )
            papers.extend([p.model_dump() for p in pubmed_papers])
            await client.close()
        except Exception as e:
            logger.error(f"PubMed search failed: {e}")

    if request.source in ["semantic_scholar", "both"]:
        try:
            client = SemanticScholarClient(api_key=settings.semantic_scholar_api_key)
            ss_papers = await client.search(
                request.query,
                max_results=request.max_results,
                year_from=int(request.date_from[:4]) if request.date_from else None,
                year_to=int(request.date_to[:4]) if request.date_to else None
            )
            papers.extend([p.model_dump() for p in ss_papers])
            await client.close()
        except Exception as e:
            logger.error(f"Semantic Scholar search failed: {e}")

    # Deduplicate
    seen = set()
    unique_papers = []
    for p in papers:
        key = p.get("pmid") or p.get("doi")
        if key and key not in seen:
            seen.add(key)
            unique_papers.append(p)

    return PaperSearchResponse(
        papers=unique_papers[:request.max_results],
        total=len(unique_papers),
        query=request.query
    )


@router.get("/stats/summary")
async def get_stats(db: Session = Depends(get_db)):
    """Get database statistics."""
    total_papers = db.query(func.count(PaperORM.id)).scalar()
    total_chains = db.query(func.count(CausalChainORM.id)).scalar()

    # By study type
    study_types = db.query(
        PaperORM.study_type,
        func.count(PaperORM.id)
    ).group_by(PaperORM.study_type).all()

    # By disease context
    disease_contexts = db.query(
        CausalChainORM.disease_context,
        func.count(CausalChainORM.id)
    ).group_by(CausalChainORM.disease_context).all()

    # By channel
    from mechanotransduction_workbench.core.database import TransducerORM
    from mechanotransduction_workbench.core.models import ChannelType
    channels = db.query(
        TransducerORM.channel,
        func.count(TransducerORM.id)
    ).group_by(TransducerORM.channel).all()

    # By cell type
    cell_types = db.query(
        CausalChainORM.cell_type,
        func.count(CausalChainORM.id)
    ).group_by(CausalChainORM.cell_type).all()

    return {
        "total_papers": total_papers,
        "total_causal_chains": total_chains,
        "by_study_type": {k: v for k, v in study_types if k},
        "by_disease_context": {k.value if k else "unknown": v for k, v in disease_contexts},
        "by_channel": {k.value if k else "unknown": v for k, v in channels},
        "by_cell_type": {k.value if k else "unknown": v for k, v in cell_types},
    }


@router.get("/vector/search")
async def vector_search(
    query: str = Query(..., min_length=3),
    k: int = Query(10, ge=1, le=50),
    type: str = Query("papers", pattern="^(papers|chains)$")
):
    """Semantic vector search."""
    vector_store = get_vector_store()

    if type == "papers":
        results = vector_store.search_papers(query, k=k)
    else:
        results = vector_store.search_chains(query, k=k)

    return {"query": query, "results": [{"id": r[0], "distance": r[1]} for r in results]}


@router.delete("/{paper_id}")
async def delete_paper(paper_id: str, db: Session = Depends(get_db)):
    """Delete a paper and all its causal chains."""
    paper = db.query(PaperORM).filter(PaperORM.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    # Delete from vector store
    vector_store = get_vector_store()
    vector_store.delete_paper(paper_id)
    for chain in paper.causal_chains:
        vector_store.delete_chain(chain.id)

    # Delete from database (cascades to chains)
    db.delete(paper)
    db.commit()

    return {"status": "deleted", "paper_id": paper_id}
