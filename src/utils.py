"""
utils.py — Shared utilities for the Docling NLP Demo
======================================================
Provides:
  - Environment variable loading
  - Timestamped output path generation
  - File validation helpers
  - Result serialization to disk
  - Markdown cleaning for NLP (strips syntax so C++ NLP gets clean prose)
  - NLP result merging (aggregate chunk-level results into one)
"""

import os
import re
import json
from pathlib import Path
from datetime import datetime
from typing import Any, Optional, TYPE_CHECKING

from dotenv import load_dotenv
from loguru import logger

# Load .env on import (silently pass if file does not exist)
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env", verbose=False)


# ---------------------------------------------------------------------------
# Environment helpers
# ---------------------------------------------------------------------------

def get_env(key: str, default: Optional[str] = None) -> Optional[str]:
    """Return an environment variable value, with an optional default."""
    return os.environ.get(key, default)


def get_output_dir() -> Path:
    """Return the output directory path, creating it if necessary."""
    out = Path(get_env("OUTPUT_DIR", "output"))
    out.mkdir(parents=True, exist_ok=True)
    return out


def get_input_dir() -> Path:
    """Return the configured input directory path."""
    return Path(get_env("INPUT_DIR", "input"))


# ---------------------------------------------------------------------------
# Timestamped output helpers
# ---------------------------------------------------------------------------

def make_timestamped_dir(prefix: str = "result") -> Path:
    """
    Create and return a timestamped sub-directory under the output folder.
    Example: output/result_20250101_120000/
    """
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    folder = get_output_dir() / f"{prefix}_{ts}"
    folder.mkdir(parents=True, exist_ok=True)
    logger.info(f"Output folder created: {folder}")
    return folder


def save_json(data: Any, path: Path) -> None:
    """Serialize data to a JSON file at the given path."""
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    logger.debug(f"JSON saved → {path}")


def save_text(text: str, path: Path) -> None:
    """Write a plain text string to a file."""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    logger.debug(f"Text saved → {path}")


# ---------------------------------------------------------------------------
# File validation helpers
# ---------------------------------------------------------------------------

SUPPORTED_DOCUMENT_EXTENSIONS = {
    ".pdf", ".docx", ".pptx", ".xlsx", ".html", ".htm",
    ".txt", ".md", ".png", ".jpg", ".jpeg", ".tiff", ".tif",
    ".epub", ".odt", ".ods", ".odp",
}


def is_supported_file(path: Path) -> bool:
    """Return True if the file extension is supported by Docling."""
    return path.suffix.lower() in SUPPORTED_DOCUMENT_EXTENSIONS


def list_input_files(directory: Optional[Path] = None) -> list[Path]:
    """
    Recursively list all supported files in the input directory.
    Follows AGENTS.MD: 'All documents in input/ should be processed recursively.'
    """
    base = directory or get_input_dir()
    if not base.exists():
        logger.warning(f"Input directory does not exist: {base}")
        return []
    files = [p for p in base.rglob("*") if p.is_file() and is_supported_file(p)]
    logger.info(f"Found {len(files)} supported file(s) in {base}")
    return sorted(files)


# ---------------------------------------------------------------------------
# Feature flags
# ---------------------------------------------------------------------------

def is_ocr_enabled() -> bool:
    return get_env("ENABLE_OCR", "false").lower() == "true"


def is_table_extraction_enabled() -> bool:
    return get_env("ENABLE_TABLE_EXTRACTION", "true").lower() == "true"


def get_max_pages() -> int:
    try:
        return int(get_env("MAX_PAGES", "0"))
    except ValueError:
        return 0


def is_verbose_model_loading() -> bool:
    return get_env("VERBOSE_MODEL_LOADING", "false").lower() == "true"


def force_model_download() -> bool:
    return get_env("FORCE_MODEL_DOWNLOAD", "false").lower() == "true"


# ---------------------------------------------------------------------------
# Markdown → plain prose cleaning (for NLP pre-processing)
# ---------------------------------------------------------------------------

# Regex patterns applied in order to strip markdown syntax.
# ORDER MATTERS — more specific patterns before general ones.
_MD_CLEAN_PATTERNS = [
    # 1. Remove fenced code blocks (``` ... ```) entirely — code is not prose
    (re.compile(r"```[\s\S]*?```", re.MULTILINE), "\n"),
    # 2. Remove inline code (`code`) — backtick spans break token boundaries
    (re.compile(r"`[^`\n]+`"), " "),
    # 3. Badge image-links [![alt](img_url)](link_url) → blank line
    #    (alt text is badge metadata, not prose; putting it on its own blank
    #     line prevents it merging with the following prose sentence)
    (re.compile(r"!\[[^\]]*\]\([^\)]*\)\]\([^\)]*\)"), "\n"),
    # 4. Standalone image refs ![alt](url) → blank line
    (re.compile(r"!\[[^\]]*\]\([^\)]*\)"), "\n"),
    # 5. Convert markdown links [text](url) → text only
    (re.compile(r"\[([^\]]+)\]\([^\)]*\)"), r"\1"),
    # 6. Remove bare URLs (http/https) — pure noise for NLP
    (re.compile(r"https?://\S+"), " "),
    # 7. Remove ATX heading markers (# ## ###) but keep the heading text
    #    Add a blank line after so the heading becomes its own paragraph
    (re.compile(r"^#{1,6}\s+(.+)$", re.MULTILINE), r"\1\n"),
    # 8. Remove horizontal rules (---, ***, ___)
    (re.compile(r"^[-*_]{3,}\s*$", re.MULTILINE), ""),
    # 9. Remove blockquotes (> text)
    (re.compile(r"^\s*>\s?", re.MULTILINE), ""),
    # 10. Remove unordered list markers (-, *, +) — keep the text
    (re.compile(r"^\s*[-*+]\s+", re.MULTILINE), ""),
    # 11. Remove ordered list markers (1. 2. etc.) — keep the text
    (re.compile(r"^\s*\d+\.\s+", re.MULTILINE), ""),
    # 12. Remove bold markers (**text**) — keep text
    (re.compile(r"\*\*([^\*\n]+)\*\*"), r"\1"),
    # 13. Remove __bold__ markers
    (re.compile(r"__([^_\n]+)__"), r"\1"),
    # 14. Remove *italic* markers
    (re.compile(r"\*([^\*\n]+)\*"), r"\1"),
    # 15. Remove _italic_ markers
    (re.compile(r"_([^_\n]+)_"), r"\1"),
    # 16. Remove HTML tags (e.g. <br>, <img ...>)
    (re.compile(r"<[^>]+>"), " "),
    # 17. Collapse 3+ consecutive blank lines to 2
    (re.compile(r"\n{3,}"), "\n\n"),
]


def clean_markdown_for_nlp(text: str) -> str:
    """
    Strip Markdown syntax from text so the docling-nlp C++ engine receives
    clean prose rather than raw markup.

    The C++ NLP model was trained on clean prose (e.g. Wikipedia text) and
    performs poorly when given:
      - ATX headings with leading '#' characters (docling-nlp uses '#' as a
        special path-anchor prefix in its subject_path notation)
      - Badge image links [![badge](url)](url) — long URL noise strings
      - Fenced code blocks — code is not natural-language prose
      - Inline backtick spans — break token boundaries
      - Markdown link syntax [text](url) — parenthetical URL noise

    This function applies a sequence of regex substitutions to reduce the text
    to clean sentences and paragraphs suitable for NLP processing while
    preserving meaningful prose content and numeric values.

    Args:
        text: Raw text (may contain markdown formatting)

    Returns:
        Cleaned plain-prose text ready for apply_on_text()
    """
    if not text:
        return text

    cleaned = text
    for pattern, replacement in _MD_CLEAN_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)

    # Normalise whitespace within lines (collapse multiple spaces/tabs)
    lines = []
    for line in cleaned.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        lines.append(line)
    cleaned = "\n".join(lines)

    # Final collapse of excessive blank lines
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def is_markdown_text(text: str) -> bool:
    """
    Heuristic: return True if the text appears to contain markdown formatting.
    Used to decide whether to apply clean_markdown_for_nlp() before NLP.
    """
    md_indicators = [
        re.compile(r"^#{1,6}\s", re.MULTILINE),          # ATX headings
        re.compile(r"```"),                                # fenced code
        re.compile(r"!\[.*?\]\(.*?\)"),                   # images/badges
        re.compile(r"\[.*?\]\(https?://"),                # links with URLs
        re.compile(r"^\s*[-*+]\s", re.MULTILINE),         # unordered lists
    ]
    return any(p.search(text) for p in md_indicators)


# ---------------------------------------------------------------------------
# NLP result merging
# ---------------------------------------------------------------------------

def merge_nlp_results(chunk_results: list) -> "Any":
    """
    Merge a list of per-chunk NLPResult objects into one aggregated NLPResult.

    When processing long documents or README-style text in chunks, each chunk
    produces its own NLPResult. This function aggregates them into a single
    result so the GUI can display a unified entity table, summary metrics, and
    highlight view.

    Language and confidence are taken from the highest-confidence chunk.
    Entities, sentences, terms, expressions, numeric_values are concatenated.
    raw_properties and raw_instances are concatenated (for JSON tab).

    Args:
        chunk_results: list of NLPResult objects from process_chunks()

    Returns:
        A new merged NLPResult (same type — imported lazily to avoid circular).
    """
    # Lazy import to avoid circular dependency (utils ← nlp_processor ← utils)
    from src.nlp_processor import NLPResult  # noqa: PLC0415

    if not chunk_results:
        return NLPResult(source_text="<empty>", error="No chunks to merge")

    merged = NLPResult(source_text="<merged>")
    best_conf = 0.0

    for cr in chunk_results:
        if cr is None:
            continue
        # Language: keep the detection with highest confidence
        if cr.language_confidence > best_conf:
            best_conf = cr.language_confidence
            merged.language = cr.language
            merged.language_confidence = cr.language_confidence

        merged.entities.extend(cr.entities)
        merged.sentences.extend(cr.sentences)
        merged.terms.extend(cr.terms)
        merged.expressions.extend(cr.expressions)
        merged.numeric_values.extend(cr.numeric_values)
        # Merge the additional annotation layers added in the fix
        merged.abbreviations.extend(cr.abbreviations)
        merged.verbs.extend(cr.verbs)
        merged.names.extend(cr.names)
        merged.raw_properties.extend(cr.raw_properties)
        merged.raw_instances.extend(cr.raw_instances)

    logger.debug(
        f"Merged {len(chunk_results)} NLP chunks → "
        f"{len(merged.entities)} entities, lang={merged.language}"
    )
    return merged
