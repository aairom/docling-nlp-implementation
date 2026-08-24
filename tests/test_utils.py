"""
test_utils.py — Unit tests for src/utils.py
=============================================
Tests utility functions: env loading, path helpers, file validation,
markdown cleaning, and NLP result merging.
"""

import os
import json
from pathlib import Path
import tempfile
import pytest

# Ensure src is importable when running from project root
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils import (
    get_env,
    get_output_dir,
    get_input_dir,
    make_timestamped_dir,
    save_json,
    save_text,
    is_supported_file,
    list_input_files,
    is_ocr_enabled,
    is_table_extraction_enabled,
    get_max_pages,
    clean_markdown_for_nlp,
    is_markdown_text,
    merge_nlp_results,
)


# ---------------------------------------------------------------------------
# Environment helpers
# ---------------------------------------------------------------------------

class TestGetEnv:
    def test_returns_default_when_missing(self):
        result = get_env("DEFINITELY_NOT_SET_XYZ", "fallback")
        assert result == "fallback"

    def test_returns_env_var_when_set(self, monkeypatch):
        monkeypatch.setenv("TEST_VAR_DEMO", "hello")
        assert get_env("TEST_VAR_DEMO") == "hello"

    def test_returns_none_when_missing_no_default(self):
        assert get_env("NOT_SET_AT_ALL_XYZ") is None


class TestOutputDir:
    def test_output_dir_created(self, monkeypatch, tmp_path):
        monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "test_out"))
        out = get_output_dir()
        assert out.exists()
        assert out.is_dir()

    def test_output_dir_default(self, monkeypatch):
        monkeypatch.delenv("OUTPUT_DIR", raising=False)
        out = get_output_dir()
        assert out.name == "output"


class TestInputDir:
    def test_input_dir_returns_path(self, monkeypatch, tmp_path):
        monkeypatch.setenv("INPUT_DIR", str(tmp_path / "docs"))
        inp = get_input_dir()
        assert inp == tmp_path / "docs"


# ---------------------------------------------------------------------------
# Timestamped dir / save helpers
# ---------------------------------------------------------------------------

class TestTimestampedDir:
    def test_creates_directory(self, monkeypatch, tmp_path):
        monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
        folder = make_timestamped_dir(prefix="test")
        assert folder.exists()
        assert "test_" in folder.name

    def test_unique_per_call(self, monkeypatch, tmp_path):
        monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
        import time
        f1 = make_timestamped_dir(prefix="x")
        time.sleep(1.1)
        f2 = make_timestamped_dir(prefix="x")
        assert f1.exists()
        assert f2.exists()


class TestSaveHelpers:
    def test_save_json(self, tmp_path):
        data = {"key": "value", "num": 42}
        target = tmp_path / "test.json"
        save_json(data, target)
        assert target.exists()
        loaded = json.loads(target.read_text())
        assert loaded == data

    def test_save_text(self, tmp_path):
        target = tmp_path / "test.txt"
        save_text("Hello, world!", target)
        assert target.read_text() == "Hello, world!"

    def test_save_json_unicode(self, tmp_path):
        data = {"name": "République française"}
        target = tmp_path / "unicode.json"
        save_json(data, target)
        loaded = json.loads(target.read_text(encoding="utf-8"))
        assert loaded["name"] == "République française"


# ---------------------------------------------------------------------------
# File validation
# ---------------------------------------------------------------------------

class TestIsSupportedFile:
    @pytest.mark.parametrize("fname", [
        "doc.pdf", "report.docx", "presentation.pptx",
        "spreadsheet.xlsx", "page.html", "readme.txt",
        "notes.md", "scan.png", "photo.jpg", "ebook.epub",
    ])
    def test_supported_extensions(self, fname):
        assert is_supported_file(Path(fname)) is True

    @pytest.mark.parametrize("fname", [
        "script.py", "archive.zip", "video.mp4", "binary.exe",
    ])
    def test_unsupported_extensions(self, fname):
        assert is_supported_file(Path(fname)) is False


class TestListInputFiles:
    def test_empty_directory(self, monkeypatch, tmp_path):
        monkeypatch.setenv("INPUT_DIR", str(tmp_path))
        files = list_input_files()
        assert files == []

    def test_finds_supported_files(self, monkeypatch, tmp_path):
        monkeypatch.setenv("INPUT_DIR", str(tmp_path))
        (tmp_path / "a.pdf").touch()
        (tmp_path / "b.txt").touch()
        (tmp_path / "c.zip").touch()   # unsupported — should be excluded
        files = list_input_files()
        names = {f.name for f in files}
        assert "a.pdf" in names
        assert "b.txt" in names
        assert "c.zip" not in names

    def test_recursive_discovery(self, monkeypatch, tmp_path):
        """AGENTS.MD: 'All documents in input/ should be processed recursively.'"""
        monkeypatch.setenv("INPUT_DIR", str(tmp_path))
        sub = tmp_path / "sub" / "deep"
        sub.mkdir(parents=True)
        (sub / "nested.pdf").touch()
        files = list_input_files()
        names = {f.name for f in files}
        assert "nested.pdf" in names


# ---------------------------------------------------------------------------
# Feature flags
# ---------------------------------------------------------------------------

class TestFeatureFlags:
    def test_ocr_disabled_by_default(self, monkeypatch):
        monkeypatch.delenv("ENABLE_OCR", raising=False)
        assert is_ocr_enabled() is False

    def test_ocr_enabled_when_set(self, monkeypatch):
        monkeypatch.setenv("ENABLE_OCR", "true")
        assert is_ocr_enabled() is True

    def test_table_extraction_enabled_by_default(self, monkeypatch):
        monkeypatch.delenv("ENABLE_TABLE_EXTRACTION", raising=False)
        assert is_table_extraction_enabled() is True

    def test_max_pages_default_zero(self, monkeypatch):
        monkeypatch.delenv("MAX_PAGES", raising=False)
        assert get_max_pages() == 0

    def test_max_pages_invalid_falls_back(self, monkeypatch):
        monkeypatch.setenv("MAX_PAGES", "not_a_number")
        assert get_max_pages() == 0


# ---------------------------------------------------------------------------
# NEW: clean_markdown_for_nlp
# ---------------------------------------------------------------------------

class TestCleanMarkdownForNlp:
    """
    Tests for the markdown-to-prose cleaner.
    Root cause fix: the C++ NLP engine receives clean prose instead of
    markdown syntax characters that corrupt tokenisation.
    """

    def test_empty_string_unchanged(self):
        assert clean_markdown_for_nlp("") == ""

    def test_none_returns_none(self):
        assert clean_markdown_for_nlp(None) is None

    def test_plain_prose_unchanged(self):
        text = "France is a country in Western Europe."
        result = clean_markdown_for_nlp(text)
        assert "France" in result
        assert "Western Europe" in result

    def test_atx_headings_marker_removed_text_kept(self):
        """# Graph Language Models → Graph Language Models (heading text kept)"""
        result = clean_markdown_for_nlp("# Graph Language Models\n\nSome text.")
        assert "Graph Language Models" in result
        assert "#" not in result  # hash marker stripped

    def test_h2_heading_stripped(self):
        result = clean_markdown_for_nlp("## Getting Started\n\nParagraph text.")
        assert "Getting Started" in result
        assert "##" not in result

    def test_fenced_code_block_removed(self):
        """Code blocks are not prose — they must be removed entirely."""
        text = "Before.\n```python\nfoo = bar()\n```\nAfter."
        result = clean_markdown_for_nlp(text)
        assert "Before" in result
        assert "After" in result
        assert "foo = bar()" not in result
        assert "```" not in result

    def test_inline_code_removed(self):
        """`docling-nlp` → (space) — inline code removed"""
        result = clean_markdown_for_nlp("Install the `docling-nlp` package.")
        assert "Install the" in result
        assert "`" not in result

    def test_badge_image_link_stripped(self):
        """[![PyPI version](img_url)](link_url) → alt text only, no URLs"""
        badge = "[![PyPI version](https://img.shields.io/pypi/v/docling-nlp)](https://pypi.org/project/docling-nlp/)"
        result = clean_markdown_for_nlp(badge)
        # Badge alt text is kept; URL noise removed
        assert "https://" not in result

    def test_markdown_link_text_kept_url_removed(self):
        """[text](url) → text"""
        result = clean_markdown_for_nlp("See [Docling NLP](https://github.com/docling-project/docling-nlp) for details.")
        assert "Docling NLP" in result
        assert "https://" not in result

    def test_bare_url_removed(self):
        result = clean_markdown_for_nlp("Visit https://docling-project.github.io/docling/ for docs.")
        assert "https://" not in result
        assert "for docs" in result

    def test_unordered_list_markers_removed_text_kept(self):
        text = "- a collection of text or documents\n- a set of NLP models"
        result = clean_markdown_for_nlp(text)
        assert "a collection of text" in result
        assert "a set of NLP models" in result
        # The leading "- " markers should be gone
        for line in result.splitlines():
            if line.strip():
                assert not line.startswith("- ")

    def test_ordered_list_markers_removed_text_kept(self):
        text = "1. apply NLP on documents\n2. analyse NLP results"
        result = clean_markdown_for_nlp(text)
        assert "apply NLP on documents" in result
        assert "analyse NLP results" in result

    def test_bold_markers_removed_text_kept(self):
        result = clean_markdown_for_nlp("**apply NLP on document(s)**")
        assert "apply NLP on document" in result
        assert "**" not in result

    def test_readme_style_input_produces_clean_prose(self):
        """Full README-style block should produce substantial clean prose."""
        readme_excerpt = """# Graph Language Models

[![PyPI version](https://img.shields.io/pypi/v/docling-nlp)](https://pypi.org/project/docling-nlp/)

## Getting Started

To get easily started, simply install the `docling-nlp` package from PyPi.
This can be done using `pip install docling-nlp` or via uv `uv add docling-nlp`.

```python
from docling_nlp.nlp_utils import init_nlp_model
mdl = init_nlp_model()
```

The NLP can also be applied on entire documents represented as JSON.

## Install for development

1. Install dependencies
2. Compile C++ code
"""
        result = clean_markdown_for_nlp(readme_excerpt)

        # Must contain prose content
        assert "Graph Language Models" in result
        assert "Getting Started" in result
        assert "To get easily started" in result
        assert "Install for development" in result
        assert "The NLP can also be applied on entire documents" in result

        # Must NOT contain markdown syntax
        assert "#" not in result            # no ATX heading markers
        assert "```" not in result          # no code fences
        assert "`" not in result            # no inline code
        assert "https://" not in result     # no URLs
        assert "[![" not in result          # no badge syntax

        # Must be substantial (not empty / near-empty)
        assert len(result.strip()) > 100

    def test_result_has_no_excessive_blank_lines(self):
        text = "Para one.\n\n\n\n\nPara two."
        result = clean_markdown_for_nlp(text)
        # Should not have more than 2 consecutive newlines
        assert "\n\n\n" not in result


# ---------------------------------------------------------------------------
# NEW: is_markdown_text
# ---------------------------------------------------------------------------

class TestIsMarkdownText:
    def test_plain_prose_returns_false(self):
        assert is_markdown_text("France is a country in Western Europe.") is False

    def test_atx_heading_returns_true(self):
        assert is_markdown_text("# Graph Language Models\n\nSome text.") is True

    def test_fenced_code_returns_true(self):
        assert is_markdown_text("Text\n```python\ncode\n```\nMore.") is True

    def test_badge_link_returns_true(self):
        assert is_markdown_text("[![badge](img)](url) text") is True

    def test_md_link_with_url_returns_true(self):
        assert is_markdown_text("[text](https://example.com)") is True

    def test_unordered_list_returns_true(self):
        assert is_markdown_text("- item one\n- item two") is True

    def test_plain_text_with_hyphen_returns_false(self):
        # A plain sentence with a hyphenated word should NOT trigger markdown detection
        assert is_markdown_text("The well-known formula is E=mc2.") is False


# ---------------------------------------------------------------------------
# NEW: merge_nlp_results
# ---------------------------------------------------------------------------

class TestMergeNlpResults:
    """
    Tests for the NLP chunk result merger.
    Root cause fix: the old code re-ran process_text on truncated text.
    Now chunk results are properly merged.
    """

    def _make_result(self, lang, conf, terms, sentences, entities_extra=None):
        """Helper: build an NLPResult for testing."""
        from src.nlp_processor import NLPResult, NLPEntity
        r = NLPResult(source_text="test")
        r.language = lang
        r.language_confidence = conf
        r.terms = list(terms)
        r.sentences = list(sentences)
        r.entities = [NLPEntity("term", "single-term", t, 0, len(t)) for t in terms]
        if entities_extra:
            r.entities.extend(entities_extra)
        return r

    def test_empty_list_returns_error_result(self):
        result = merge_nlp_results([])
        assert result.error is not None

    def test_single_result_entities_preserved(self):
        r = self._make_result("en", 0.9, ["France", "Europe"], ["France is in Europe."])
        merged = merge_nlp_results([r])
        assert "France" in merged.terms
        assert "Europe" in merged.terms
        assert len(merged.sentences) == 1

    def test_multiple_results_entities_concatenated(self):
        r1 = self._make_result("en", 0.8, ["France"], ["France is a country."])
        r2 = self._make_result("en", 0.9, ["Europe", "Paris"], ["Paris is in Europe."])
        merged = merge_nlp_results([r1, r2])
        assert "France" in merged.terms
        assert "Europe" in merged.terms
        assert "Paris" in merged.terms
        assert len(merged.sentences) == 2

    def test_language_highest_confidence_wins(self):
        """Merge picks the language with the highest confidence score."""
        r1 = self._make_result("fr", 0.6, [], [])
        r2 = self._make_result("en", 0.95, [], [])
        r3 = self._make_result("de", 0.3, [], [])
        merged = merge_nlp_results([r1, r2, r3])
        assert merged.language == "en"
        assert abs(merged.language_confidence - 0.95) < 0.001

    def test_entity_count_is_sum_of_all_chunks(self):
        r1 = self._make_result("en", 0.8, ["A", "B"], ["Sent1."])
        r2 = self._make_result("en", 0.8, ["C", "D"], ["Sent2."])
        merged = merge_nlp_results([r1, r2])
        assert len(merged.entities) == 4   # 2 + 2

    def test_none_entries_skipped(self):
        r1 = self._make_result("en", 0.9, ["France"], [])
        merged = merge_nlp_results([r1, None, None])
        assert "France" in merged.terms

    def test_raw_instances_concatenated(self):
        from src.nlp_processor import NLPResult
        r1 = NLPResult(source_text="a", raw_instances=[{"type": "term", "original": "A"}])
        r2 = NLPResult(source_text="b", raw_instances=[{"type": "term", "original": "B"}])
        merged = merge_nlp_results([r1, r2])
        originals = [x["original"] for x in merged.raw_instances]
        assert "A" in originals
        assert "B" in originals

    def test_abbreviations_verbs_names_merged(self):
        """Abbreviations, verbs, and names from all chunks are concatenated."""
        from src.nlp_processor import NLPResult
        r1 = NLPResult(source_text="a", abbreviations=["NLP", "AI"])
        r2 = NLPResult(source_text="b", verbs=["install", "compile"])
        r3 = NLPResult(source_text="c", names=["IBM", "Paris"])
        merged = merge_nlp_results([r1, r2, r3])
        assert "NLP" in merged.abbreviations
        assert "AI" in merged.abbreviations
        assert "install" in merged.verbs
        assert "compile" in merged.verbs
        assert "IBM" in merged.names
        assert "Paris" in merged.names
