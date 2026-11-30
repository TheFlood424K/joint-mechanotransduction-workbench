"""Academic integrity verification layer for generated content."""

from __future__ import annotations
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
import json
import hashlib
import re
from loguru import logger


class AcademicIntegrityViolation(Exception):
    """Raised when generated content fails integrity checks."""

    def __init__(
        self,
        message: str,
        violation_type: str,
        matched_source: Optional[str] = None,
        matched_text: Optional[str] = None,
        location: Optional[int] = None,
    ):
        super().__init__(message)
        self.violation_type = violation_type
        self.matched_source = matched_source
        self.matched_text = matched_text
        self.location = location


@dataclass
class VerificationLogEntry:
    """Single entry in the verification log."""
    timestamp: datetime = field(default_factory=datetime.utcnow)
    prompt_hash: str = ""
    outline_hash: str = ""
    generated_text_hash: str = ""
    status: str = "pending"  # pending, passed, failed
    violation_type: Optional[str] = None
    matched_source_ids: List[str] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["timestamp"] = self.timestamp.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VerificationLogEntry":
        data = data.copy()
        data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        return cls(**data)


@dataclass
class IntegrityConfig:
    """Configuration for integrity verification."""
    # Direct match filter settings
    window_size: int = 5  # Number of words in sliding window
    similarity_threshold: float = 0.95  # Threshold for flagging
    min_match_length: int = 30  # Minimum characters for a match

    # Verification log settings
    log_path: Path = Path("./data/verification_log.jsonl")
    max_log_entries: int = 10000

    # Source tracking
    require_citations: bool = True
    citation_format: str = "[{id}]"  # Format for citation keys

    # Enforcement
    strict_mode: bool = True  # Raise exception on violation
    warn_only: bool = False  # Only warn, don't fail


class DirectMatchVectorFilter:
    """
    Sliding-window token hashing filter for detecting verbatim copying.

    Uses 5-word sliding windows with SHA256 hashing for efficient
    comparison against source corpus.
    """

    def __init__(self, config: Optional[IntegrityConfig] = None):
        self.config = config or IntegrityConfig()
        self.source_hashes: Dict[str, Set[str]] = {}  # source_id -> set of window hashes
        self.source_texts: Dict[str, str] = {}  # source_id -> full text
        self._initialized = False

    def _normalize_text(self, text: str) -> List[str]:
        """Normalize text into word tokens."""
        # Lowercase, remove extra whitespace, keep alphanumeric and basic punctuation
        text = re.sub(r'\s+', ' ', text.lower().strip())
        # Split on word boundaries
        words = re.findall(r'\b\w+\b', text)
        return words

    def _window_hashes(self, words: List[str], window_size: int = None) -> List[str]:
        """Generate hashes for all sliding windows of given size."""
        window_size = window_size or self.config.window_size
        hashes = []

        for i in range(len(words) - window_size + 1):
            window = " ".join(words[i:i + window_size])
            hash_val = hashlib.sha256(window.encode()).hexdigest()[:16]
            hashes.append(hash_val)

        return hashes

    def add_source(self, source_id: str, text: str):
        """Add a source document to the filter."""
        words = self._normalize_text(text)
        hashes = self._window_hashes(words)
        self.source_hashes[source_id] = set(hashes)
        self.source_texts[source_id] = text
        self._initialized = True
        logger.debug(f"Added source {source_id} with {len(hashes)} window hashes")

    def add_sources(self, sources: Dict[str, str]):
        """Add multiple sources at once."""
        for source_id, text in sources.items():
            self.add_source(source_id, text)

    def check_text(self, text: str, source_ids: Optional[List[str]] = None) -> List[Tuple[str, str, int]]:
        """
        Check text against sources for direct matches.

        Returns list of (source_id, matched_text, position) tuples.
        """
        if not self._initialized:
            return []

        words = self._normalize_text(text)
        if len(words) < self.config.window_size:
            return []

        matches = []
        check_sources = source_ids or list(self.source_hashes.keys())

        for source_id in check_sources:
            source_hashes = self.source_hashes.get(source_id, set())
            source_text = self.source_texts.get(source_id, "")
            source_words = self._normalize_text(source_text)

            # Check each window
            for i in range(len(words) - self.config.window_size + 1):
                window = " ".join(words[i:i + self.config.window_size])
                window_hash = hashlib.sha256(window.encode()).hexdigest()[:16]

                if window_hash in source_hashes:
                    # Verify actual text match (handle hash collisions)
                    # Find position in source
                    try:
                        source_pos = " ".join(source_words).index(window)
                        matched_text = window
                    except ValueError:
                        # Hash collision, skip
                        continue

                    if len(matched_text) >= self.config.min_match_length:
                        matches.append((source_id, matched_text, i))

        return matches

    def verify(
        self,
        text: str,
        source_ids: Optional[List[str]] = None,
        raise_on_violation: bool = None
    ) -> bool:
        """
        Verify text passes integrity check.

        Returns True if clean, False if violations found.
        Raises AcademicIntegrityViolation if strict_mode and raise_on_violation.
        """
        matches = self.check_text(text, source_ids)

        if matches:
            # Group matches by source
            by_source: Dict[str, List[Tuple[str, int]]] = {}
            for source_id, matched_text, pos in matches:
                if source_id not in by_source:
                    by_source[source_id] = []
                by_source[source_id].append((matched_text, pos))

            # Report first violation
            first_source = list(by_source.keys())[0]
            first_match = by_source[first_source][0]

            msg = (
                f"Direct match detected with source '{first_source}': "
                f"'{first_match[0][:100]}...' at position {first_match[1]}"
            )

            logger.warning(f"Integrity violation: {msg}")

            if raise_on_violation is None:
                raise_on_violation = self.config.strict_mode

            if raise_on_violation and not self.config.warn_only:
                raise AcademicIntegrityViolation(
                    message=msg,
                    violation_type="direct_match",
                    matched_source=first_source,
                    matched_text=first_match[0],
                    location=first_match[1],
                )

            return False

        return True


class VerificationLogger:
    """Append-only JSONL logger for verification events."""

    def __init__(self, config: Optional[IntegrityConfig] = None):
        self.config = config or IntegrityConfig()
        self.config.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, entry: VerificationLogEntry):
        """Append entry to log file."""
        with open(self.config.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry.to_dict()) + "\n")

        # Rotate if too large
        self._maybe_rotate()

    def _maybe_rotate(self):
        """Rotate log if it exceeds max entries."""
        try:
            with open(self.config.log_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            if len(lines) > self.config.max_log_entries:
                # Keep last max_log_entries
                with open(self.config.log_path, "w", encoding="utf-8") as f:
                    f.writelines(lines[-self.config.max_log_entries:])
                logger.info(f"Rotated verification log to {self.config.max_log_entries} entries")
        except Exception as e:
            logger.warning(f"Log rotation failed: {e}")

    def get_recent(self, limit: int = 100) -> List[VerificationLogEntry]:
        """Get recent log entries."""
        entries = []
        try:
            with open(self.config.log_path, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        entries.append(VerificationLogEntry.from_dict(json.loads(line)))
        except FileNotFoundError:
            return []

        return entries[-limit:]

    def get_stats(self) -> Dict[str, Any]:
        """Get log statistics."""
        entries = self.get_recent(self.config.max_log_entries)
        return {
            "total_entries": len(entries),
            "passed": sum(1 for e in entries if e.status == "passed"),
            "failed": sum(1 for e in entries if e.status == "failed"),
            "pending": sum(1 for e in entries if e.status == "pending"),
            "violation_types": list(set(e.violation_type for e in entries if e.violation_type)),
        }


# Global instances
_integrity_filter: Optional[DirectMatchVectorFilter] = None
_verification_logger: Optional[VerificationLogger] = None
_default_config: Optional[IntegrityConfig] = None


def get_integrity_config() -> IntegrityConfig:
    """Get or create default integrity config."""
    global _default_config
    if _default_config is None:
        _default_config = IntegrityConfig()
    return _default_config


def get_integrity_filter() -> DirectMatchVectorFilter:
    """Get or create global integrity filter."""
    global _integrity_filter
    if _integrity_filter is None:
        _integrity_filter = DirectMatchVectorFilter(get_integrity_config())
    return _integrity_filter


def get_verification_logger() -> VerificationLogger:
    """Get or create global verification logger."""
    global _verification_logger
    if _verification_logger is None:
        _verification_logger = VerificationLogger(get_integrity_config())
    return _verification_logger


def build_integrity_index(
    papers: List["PaperMetadata"],
    filter_instance: Optional[DirectMatchVectorFilter] = None
) -> DirectMatchVectorFilter:
    """
    Build integrity index from paper corpus.

    Uses abstracts and full text as source material for matching.
    """
    filter_instance = filter_instance or get_integrity_filter()

    for paper in papers:
        source_id = paper.pmid or paper.doi or str(paper.id)

        # Combine abstract and full text
        source_text = ""
        if paper.abstract:
            source_text += paper.abstract + "\n\n"
        if paper.full_text:
            source_text += paper.full_text

        if source_text.strip():
            filter_instance.add_source(source_id, source_text)

    logger.info(f"Built integrity index with {len(filter_instance.source_hashes)} sources")
    return filter_instance


def verify_generated_text(
    text: str,
    prompt: str = "",
    outline: str = "",
    source_ids: Optional[List[str]] = None,
    filter_instance: Optional[DirectMatchVectorFilter] = None,
    logger_instance: Optional[VerificationLogger] = None,
    config: Optional[IntegrityConfig] = None,
) -> VerificationLogEntry:
    """
    Verify generated text against source corpus and log result.

    This is the main entry point for checking AI-generated content.
    """
    config = config or get_integrity_config()
    filter_instance = filter_instance or get_integrity_filter()
    logger_instance = logger_instance or get_verification_logger()

    # Create hashes for tracking
    prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()[:16]
    outline_hash = hashlib.sha256(outline.encode()).hexdigest()[:16]
    text_hash = hashlib.sha256(text.encode()).hexdigest()[:16]

    entry = VerificationLogEntry(
        prompt_hash=prompt_hash,
        outline_hash=outline_hash,
        generated_text_hash=text_hash,
        status="pending",
    )

    try:
        # Run verification
        passed = filter_instance.verify(text, source_ids, raise_on_violation=False)

        if passed:
            entry.status = "passed"
        else:
            entry.status = "failed"
            entry.violation_type = "direct_match"
            # Find which sources matched
            matches = filter_instance.check_text(text, source_ids)
            entry.matched_source_ids = list(set(m[0] for m in matches))

    except AcademicIntegrityViolation as e:
        entry.status = "failed"
        entry.violation_type = e.violation_type
        entry.matched_source_ids = [e.matched_source] if e.matched_source else []
        entry.details = {
            "matched_text": e.matched_text,
            "location": e.location,
        }

        if config.strict_mode and not config.warn_only:
            raise

    except Exception as e:
        entry.status = "failed"
        entry.violation_type = "error"
        entry.details = {"error": str(e)}
        logger.error(f"Verification error: {e}")

    # Log the result
    logger_instance.log(entry)

    return entry


def check_citation_coverage(
    text: str,
    required_citations: List[str],
    citation_format: str = None
) -> Tuple[bool, List[str]]:
    """
    Check that all required citations appear in the generated text.

    Returns (all_present, missing_citations).
    """
    config = get_integrity_config()
    citation_format = citation_format or config.citation_format

    missing = []
    for cite_id in required_citations:
        citation_marker = citation_format.format(id=cite_id)
        if citation_marker not in text:
            missing.append(cite_id)

    return len(missing) == 0, missing


# Re-export PaperMetadata for type hints
from mechanotransduction_workbench.core.models import PaperMetadata
