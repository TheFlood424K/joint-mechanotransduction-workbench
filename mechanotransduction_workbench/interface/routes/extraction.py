"""Extraction pipeline API routes."""

from __future__ import annotations
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Depends, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
import asyncio
import logging
from dataclasses import dataclass, field
import uuid as uuid_module

from mechanotransduction_workbench.core.database import get_db, PaperORM
from mechanotransduction_workbench.core.models import PaperMetadata
from mechanotransduction_workbench.ai.extraction import extract_batch, ExtractionResult, extract_causal_chains, LocalQwenClient
from mechanotransduction_workbench.core.config import settings


@dataclass
class PipelineState:
    """Simple state for extraction pipeline tracking."""
    stage: str = "idle"
    papers_collected: int = 0
    papers_extracted: int = 0
    chains_extracted: int = 0
    current_paper: Optional[str] = None
    status: str = "running"
    results: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    error: Optional[str] = None

logger = logging.getLogger(__name__)

router = APIRouter()

# Store for background tasks
_extraction_tasks: Dict[str, PipelineState] = {}


class ExtractionRequest(BaseModel):
    paper_ids: List[str] = Field(default_factory=list)
    max_concurrent: int = Field(default=3, ge=1, le=10)
    use_integrity_check: bool = True


class ExtractionStatusResponse(BaseModel):
    task_id: str
    status: str  # "running", "completed", "failed"
    progress: Dict[str, Any]
    results: Optional[List[Dict[str, Any]]] = None
    error: Optional[str] = None


class SingleExtractionRequest(BaseModel):
    paper_id: str


@router.post("/run", response_model=ExtractionStatusResponse)
async def run_extraction(
    request: ExtractionRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Run extraction on selected papers."""
    import uuid

    task_id = str(uuid.uuid4())[:8]

    # Get papers from database
    if request.paper_ids:
        papers_orm = db.query(PaperORM).filter(PaperORM.id.in_(request.paper_ids)).all()
    else:
        # All papers without chains
        papers_orm = db.query(PaperORM).all()

    if not papers_orm:
        raise HTTPException(status_code=404, detail="No papers found")

    # Convert to PaperMetadata
    papers = []
    for p in papers_orm:
        paper = PaperMetadata(
            id=uuid.UUID(p.id),
            pmid=p.pmid,
            doi=p.doi,
            title=p.title,
            authors=p.authors or [],
            journal=p.journal,
            publication_year=p.publication_year,
            publication_date=p.publication_date,
            abstract=p.abstract,
            url=p.url,
            keywords=p.keywords or [],
            study_type=p.study_type,
            cell_types=[],  # Will be loaded from chains if needed
            disease_contexts=[],
            species=p.species or ["human"],
            full_text=p.full_text,
            pdf_path=p.pdf_path,
            embedding=p.embedding,
            extraction_confidence=p.extraction_confidence,
            extracted_at=p.extracted_at,
        )
        papers.append(paper)

    # Initialize task state
    _extraction_tasks[task_id] = PipelineState(
        stage="extract",
        papers_collected=len(papers)
    )

    # Run in background
    background_tasks.add_task(
        _run_extraction_task,
        task_id,
        papers,
        request.max_concurrent,
        request.use_integrity_check
    )

    return ExtractionStatusResponse(
        task_id=task_id,
        status="running",
        progress={"papers_total": len(papers), "papers_processed": 0}
    )


async def _run_extraction_task(
    task_id: str,
    papers: List[PaperMetadata],
    max_concurrent: int,
    use_integrity: bool
):
    """Background task for extraction."""
    state = _extraction_tasks[task_id]

    try:
        # Process in batches
        results = await extract_batch(papers, max_concurrent=max_concurrent)

        state.papers_extracted = len(results)
        state.chains_extracted = sum(len(r.extracted_chains) for r in results)
        if results:
            state.current_paper = str(results[-1].paper.id)

        # Integrity check
        if use_integrity:
            from mechanotransduction_workbench.core.integrity import verify_generated_text, build_integrity_index
            build_integrity_index()

            for result in results:
                for chain in result.extracted_chains:
                    chain_text = "\n".join(chain.trace_pathway())
                    entry = verify_generated_text(
                        chain_text,
                        prompt=f"Extraction from paper {result.paper_id}",
                        raise_on_violation=False
                    )
                    if entry.status == "failed":
                        chain.is_validated = False
                        chain.validation_notes = f"Integrity: {len(entry.matched_source_ids)} matches"

        state.results = [
            {
                "paper_id": str(r.paper.id),
                "chains": len(r.extracted_chains),
                "errors": r.extraction_errors,
                "processing_time": r.processing_time_seconds,
                "tokens_used": r.tokens_used,
            }
            for r in results
        ]

        state.status = "completed"

    except Exception as e:
        logger.error(f"Extraction task {task_id} failed: {e}")
        state.status = "failed"
        state.error = str(e)
        state.errors.append(str(e))


@router.get("/status/{task_id}", response_model=ExtractionStatusResponse)
async def get_extraction_status(task_id: str):
    """Get extraction task status."""
    if task_id not in _extraction_tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    state = _extraction_tasks[task_id]
    return ExtractionStatusResponse(
        task_id=task_id,
        status=state.status,
        progress={
            "papers_total": state.papers_collected,
            "papers_processed": state.papers_extracted,
            "chains_extracted": state.chains_extracted,
            "current_paper": state.current_paper,
        },
        results=state.results,
        error=state.error
    )


@router.post("/single", response_model=Dict[str, Any])
async def extract_single_paper(
    request: SingleExtractionRequest,
    db: Session = Depends(get_db)
):
    """Extract causal chains from a single paper."""
    paper_orm = db.query(PaperORM).filter(PaperORM.id == request.paper_id).first()
    if not paper_orm:
        raise HTTPException(status_code=404, detail="Paper not found")

    paper = PaperMetadata(
        id=uuid.UUID(paper_orm.id),
        pmid=paper_orm.pmid,
        doi=paper_orm.doi,
        title=paper_orm.title,
        authors=paper_orm.authors or [],
        journal=paper_orm.journal,
        publication_year=paper_orm.publication_year,
        publication_date=paper_orm.publication_date,
        abstract=paper_orm.abstract,
        url=paper_orm.url,
        keywords=paper_orm.keywords or [],
        study_type=paper_orm.study_type,
        cell_types=[],
        disease_contexts=[],
        species=paper_orm.species or ["human"],
        full_text=paper_orm.full_text,
        pdf_path=paper_orm.pdf_path,
        embedding=paper_orm.embedding,
        extraction_confidence=paper_orm.extraction_confidence,
        extracted_at=paper_orm.extracted_at,
    )

    try:
        result = await extract_causal_chains(paper)

        # Integrity check
        from mechanotransduction_workbench.core.integrity import verify_generated_text, build_integrity_index
        build_integrity_index()

        for chain in result.extracted_chains:
            chain_text = "\n".join(chain.trace_pathway())
            entry = verify_generated_text(
                chain_text,
                prompt=f"Extraction from paper {result.paper_id}",
                raise_on_violation=False
            )
            if entry.status == "failed":
                chain.is_validated = False
                chain.validation_notes = f"Integrity: {len(entry.matched_source_ids)} matches"

        return {
            "paper_id": str(result.paper.id),
            "chains_extracted": len(result.extracted_chains),
            "chains": [
                {
                    "id": str(c.id),
                    "trace": c.trace_pathway(),
                    "is_validated": c.is_validated,
                    "validation_notes": c.validation_notes,
                }
                for c in result.extracted_chains
            ],
            "errors": result.extraction_errors,
            "warnings": result.warnings,
            "processing_time_seconds": result.processing_time_seconds,
            "tokens_used": result.tokens_used,
        }
    except Exception as e:
        logger.error(f"Single extraction failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/pipeline/status")
async def get_pipeline_status():
    """Get all active extraction tasks."""
    return {
        "tasks": [
            {
                "task_id": tid,
                "status": state.status,
                "papers": state.papers_collected,
                "processed": state.papers_extracted,
                "chains": state.chains_extracted,
            }
            for tid, state in _extraction_tasks.items()
        ]
    }


@router.delete("/pipeline/{task_id}")
async def cancel_extraction(task_id: str):
    """Cancel/clean up an extraction task."""
    if task_id in _extraction_tasks:
        del _extraction_tasks[task_id]
        return {"status": "cancelled", "task_id": task_id}
    raise HTTPException(status_code=404, detail="Task not found")


@router.get("/pipeline/stream/{task_id}")
async def stream_pipeline_progress(task_id: str):
    """Stream real-time pipeline progress via Server-Sent Events."""
    if task_id not in _extraction_tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    async def event_generator():
        state = _extraction_tasks[task_id]
        last_progress = -1
        last_status = ""

        while True:
            current_progress = state.papers_extracted
            current_status = state.status
            current_paper = state.current_paper
            current_error = state.error

            # Only send updates when something changes
            if (current_progress != last_progress or
                current_status != last_status or
                current_paper != state.current_paper or
                current_error != state.error):

                data = {
                    "status": state.status,
                    "progress": {
                        "papers_total": state.papers_collected,
                        "papers_processed": state.papers_extracted,
                        "chains_extracted": state.chains_extracted,
                        "current_paper": state.current_paper,
                    },
                    "logs": state.logs[-10:] if state.logs else [],
                }
                yield f"data: {data}\n\n"

                last_progress = current_progress
                last_status = current_status
                state.error = None  # Clear error after sending

            # Stop if completed or failed
            if state.status in ("completed", "failed"):
                yield f"data: {{\"status\": \"{state.status}\", \"final\": true}}\n\n"
                break

            await asyncio.sleep(0.5)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


import uuid
