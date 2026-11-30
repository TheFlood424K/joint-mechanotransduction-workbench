"""Tests for academic integrity verification."""

import pytest
import tempfile
from pathlib import Path
from mechanotransduction_workbench.core.integrity import (
    AcademicIntegrityViolation,
    IntegrityConfig,
    DirectMatchVectorFilter,
    VerificationLogger,
    VerificationLogEntry,
    build_integrity_index,
    verify_generated_text,
    check_citation_coverage,
)
from mechanotransduction_workbench.core.models import PaperMetadata


class TestDirectMatchVectorFilter:
    def test_basic_filter(self):
        config = IntegrityConfig(window_size=5, min_match_length=20)
        filter = DirectMatchVectorFilter(config)

        # Add source text
        source_text = "PIEZO1 is a mechanosensitive ion channel that responds to mechanical stimuli."
        filter.add_source("paper1", source_text)

        # Test exact match (should be detected)
        test_text = "PIEZO1 is a mechanosensitive ion channel that responds to mechanical stimuli."
        matches = filter.check_text(test_text)
        assert len(matches) > 0
        assert matches[0][0] == "paper1"

    def test_no_false_positive_on_different_text(self):
        config = IntegrityConfig(window_size=5, min_match_length=20)
        filter = DirectMatchVectorFilter(config)

        filter.add_source("paper1", "PIEZO1 is a mechanosensitive ion channel.")

        # Different text about same topic
        test_text = "TRPV4 is another mechanosensitive channel involved in osmotic sensing."
        matches = filter.check_text(test_text)
        assert len(matches) == 0

    def test_partial_overlap_not_flagged(self):
        config = IntegrityConfig(window_size=5, min_match_length=30)
        filter = DirectMatchVectorFilter(config)

        filter.add_source("paper1", "PIEZO1 channels are activated by mechanical forces in cells.")

        # Short overlap - should not trigger (min_match_length=30)
        test_text = "PIEZO1 channels are important for mechanobiology."
        matches = filter.check_text(test_text)
        # 5-word windows from test: "PIEZO1 channels are important for", "channels are important for mechanobiology"
        # Source windows: "PIEZO1 channels are activated by", "channels are activated by mechanical", etc.
        # No 5-word exact match, so should be 0
        assert len(matches) == 0

    def test_verify_clean_text(self):
        config = IntegrityConfig(window_size=5, strict_mode=False, warn_only=True)
        filter = DirectMatchVectorFilter(config)

        filter.add_source("paper1", "PIEZO1 mediates calcium influx in response to shear stress.")

        # Original text
        clean_text = "Our study shows that TRPV4 also responds to mechanical stimuli in chondrocytes."
        assert filter.verify(clean_text) == True

    def test_verify_detects_copy(self):
        config = IntegrityConfig(window_size=5, strict_mode=False, warn_only=True)
        filter = DirectMatchVectorFilter(config)

        source = "Mechanical activation of PIEZO1 leads to calcium influx and NF-κB activation."
        filter.add_source("paper1", source)

        # Copied text
        copied_text = "Mechanical activation of PIEZO1 leads to calcium influx and NF-κB activation in synovial fibroblasts."
        assert filter.verify(copied_text) == False


class TestVerificationLogger:
    def test_log_entry(self, tmp_path):
        config = IntegrityConfig(log_path=tmp_path / "verify_log.jsonl")
        logger = VerificationLogger(config)

        entry = VerificationLogEntry(
            prompt_hash="abc123",
            outline_hash="def456",
            generated_text_hash="ghi789",
            status="passed",
        )

        logger.log(entry)

        # Read back
        recent = logger.get_recent(10)
        assert len(recent) == 1
        assert recent[0].prompt_hash == "abc123"
        assert recent[0].status == "passed"

    def test_log_stats(self, tmp_path):
        config = IntegrityConfig(log_path=tmp_path / "verify_log.jsonl")
        logger = VerificationLogger(config)

        logger.log(VerificationLogEntry(
            prompt_hash="1", outline_hash="1", generated_text_hash="1",
            status="passed"
        ))
        logger.log(VerificationLogEntry(
            prompt_hash="2", outline_hash="2", generated_text_hash="2",
            status="failed", violation_type="direct_match"
        ))
        logger.log(VerificationLogEntry(
            prompt_hash="3", outline_hash="3", generated_text_hash="3",
            status="pending"
        ))

        stats = logger.get_stats()
        assert stats["total_entries"] == 3
        assert stats["passed"] == 1
        assert stats["failed"] == 1
        assert stats["pending"] == 1
        assert "direct_match" in stats["violation_types"]


class TestBuildIntegrityIndex:
    def test_build_from_papers(self):
        papers = [
            PaperMetadata(
                pmid="11111111",
                title="Paper 1",
                abstract="PIEZO1 is a mechanosensitive channel.",
                full_text="Full text about PIEZO1 and calcium signaling.",
            ),
            PaperMetadata(
                pmid="22222222",
                title="Paper 2",
                abstract="TRPV4 responds to osmotic stress.",
            ),
        ]

        filter = build_integrity_index(papers)

        assert "11111111" in filter.source_hashes
        assert "22222222" in filter.source_hashes
        assert len(filter.source_hashes["11111111"]) > 0


class TestVerifyGeneratedText:
    def test_verify_passes(self):
        import tempfile
        config = IntegrityConfig(strict_mode=False, warn_only=True)
        filter = DirectMatchVectorFilter(config)
        with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as f:
            log_path = f.name
        logger = VerificationLogger(IntegrityConfig(log_path=Path(log_path)))

        filter.add_source("paper1", "PIEZO1 mediates mechanotransduction in osteoarthritis.")

        entry = verify_generated_text(
            text="Our findings show TRPV4 is also important in chondrocytes.",
            prompt="Write about TRPV4",
            outline="TRPV4 in chondrocytes",
            filter_instance=filter,
            logger_instance=logger,
            config=config,
        )

        assert entry.status == "passed"

    def test_verify_fails_on_copy(self):
        import tempfile
        config = IntegrityConfig(strict_mode=False, warn_only=True)
        filter = DirectMatchVectorFilter(config)
        with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as f:
            log_path = f.name
        logger = VerificationLogger(IntegrityConfig(log_path=Path(log_path)))

        source = "PIEZO1 mediates mechanotransduction in osteoarthritis synovial fibroblasts."
        filter.add_source("paper1", source)

        entry = verify_generated_text(
            text="PIEZO1 mediates mechanotransduction in osteoarthritis synovial fibroblasts as we demonstrate.",
            prompt="Summarize PIEZO1 paper",
            outline="PIEZO1 in OA",
            filter_instance=filter,
            logger_instance=logger,
            config=config,
        )

        assert entry.status == "failed"
        assert entry.violation_type == "direct_match"
        assert "paper1" in entry.matched_source_ids


class TestCitationCoverage:
    def test_all_citations_present(self):
        text = "PIEZO1 is important [11111111]. TRPV4 also plays a role [22222222]."
        required = ["11111111", "22222222"]

        all_present, missing = check_citation_coverage(text, required)
        assert all_present == True
        assert missing == []

    def test_missing_citations(self):
        text = "PIEZO1 is important [11111111]."
        required = ["11111111", "22222222"]

        all_present, missing = check_citation_coverage(text, required)
        assert all_present == False
        assert missing == ["22222222"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])