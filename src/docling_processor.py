"""
docling_processor.py — Document Ingestion & Parsing Layer
===========================================================
Wraps the `docling` library to:
  - Convert documents (PDF, DOCX, PPTX, HTML, images, …) to DoclingDocument
  - Export to Markdown, JSON, plain text
  - Extract tables as pandas DataFrames
  - Provide chunked text (for NLP downstream processing)
  - Collect document metadata and structural elements

C++ Note
---------
The `docling` library itself is pure Python, but it calls PyTorch/ONNX models
for layout analysis and table structure detection. The heavy NLP C++ core is
provided by `docling-nlp` (see nlp_processor.py), which is compiled via pybind11.
"""

import json
from pathlib import Path
from typing import Optional, Union
from dataclasses import dataclass, field

from loguru import logger

from src.utils import (
    is_ocr_enabled, is_table_extraction_enabled,
    get_max_pages, make_timestamped_dir, save_json, save_text,
)


# ---------------------------------------------------------------------------
# Data classes for processed results
# ---------------------------------------------------------------------------

@dataclass
class DoclingProcessingResult:
    """Holds all artefacts produced by docling document conversion."""
    source: str                                  # Original source path/URL
    markdown: str = ""                           # Markdown export
    plain_text: str = ""                         # Plain-text export
    doc_json: dict = field(default_factory=dict) # Lossless JSON representation
    tables: list = field(default_factory=list)   # list of pandas DataFrames
    metadata: dict = field(default_factory=dict) # Page count, title, etc.
    chunks: list[str] = field(default_factory=list) # Text chunks for NLP
    error: Optional[str] = None                  # Error message if conversion failed


# ---------------------------------------------------------------------------
# Core processor class
# ---------------------------------------------------------------------------

class DoclingProcessor:
    """
    Wraps docling.DocumentConverter to convert documents and extract content.

    Usage:
        processor = DoclingProcessor()
        result = processor.convert("path/to/file.pdf")
    """

    def __init__(self):
        """
        Lazy-initialize the DocumentConverter.
        The converter is only instantiated on the first call to avoid
        loading heavy models at import time.
        """
        self._converter = None
        logger.info("DoclingProcessor initialized (converter not yet loaded)")

    def _get_converter(self):
        """
        Lazily load the DocumentConverter with configured pipeline options.
        Docling supports PdfPipelineOptions for fine-tuning OCR and table extraction.
        """
        if self._converter is not None:
            return self._converter

        try:
            # --- Core import: docling DocumentConverter ---
            from docling.document_converter import DocumentConverter
            from docling.datamodel.pipeline_options import PdfPipelineOptions

            # Configure the PDF pipeline
            pipeline_opts = PdfPipelineOptions()
            pipeline_opts.do_ocr = is_ocr_enabled()          # OCR for scanned PDFs
            pipeline_opts.do_table_structure = is_table_extraction_enabled()  # table detection

            # Instantiate the converter — this loads ONNX models on first call
            self._converter = DocumentConverter()
            logger.info(f"DocumentConverter loaded (OCR={pipeline_opts.do_ocr}, "
                        f"tables={pipeline_opts.do_table_structure})")
        except ImportError as exc:
            raise RuntimeError(
                "docling is not installed. Run: pip install docling"
            ) from exc
        return self._converter

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def convert(self, source: Union[str, Path]) -> DoclingProcessingResult:
        """
        Convert a document from a local path or URL.

        Args:
            source: File path (str/Path) or URL string

        Returns:
            DoclingProcessingResult with all extracted artefacts
        """
        source_str = str(source)
        result = DoclingProcessingResult(source=source_str)

        try:
            converter = self._get_converter()
            logger.info(f"Converting document: {source_str}")

            # --- Core Docling call: convert document ---
            conv_result = converter.convert(source_str)
            doc = conv_result.document  # DoclingDocument object

            # --- Export to Markdown ---
            # Docling's markdown export preserves headings, tables, lists
            result.markdown = doc.export_to_markdown()
            logger.debug("Markdown export complete")

            # --- Export to plain text ---
            result.plain_text = self._extract_plain_text(doc)

            # --- Export to JSON (lossless representation) ---
            # DoclingDocument is a Pydantic v2 model — model_dump(mode="json")
            # produces a JSON-safe dict (string keys, no Python-repr artefacts).
            # NOTE: doc.export_to_dict().__str__() was previously used here but
            # produces Python repr (single-quoted keys) which is NOT valid JSON
            # and causes json.JSONDecodeError → aborting the entire conversion.
            try:
                result.doc_json = doc.model_dump(mode="json")
            except Exception:
                result.doc_json = {"markdown": result.markdown}

            # --- Extract tables as pandas DataFrames ---
            result.tables = self._extract_tables(doc)
            logger.info(f"Extracted {len(result.tables)} table(s)")

            # --- Build metadata ---
            result.metadata = self._build_metadata(doc, source_str)

            # --- Build text chunks for NLP processing ---
            # Split by paragraph — suitable for docling-nlp entity extraction
            result.chunks = self._build_chunks(result.plain_text)
            logger.info(f"Built {len(result.chunks)} text chunk(s)")

        except Exception as exc:
            error_msg = f"Conversion failed for '{source_str}': {exc}"
            logger.error(error_msg)
            result.error = error_msg

        return result

    def convert_text(self, text: str) -> DoclingProcessingResult:
        """
        Wrap raw text in a minimal result object (no Docling conversion needed).
        This allows the NLP layer to operate on arbitrary text input.

        FIX: For markdown input, plain_text stores the markdown-cleaned version
        so that character offsets from NLP (which operates on cleaned text) align
        with what the GUI displays in the highlighted entity view. The original
        raw text is retained in result.markdown for the Markdown tab.
        """
        from src.utils import clean_markdown_for_nlp, is_markdown_text

        result = DoclingProcessingResult(source="<raw_text>")
        result.markdown = text  # preserve original markdown for the Markdown tab

        # For NLP offset alignment: plain_text = cleaned text (what NLP actually sees)
        if is_markdown_text(text):
            result.plain_text = clean_markdown_for_nlp(text)
        else:
            result.plain_text = text

        # Chunk the clean text (NLP chunks, not the raw markdown)
        result.chunks = self._build_chunks(result.plain_text)
        result.metadata = {
            "source": "raw_text",
            "char_count": len(text),
            "char_count_cleaned": len(result.plain_text),
        }
        return result

    def save_result(self, result: DoclingProcessingResult, prefix: str = "docling") -> Path:
        """
        Persist all result artefacts to a timestamped output sub-directory.
        Follows AGENTS.MD: 'Output documents should be written in timestamped format.'
        """
        out_dir = make_timestamped_dir(prefix=prefix)

        if result.markdown:
            save_text(result.markdown, out_dir / "output.md")
        if result.plain_text:
            save_text(result.plain_text, out_dir / "output.txt")
        if result.doc_json:
            save_json(result.doc_json, out_dir / "output.json")
        if result.metadata:
            save_json(result.metadata, out_dir / "metadata.json")

        # Save each table as CSV
        for idx, df in enumerate(result.tables):
            df.to_csv(out_dir / f"table_{idx+1:02d}.csv", index=False)

        logger.info(f"Results saved to: {out_dir}")
        return out_dir

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _extract_plain_text(self, doc) -> str:
        """Extract all text from a DoclingDocument in reading order."""
        try:
            # export_to_text() produces clean, reading-order text
            return doc.export_to_text()
        except AttributeError:
            # Fallback: join all text cells from the markdown
            return "\n".join(
                line for line in doc.export_to_markdown().splitlines()
                if not line.startswith("#") and line.strip()
            )

    def _extract_tables(self, doc) -> list:
        """
        Extract tables from a DoclingDocument as pandas DataFrames.
        Each table element in Docling has an export_to_dataframe() method.
        The `doc` argument is required since docling 2.x to avoid a
        deprecation warning on TableItem.export_to_dataframe().
        """
        tables = []
        try:
            for tbl in doc.tables:
                # Pass doc so Docling can resolve cross-references (required in 2.x)
                try:
                    df = tbl.export_to_dataframe(doc=doc)
                except TypeError:
                    # Older docling version that doesn't accept the doc kwarg
                    df = tbl.export_to_dataframe()
                if df is not None and not df.empty:
                    tables.append(df)
        except AttributeError:
            pass  # No tables attribute — document type doesn't support tables
        return tables

    def _build_metadata(self, doc, source: str) -> dict:
        """Collect document metadata: page count, title, number of tables, etc."""
        meta = {"source": source}
        try:
            meta["page_count"] = len(doc.pages) if hasattr(doc, "pages") else 0
        except Exception:
            meta["page_count"] = 0
        try:
            # Attempt to extract title from first heading
            for item in doc.iterate_items():
                if hasattr(item, "label") and str(item.label).lower() in ("title", "section-header"):
                    meta["title"] = item.text if hasattr(item, "text") else ""
                    break
        except Exception:
            pass
        return meta

    def _build_chunks(self, text: str, max_chunk_size: int = 2000) -> list[str]:
        """
        Split text into chunks suitable for docling-nlp entity extraction.
        Uses paragraph-based splitting with a maximum size fallback.
        """
        if not text or not text.strip():
            return []

        # Split on double newline (paragraph boundaries)
        raw_chunks = [p.strip() for p in text.split("\n\n") if p.strip()]

        chunks = []
        current = ""
        for chunk in raw_chunks:
            if len(current) + len(chunk) < max_chunk_size:
                current = (current + "\n\n" + chunk).strip()
            else:
                if current:
                    chunks.append(current)
                current = chunk
        if current:
            chunks.append(current)
        return chunks
