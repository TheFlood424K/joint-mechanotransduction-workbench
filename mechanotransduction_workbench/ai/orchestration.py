"""Pipeline orchestration for literature retrieval, extraction, and storage."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from loguru import logger
from sqlalchemy.exc import IntegrityError

from mechanotransduction_workbench.ai.extraction import (
    extract_batch,
)
from mechanotransduction_workbench.ai.pdf_ingest import ingest_pdf_directory
from mechanotransduction_workbench.ai.pubmed_client import PubMedClient
from mechanotransduction_workbench.ai.semantic_scholar_client import SemanticScholarClient
from mechanotransduction_workbench.core.database import (
    PaperORM,
    chain_to_orm,
    get_db,
    init_db,
    paper_to_orm,
)
from mechanotransduction_workbench.core.models import PaperMetadata
from mechanotransduction_workbench.core.vector_store import get_vector_store


@dataclass
class PipelineStats:
    """Statistics for a pipeline run."""
    papers_found: int = 0
    papers_by_source: dict[str, int] = field(default_factory=dict)
    papers_processed: int = 0
    papers_failed: int = 0
    chains_extracted: int = 0
    chains_stored: int = 0
    errors: list[str] = field(default_factory=list)
    start_time: datetime = field(default_factory=datetime.utcnow)
    end_time: datetime | None = None

    def duration_seconds(self) -> float:
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return (datetime.utcnow() - self.start_time).total_seconds()


class PipelineStage:
    """Base class for pipeline stages."""

    def __init__(self, name: str):
        self.name = name
        self.logger = logger.bind(stage=name)

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        """Run the stage. Override in subclasses."""
        raise NotImplementedError


class LiteratureSearchStage(PipelineStage):
    """Search for papers across multiple sources."""

    def __init__(
        self,
        queries: list[str],
        max_results_per_query: int = 50,
        sources: list[str] = None,  # "pubmed", "semantic_scholar"
        date_from: int | None = None,
        date_to: int | None = None,
    ):
        super().__init__("literature_search")
        self.queries = queries
        self.max_results_per_query = max_results_per_query
        self.sources = sources or ["pubmed", "semantic_scholar"]
        self.date_from = date_from
        self.date_to = date_to

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        all_papers: dict[str, PaperMetadata] = {}  # dedupe by PMID/DOI

        if "pubmed" in self.sources:
            before = len(all_papers)
            async with PubMedClient() as client:
                for query in self.queries:
                    self.logger.info(f"PubMed search: {query}")
                    try:
                        papers = await client.search_and_fetch(
                            query,
                            max_results=self.max_results_per_query,
                        )
                        for paper in papers:
                            key = paper.pmid or paper.doi or paper.title[:50]
                            if key not in all_papers:
                                all_papers[key] = paper
                    except Exception as e:
                        self.logger.error(f"PubMed search failed for '{query}': {e}")
                        context.setdefault("errors", []).append(f"PubMed: {e}")
            context["stats"].papers_by_source["pubmed"] = len(all_papers) - before

        if "semantic_scholar" in self.sources:
            before = len(all_papers)
            async with SemanticScholarClient() as client:
                for query in self.queries:
                    self.logger.info(f"Semantic Scholar search: {query}")
                    try:
                        papers = await client.search(
                            query,
                            max_results=self.max_results_per_query,
                            year_from=self.date_from,
                            year_to=self.date_to,
                        )
                        for paper in papers:
                            key = paper.pmid or paper.doi or paper.title[:50]
                            if key not in all_papers:
                                all_papers[key] = paper
                    except Exception as e:
                        self.logger.error(f"Semantic Scholar search failed for '{query}': {e}")
                        context.setdefault("errors", []).append(f"Semantic Scholar: {e}")
            context["stats"].papers_by_source["semantic_scholar"] = len(all_papers) - before

        papers_list = list(all_papers.values())
        self.logger.info(f"Found {len(papers_list)} unique papers across all sources")

        context["papers"] = papers_list
        context["stats"].papers_found = len(papers_list)
        return context


class PDFImportStage(PipelineStage):
    """Import papers from local PDF files."""

    def __init__(self, pdf_dir: Path, pattern: str = "*.pdf"):
        super().__init__("pdf_import")
        self.pdf_dir = pdf_dir
        self.pattern = pattern

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        self.logger.info(f"Importing PDFs from {self.pdf_dir}")

        results = ingest_pdf_directory(self.pdf_dir, self.pattern)

        papers: list[PaperMetadata] = []
        for result in results:
            if "error" in result:
                context.setdefault("errors", []).append(f"PDF {result['path']}: {result['error']}")
                continue

            # Create PaperMetadata from PDF
            metadata = result.get("metadata", {})
            sections = result.get("sections", {})

            # Use abstract section if available, otherwise first section
            abstract = sections.get("abstract") or result.get("full_text", "")[:2000]

            paper = PaperMetadata(
                title=metadata.get("title") or Path(result["path"]).stem,
                authors=[metadata.get("author")] if metadata.get("author") else [],
                abstract=abstract,
                full_text=result.get("full_text"),
                pdf_path=result["path"],
                keywords=list(sections.keys()),
            )
            papers.append(paper)

        # Merge with existing papers
        existing = context.get("papers", [])
        all_papers = existing + papers

        context["papers"] = all_papers
        context["stats"].papers_found = len(all_papers)
        self.logger.info(f"Imported {len(papers)} papers from PDFs")
        return context


class ExtractionStage(PipelineStage):
    """Extract causal chains from papers using AI."""

    def __init__(
        self,
        max_concurrent: int = 2,
        skip_existing: bool = True,
    ):
        super().__init__("extraction")
        self.max_concurrent = max_concurrent
        self.skip_existing = skip_existing

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        papers: list[PaperMetadata] = context.get("papers", [])

        if not papers:
            self.logger.warning("No papers to process")
            return context

        # Filter papers that need extraction
        papers_to_process = []
        for paper in papers:
            if self.skip_existing and paper.causal_chains:
                self.logger.debug(f"Skipping {paper.pmid or paper.doi}: already has chains")
                continue
            papers_to_process.append(paper)

        self.logger.info(f"Extracting chains from {len(papers_to_process)} papers")

        # Run batch extraction (with per-paper progress reporting if the
        # caller supplied a callback via the pipeline context)
        results = await extract_batch(
            papers_to_process,
            max_concurrent=self.max_concurrent,
            on_progress=context.get("extract_progress_callback"),
        )

        # Update papers with extracted chains
        chains_count = 0
        for result in results:
            paper = result.paper
            paper.causal_chains = result.extracted_chains
            paper.extraction_confidence = 0.8 if not result.extraction_errors else 0.5
            chains_count += len(result.extracted_chains)

            if result.extraction_errors:
                context.setdefault("errors", []).extend(result.extraction_errors)
            if result.warnings:
                context.setdefault("warnings", []).extend(result.warnings)

        context["extraction_results"] = results
        context["stats"].papers_processed = len(papers_to_process)
        context["stats"].papers_failed = sum(1 for r in results if r.extraction_errors)
        context["stats"].chains_extracted = chains_count

        self.logger.info(f"Extracted {chains_count} total chains")
        return context


class StorageStage(PipelineStage):
    """Store papers and chains in database and vector store."""

    def __init__(self):
        super().__init__("storage")

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        papers: list[PaperMetadata] = context.get("papers", [])

        if not papers:
            return context

        # Initialize DB
        init_db()
        vector_store = get_vector_store()

        stored_chains = 0

        try:
            self.logger.info(f"Processing {len(papers)} papers for storage")
            seen_pmids = set()
            for paper in papers:
                # Fresh session per paper — avoids "closed database" after rollback
                db = next(get_db())
                try:
                    # Check if paper with same PMID already exists in this batch
                    if paper.pmid and paper.pmid in seen_pmids:
                        self.logger.warning(f"Duplicate PMID {paper.pmid} in batch, skipping")
                        continue
                    if paper.pmid:
                        seen_pmids.add(paper.pmid)

                    # Check if paper with same PMID already exists
                    existing = None
                    self.logger.info(f"Paper PMID value: {paper.pmid!r}")
                    if paper.pmid:
                        existing = db.query(PaperORM).filter(PaperORM.pmid == paper.pmid).first()
                        self.logger.info(f"Existing check for PMID {paper.pmid}: {'FOUND (id=' + existing.id + ')' if existing else 'NOT FOUND'}")
                    else:
                        self.logger.warning(f"Paper has no PMID, title: {paper.title[:50]}")
                    if existing:
                        self.logger.debug(f"Paper {paper.pmid} already exists, updating")
                        # Update existing paper fields directly
                        existing.doi = paper.doi
                        existing.title = paper.title
                        existing.authors = paper.authors
                        existing.journal = paper.journal
                        existing.publication_year = paper.publication_year
                        existing.publication_date = paper.publication_date
                        existing.abstract = paper.abstract
                        existing.url = paper.url
                        existing.keywords = paper.keywords
                        existing.study_type = paper.study_type
                        existing.cell_types = [ct.value for ct in paper.cell_types]
                        existing.disease_contexts = [dc.value for dc in paper.disease_contexts]
                        existing.species = paper.species
                        existing.full_text = paper.full_text
                        existing.pdf_path = paper.pdf_path
                        existing.embedding = paper.embedding
                        existing.extraction_confidence = paper.extraction_confidence
                        existing.extracted_at = paper.extracted_at
                        existing.updated_at = datetime.utcnow()
                        paper_orm = existing
                        db.flush()
                    else:
                        # Store new paper
                        paper_orm = paper_to_orm(paper)
                        db.add(paper_orm)
                        db.flush()

                    # Store paper embedding
                    vector_store.add_paper(paper)

                    # Store chains
                    for chain in paper.causal_chains:
                        chain_orm = chain_to_orm(chain, str(paper_orm.id))
                        db.add(chain_orm)
                        db.flush()

                        # Store chain embedding
                        vector_store.add_chain(chain)
                        stored_chains += 1

                    db.commit()
                except IntegrityError as e:
                    self.logger.warning(f"Skipping paper {paper.pmid or paper.doi or paper.title[:50]}: {e}")
                    context.setdefault("errors", []).append(f"Storage skip {paper.pmid or paper.doi or paper.title[:50]}: {e}")
                    db.rollback()
                except Exception as e:
                    self.logger.warning(f"Skipping paper {paper.pmid or paper.doi or paper.title[:50]}: {e}")
                    context.setdefault("errors", []).append(f"Storage skip {paper.pmid or paper.doi or paper.title[:50]}: {e}")
                    db.rollback()
                finally:
                    db.close()

            self.logger.info(f"Stored papers and {stored_chains} chains")

        except Exception as e:
            self.logger.error(f"Storage failed: {e}")
            context.setdefault("errors", []).append(f"Storage: {e}")
            raise
        # Do NOT close vector_store — it's a shared singleton used by API endpoints
        # vector_store.close()  # removed: causes "closed database" for searches

        context["stats"].chains_stored = stored_chains
        return context


class ValidationStage(PipelineStage):
    """Validate extracted chains against known biology."""

    def __init__(self):
        super().__init__("validation")

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        papers: list[PaperMetadata] = context.get("papers", [])

        # Validation rules
        valid_channel_tf_pairs = {
            "PIEZO1": ["NF-κB", "AP-1", "STAT3", "YAP/TAZ", "HIF-1α"],
            "PIEZO2": ["NF-κB", "AP-1", "STAT3"],
            "TRPV4": ["NF-κB", "AP-1", "STAT3", "HIF-1α", "NFAT", "CREB"],
        }

        valid_tf_cytokine_pairs = {
            "NF-κB": ["IL-6", "IL-1β", "TNF-α", "IL-17", "COX-2", "MMP-1", "MMP-3", "MMP-13", "CCL2", "CXCL8"],
            "AP-1": ["IL-6", "IL-1β", "TNF-α", "MMP-1", "MMP-3", "MMP-13"],
            "STAT3": ["IL-6", "IL-17", "IL-23"],
            "HIF-1α": ["IL-6", "VEGF", "TGF-β"],
            "YAP/TAZ": ["CTGF", "CYR61", "IL-6"],
            "NFAT": ["IL-2", "TNF-α", "IL-6"],
            "CREB": ["IL-6", "IL-10"],
        }

        validated = 0
        warnings = []

        for paper in papers:
            for chain in paper.causal_chains:
                chain_warnings = []

                # Check channel-TF consistency
                for transducer in chain.transducers:
                    channel = transducer.channel.value
                    if channel in valid_channel_tf_pairs:
                        expected_tfs = valid_channel_tf_pairs[channel]
                        found_tfs = [tf.factor.value for tf in chain.transcription_factors]
                        for tf in found_tfs:
                            if tf not in expected_tfs and tf != "OTHER":
                                chain_warnings.append(
                                    f"Unusual channel-TF pair: {channel} → {tf}"
                                )

                # Check TF-cytokine consistency
                for tf_act in chain.transcription_factors:
                    tf = tf_act.factor.value
                    if tf in valid_tf_cytokine_pairs:
                        expected_cytokines = valid_tf_cytokine_pairs[tf]
                        found_cytokines = [c.cytokine.value for c in chain.cytokine_outputs]
                        for cyt in found_cytokines:
                            if cyt not in expected_cytokines and cyt != "OTHER":
                                chain_warnings.append(
                                    f"Unusual TF-cytokine pair: {tf} → {cyt}"
                                )

                if chain_warnings:
                    chain.validation_notes = "; ".join(chain_warnings)
                    warnings.extend(chain_warnings)
                else:
                    chain.is_validated = True
                    validated += 1

        if warnings:
            context.setdefault("warnings", []).extend(warnings)

        self.logger.info(f"Validated {validated}/{context['stats'].chains_extracted} chains")
        return context


class Pipeline:
    """Main pipeline orchestrator."""

    def __init__(
        self,
        stages: list[PipelineStage],
        on_stage_start=None,
        extract_progress_callback=None,
    ):
        self.stages = stages
        self.stats = PipelineStats()
        self.logger = logger.bind(pipeline=True)
        # Optional progress hooks for live status reporting (e.g. the web
        # UI's /api/pipeline/status). Signatures:
        #   on_stage_start(stage_name: str, stats: PipelineStats)
        #   extract_progress_callback(done: int, total: int, chains: int = 0)
        self.on_stage_start = on_stage_start
        self.extract_progress_callback = extract_progress_callback

    async def run(self, initial_context: dict[str, Any] | None = None) -> dict[str, Any]:
        """Run all pipeline stages sequentially."""
        context = initial_context or {}
        context["stats"] = self.stats
        if self.extract_progress_callback is not None:
            context["extract_progress_callback"] = self.extract_progress_callback

        self.logger.info(f"Starting pipeline with {len(self.stages)} stages")

        for stage in self.stages:
            stage_start = datetime.utcnow()
            self.logger.info(f"Running stage: {stage.name}")
            if self.on_stage_start is not None:
                self.on_stage_start(stage.name, self.stats)

            try:
                context = await stage.run(context)
                stage_duration = (datetime.utcnow() - stage_start).total_seconds()
                self.logger.info(f"Stage {stage.name} completed in {stage_duration:.1f}s")
            except Exception as e:
                self.logger.error(f"Stage {stage.name} failed: {e}")
                context.setdefault("errors", []).append(f"Stage {stage.name}: {e}")
                break

        self.stats.end_time = datetime.utcnow()
        self.logger.info(f"Pipeline completed in {self.stats.duration_seconds():.1f}s")
        self.logger.info(f"Stats: {self.stats.__dict__}")

        return context


# Predefined pipeline configurations
def create_literature_pipeline(
    queries: list[str],
    max_results: int = 50,
    include_pdfs: Path | None = None,
    on_stage_start=None,
    extract_progress_callback=None,
) -> Pipeline:
    """Create a full literature search and extraction pipeline."""
    stages = [
        LiteratureSearchStage(
            queries=queries,
            max_results_per_query=max_results,
            sources=["pubmed", "semantic_scholar"],
        ),
    ]

    if include_pdfs:
        stages.append(PDFImportStage(include_pdfs))

    stages.extend([
        ExtractionStage(max_concurrent=2),
        ValidationStage(),
        StorageStage(),
    ])

    return Pipeline(
        stages,
        on_stage_start=on_stage_start,
        extract_progress_callback=extract_progress_callback,
    )


def create_extraction_only_pipeline(
    papers: list[PaperMetadata],
    max_concurrent: int = 2,
) -> Pipeline:
    """Create pipeline for extracting chains from existing papers."""
    stages = [
        ExtractionStage(max_concurrent=max_concurrent),
        ValidationStage(),
        StorageStage(),
    ]

    pipeline = Pipeline(stages)
    # Pre-populate context with papers
    return pipeline


# Convenience function for direct execution
async def run_full_pipeline(
    queries: list[str],
    max_results: int = 50,
    pdf_dir: Path | None = None,
    on_stage_start=None,
    extract_progress_callback=None,
) -> dict[str, Any]:
    """Run the complete literature pipeline."""
    pipeline = create_literature_pipeline(
        queries,
        max_results,
        pdf_dir,
        on_stage_start=on_stage_start,
        extract_progress_callback=extract_progress_callback,
    )
    return await pipeline.run()


# Default queries for mechanotransduction research
DEFAULT_QUERIES = [
    "PIEZO1 mechanotransduction osteoarthritis synovium",
    "PIEZO2 TRPV4 chondrocyte mechanical loading inflammation",
    "TRPV4 fluid shear stress fibroblast like synoviocyte NF-κB",
    "barometric pressure drop joint pain mechanosensitive ion channels",
    "mechanical loading IL-6 TNF-α osteoarthritis PIEZO1",
    "cyclic strain synoviocyte TRPV4 calcium signaling",
    "substrate stiffness mesenchymal stem cell YAP TAZ osteoarthritis",
    "PIEZO1 Yoda1 chondrocyte inflammation NF-κB",
    "TRPV4 GSK205 osteoarthritis synovial inflammation",
    "mechanosensitive ion channels rheumatoid arthritis fibroblast like synoviocyte",
]
