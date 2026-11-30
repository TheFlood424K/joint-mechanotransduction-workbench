"""PDF ingestion and text extraction for local papers."""

from __future__ import annotations
from typing import Optional, List, Dict, Any
from pathlib import Path
import pdfplumber
import PyPDF2
from loguru import logger


class PDFIngestor:
    """Extract text and metadata from PDF files."""

    def __init__(self):
        pass

    def extract_text(self, pdf_path: Path) -> str:
        """Extract full text from PDF using pdfplumber (better for scientific papers)."""
        text_parts = []

        try:
            with pdfplumber.open(pdf_path) as pdf:
                for i, page in enumerate(pdf.pages):
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(f"--- Page {i+1} ---\n{page_text}")
        except Exception as e:
            logger.warning(f"pdfplumber failed for {pdf_path}: {e}, trying PyPDF2")
            return self._extract_with_pypdf2(pdf_path)

        return "\n\n".join(text_parts)

    def _extract_with_pypdf2(self, pdf_path: Path) -> str:
        """Fallback extraction using PyPDF2."""
        text_parts = []

        try:
            with open(pdf_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for i, page in enumerate(reader.pages):
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(f"--- Page {i+1} ---\n{page_text}")
        except Exception as e:
            logger.error(f"PyPDF2 also failed for {pdf_path}: {e}")
            return ""

        return "\n\n".join(text_parts)

    def extract_metadata(self, pdf_path: Path) -> Dict[str, Any]:
        """Extract PDF metadata."""
        metadata = {}

        try:
            with open(pdf_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                if reader.metadata:
                    metadata = {
                        "title": reader.metadata.get("/Title", ""),
                        "author": reader.metadata.get("/Author", ""),
                        "subject": reader.metadata.get("/Subject", ""),
                        "creator": reader.metadata.get("/Creator", ""),
                        "producer": reader.metadata.get("/Producer", ""),
                        "creation_date": reader.metadata.get("/CreationDate", ""),
                        "modification_date": reader.metadata.get("/ModDate", ""),
                    }
        except Exception as e:
            logger.warning(f"Failed to extract PDF metadata: {e}")

        return metadata

    def extract_sections(self, pdf_path: Path) -> Dict[str, str]:
        """Attempt to extract structured sections from PDF."""
        full_text = self.extract_text(pdf_path)

        # Common section headers in scientific papers
        section_patterns = [
            "abstract", "introduction", "background", "methods", "materials and methods",
            "results", "discussion", "conclusion", "conclusions", "references",
            "acknowledgments", "funding", "conflict of interest", "author contributions"
        ]

        sections = {}
        lines = full_text.split("\n")
        current_section = "preamble"
        current_content = []

        for line in lines:
            line_lower = line.strip().lower()

            # Check if line is a section header
            is_header = False
            for pattern in section_patterns:
                if line_lower == pattern or line_lower.startswith(pattern + " ") or line_lower.endswith(" " + pattern):
                    # Save previous section
                    if current_content:
                        sections[current_section] = "\n".join(current_content).strip()
                    # Start new section
                    current_section = pattern
                    current_content = []
                    is_header = True
                    break

            if not is_header:
                current_content.append(line)

        # Save last section
        if current_content:
            sections[current_section] = "\n".join(current_content).strip()

        return sections

    def ingest_pdf(self, pdf_path: Path) -> Dict[str, Any]:
        """Full PDF ingestion: text, metadata, and sections."""
        logger.info(f"Ingesting PDF: {pdf_path}")

        text = self.extract_text(pdf_path)
        metadata = self.extract_metadata(pdf_path)
        sections = self.extract_sections(pdf_path)

        return {
            "path": str(pdf_path),
            "full_text": text,
            "metadata": metadata,
            "sections": sections,
            "page_count": text.count("--- Page") if text else 0,
        }


def ingest_pdf_directory(pdf_dir: Path, pattern: str = "*.pdf") -> List[Dict[str, Any]]:
    """Ingest all PDFs in a directory."""
    ingestor = PDFIngestor()
    results = []

    for pdf_path in pdf_dir.glob(pattern):
        try:
            result = ingestor.ingest_pdf(pdf_path)
            results.append(result)
        except Exception as e:
            logger.error(f"Failed to ingest {pdf_path}: {e}")
            results.append({
                "path": str(pdf_path),
                "error": str(e),
            })

    return results
