"""Core text compilation with academic integrity verification.

Phase 4 implementation: Orchestrates literature review generation,
Markdown export, and integrity verification to produce publication-ready
academic text with citation tracking and plagiarism detection.
"""

from __future__ import annotations
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import json
import asyncio
from loguru import logger

from mechanotransduction_workbench.core.models import (
    PaperMetadata, ChannelType, Cytokine,
)
from mechanotransduction_workbench.ai.synthesis import (
    SynthesisAgent, LiteratureReviewSection,
    generate_literature_review, export_review_markdown,
)
from mechanotransduction_workbench.core.integrity import (
    DirectMatchVectorFilter, VerificationLogger, IntegrityConfig,
    build_integrity_index, verify_generated_text, check_citation_coverage,
    AcademicIntegrityViolation, get_integrity_config,
)


# ─── Data models ───────────────────────────────────────────────────────────

@dataclass
class CompilationResult:
    """Result of core text compilation."""
    markdown_content: str
    review_sections: List[LiteratureReviewSection]
    integrity_report: Dict[str, Any]
    citations_covered: List[str]
    citations_missing: List[str]
    word_count: int
    section_count: int
    compiled_at: datetime = field(default_factory=datetime.utcnow)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


@dataclass
class CompilationConfig:
    """Configuration for text compilation."""
    topic: str = "Mechanosensitive Ion Channels in Rheumatic Conditions"
    sections: Optional[List[str]] = None
    authors: List[str] = field(default_factory=lambda: ["Research Team"])
    abstract: str = ""
    target_word_count: int = 5000
    strict_integrity: bool = True
    verify_citations: bool = True
    output_path: Optional[str] = None


# ─── Core compilation logic ────────────────────────────────────────────────

class CoreTextCompiler:
    """Orchestrates literature review generation with integrity verification.

    This class combines:
    1. Literature review generation via SynthesisAgent
    2. Academic Markdown export with front matter
    3. Integrity verification via DirectMatchVectorFilter
    4. Citation coverage checking
    5. Final output with compliance report
    """

    def __init__(
        self,
        config: Optional[CompilationConfig] = None,
        integrity_filter: Optional[DirectMatchVectorFilter] = None,
    ):
        self.config = config or CompilationConfig()
        self.integrity_filter = integrity_filter
        self.verification_logger = VerificationLogger(get_integrity_config())

    async def compile_literature_review(
        self,
        papers: List[PaperMetadata],
        additional_sources: Optional[Dict[str, str]] = None,
        review_sections: Optional[List[LiteratureReviewSection]] = None,
    ) -> CompilationResult:
        """Compile complete literature review with integrity verification.

        Args:
            papers: List of papers with extracted causal chains
            additional_sources: Optional dict of source_id -> text for integrity index
            review_sections: Optional pre-built review sections (bypasses LLM generation)

        Returns:
            CompilationResult with markdown, integrity report, and metadata
        """
        result = CompilationResult(
            markdown_content="",
            review_sections=[],
            integrity_report={},
            citations_covered=[],
            citations_missing=[],
            word_count=0,
            section_count=0,
        )

        # Step 1: Build integrity index from paper corpus
        logger.info("Building integrity index from paper corpus...")
        try:
            if self.integrity_filter is None:
                self.integrity_filter = build_integrity_index(papers)

            # Add additional sources if provided
            if additional_sources:
                for source_id, text in additional_sources.items():
                    self.integrity_filter.add_source(source_id, text)

            logger.info(f"Integrity index built with {len(self.integrity_filter.source_hashes)} sources")
        except Exception as e:
            result.errors.append(f"Failed to build integrity index: {e}")
            logger.error(f"Integrity index build failed: {e}")

        # Step 2: Generate literature review (or use pre-built sections)
        logger.info("Generating literature review...")
        try:
            if review_sections is None:
                synthesis_agent = SynthesisAgent()
                review_sections = await synthesis_agent.generate_literature_review(
                    papers=papers,
                    topic=self.config.topic,
                    target_sections=self.config.sections,
                )
                await synthesis_agent.close()
            else:
                logger.info(f"Using pre-built review sections ({len(review_sections)} provided)")

            result.review_sections = review_sections
            result.section_count = len(review_sections)
            result.word_count = sum(s.word_count for s in review_sections)

            # Collect all citations
            all_citations = []
            for section in review_sections:
                all_citations.extend(section.citations)
            result.citations_covered = list(dict.fromkeys(all_citations))

            logger.info(f"Generated {len(review_sections)} sections, {result.word_count} total words")
        except Exception as e:
            result.errors.append(f"Literature review generation failed: {e}")
            logger.error(f"Literature review generation failed: {e}")
            return result

        # Step 3: Export to academic Markdown
        logger.info("Exporting to academic Markdown...")
        try:
            markdown = await export_review_markdown(
                review_sections=review_sections,
                title=self.config.topic,
                authors=self.config.authors,
                abstract=self.config.abstract,
                bibliography=papers,
            )
            result.markdown_content = markdown
        except Exception as e:
            result.errors.append(f"Markdown export failed: {e}")
            logger.error(f"Markdown export failed: {e}")
            return result

        # Step 4: Verify citation coverage
        if self.config.verify_citations:
            logger.info("Verifying citation coverage...")
            try:
                all_present, missing = check_citation_coverage(
                    markdown,
                    result.citations_covered,
                    citation_format="[{id}]",
                )
                result.citations_missing = missing
                if missing:
                    result.warnings.append(f"Missing citations in output: {missing}")
                    logger.warning(f"Citation coverage incomplete: {len(missing)} missing")
            except Exception as e:
                result.warnings.append(f"Citation coverage check failed: {e}")
                logger.warning(f"Citation coverage check failed: {e}")

        # Step 5: Integrity verification
        if self.integrity_filter and self.config.strict_integrity:
            logger.info("Running integrity verification...")
            try:
                # Verify the full markdown content
                entry = verify_generated_text(
                    text=markdown,
                    prompt=f"Literature review on {self.config.topic}",
                    outline=self._build_outline_string(review_sections),
                    source_ids=[p.pmid or p.doi or str(p.id) for p in papers],
                    filter_instance=self.integrity_filter,
                    logger_instance=self.verification_logger,
                )

                result.integrity_report = {
                    "status": entry.status,
                    "prompt_hash": entry.prompt_hash,
                    "outline_hash": entry.outline_hash,
                    "text_hash": entry.generated_text_hash,
                    "violation_type": entry.violation_type,
                    "matched_sources": entry.matched_source_ids,
                    "details": entry.details,
                    "verified_at": entry.timestamp.isoformat(),
                }

                if entry.status == "failed":
                    if entry.violation_type == "direct_match":
                        result.errors.append(
                            f"Integrity violation: Direct match with source {entry.matched_source_ids}"
                        )
                        logger.error(f"Integrity violation detected: {entry.matched_source_ids}")
                    else:
                        result.warnings.append(
                            f"Integrity check warning: {entry.violation_type}"
                        )
                else:
                    logger.info("Integrity verification passed")

            except AcademicIntegrityViolation as e:
                result.errors.append(f"Integrity violation: {e.message}")
                logger.error(f"Academic integrity violation: {e.message}")
            except Exception as e:
                result.warnings.append(f"Integrity verification error: {e}")
                logger.warning(f"Integrity verification error: {e}")

        # Step 6: Save output if path specified
        if self.config.output_path:
            try:
                output_path = Path(self.config.output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(markdown, encoding="utf-8")

                # Also save integrity report
                report_path = output_path.with_suffix(".integrity.json")
                report_path.write_text(
                    json.dumps(result.integrity_report, indent=2),
                    encoding="utf-8"
                )
                logger.info(f"Output saved to {output_path}")
                logger.info(f"Integrity report saved to {report_path}")
            except Exception as e:
                result.warnings.append(f"Failed to save output: {e}")
                logger.warning(f"Failed to save output: {e}")

        return result

    def _build_outline_string(self, sections: List[LiteratureReviewSection]) -> str:
        """Build outline string for integrity tracking."""
        return "\n".join(f"## {s.title}" for s in sections)

    async def close(self):
        """Clean up resources."""
        if self.integrity_filter:
            # Filter doesn't need explicit cleanup
            pass


# ─── Convenience functions ─────────────────────────────────────────────────

async def compile_review_with_integrity(
    papers: List[PaperMetadata],
    topic: str = "Mechanosensitive Ion Channels in Rheumatic Conditions",
    sections: Optional[List[str]] = None,
    authors: Optional[List[str]] = None,
    output_path: Optional[str] = None,
    strict: bool = True,
    review_sections: Optional[List["LiteratureReviewSection"]] = None,
) -> CompilationResult:
    """Convenience function to compile a review with full integrity checking.

    Args:
        papers: List of papers with extracted causal chains
        topic: Review topic
        sections: Optional specific section titles
        authors: Author list
        output_path: Optional path to save Markdown
        strict: Enable strict integrity verification
        review_sections: Optional pre-built review sections (bypasses LLM)

    Returns:
        CompilationResult with markdown, integrity report, and metadata
    """
    config = CompilationConfig(
        topic=topic,
        sections=sections,
        authors=authors or ["Research Team"],
        output_path=output_path,
        strict_integrity=strict,
    )

    # Build integrity filter from papers
    integrity_filter = build_integrity_index(papers)

    compiler = CoreTextCompiler(config=config, integrity_filter=integrity_filter)
    result = await compiler.compile_literature_review(papers, review_sections=review_sections)
    await compiler.close()

    return result


async def generate_final_report(
    papers: List[PaperMetadata],
    output_dir: str = "./output",
    topic: str = "Mechanosensitive Ion Channels in Rheumatic Conditions",
    review_sections: Optional[List["LiteratureReviewSection"]] = None,
) -> Dict[str, str]:
    """Generate the complete final report package.

    Produces:
    - main_review.md: Full academic Markdown
    - integrity_report.json: Integrity verification results
    - citation_report.json: Citation coverage analysis
    - summary.json: Compilation summary

    Args:
        papers: List of papers with causal chains
        output_dir: Output directory
        topic: Review topic
        review_sections: Optional pre-built review sections (bypasses LLM)

    Returns:
        Dict of generated file paths
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # Compile with integrity
    result = await compile_review_with_integrity(
        papers=papers,
        topic=topic,
        output_path=str(output_path / "main_review.md"),
        strict=True,
        review_sections=review_sections,
    )

    # Save additional reports
    paths = {
        "markdown": str(output_path / "main_review.md"),
        "integrity_report": str(output_path / "main_review.integrity.json"),
    }

    # Citation report
    citation_report = {
        "total_citations_in_review": len(result.citations_covered),
        "citations_covered": result.citations_covered,
        "citations_missing": result.citations_missing,
        "coverage_ratio": (
            len(result.citations_covered) / max(1, len(result.citations_covered) + len(result.citations_missing))
        ),
    }
    citation_path = output_path / "citation_report.json"
    citation_path.write_text(json.dumps(citation_report, indent=2))
    paths["citation_report"] = str(citation_path)

    # Summary report
    summary = {
        "topic": topic,
        "papers_analyzed": len(papers),
        "sections_generated": result.section_count,
        "total_word_count": result.word_count,
        "citations_included": len(result.citations_covered),
        "citations_missing": len(result.citations_missing),
        "integrity_verified": result.integrity_report.get("status") == "passed",
        "integrity_status": result.integrity_report.get("status", "unknown"),
        "compiled_at": result.compiled_at.isoformat(),
        "warnings": result.warnings,
        "errors": result.errors,
    }
    summary_path = output_path / "compilation_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2))
    paths["summary"] = str(summary_path)

    logger.info(f"Final report package generated in {output_dir}")
    return paths


# ─── Batch compilation for multiple topics ────────────────────────────────

async def compile_multiple_reviews(
    papers: List[PaperMetadata],
    topics: List[str],
    output_dir: str = "./output",
    shared_integrity_filter: Optional[DirectMatchVectorFilter] = None,
) -> List[CompilationResult]:
    """Compile multiple reviews for different topics from the same paper corpus.

    Uses a shared integrity filter for consistency across reviews.
    """
    if shared_integrity_filter is None:
        shared_integrity_filter = build_integrity_index(papers)

    results = []
    for topic in topics:
        logger.info(f"Compiling review for topic: {topic}")
        config = CompilationConfig(
            topic=topic,
            output_path=str(Path(output_dir) / f"review_{topic.lower().replace(' ', '_')}.md"),
            strict_integrity=True,
        )
        compiler = CoreTextCompiler(config=config, integrity_filter=shared_integrity_filter)
        result = await compiler.compile_literature_review(papers)
        await compiler.close()
        results.append(result)

    return results


# ─── CLI integration ──────────────────────────────────────────────────────

async def cli_compile(
    paper_ids: Optional[List[str]] = None,
    topic: str = "Mechanosensitive Ion Channels in Rheumatic Conditions",
    sections: Optional[List[str]] = None,
    output: Optional[str] = None,
    strict: bool = True,
):
    """CLI entry point for text compilation."""
    from mechanotransduction_workbench.core.database import get_db, PaperORM, orm_to_paper

    db = next(get_db())
    try:
        query = db.query(PaperORM)
        if paper_ids:
            query = query.filter(PaperORM.id.in_(paper_ids))
        papers_orm = query.all()
        papers = [orm_to_paper(p) for p in papers_orm]
    finally:
        db.close()

    if not papers:
        logger.error("No papers found")
        return

    result = await compile_review_with_integrity(
        papers=papers,
        topic=topic,
        sections=sections,
        output_path=output,
        strict=strict,
    )

    if result.errors:
        logger.error(f"Compilation completed with errors: {result.errors}")
    else:
        logger.info(f"Compilation successful: {result.word_count} words, "
                    f"{result.section_count} sections, integrity: {result.integrity_report.get('status', 'unknown')}")

    return result