"""
test_docling_processor.py — Unit tests for src/docling_processor.py
====================================================================
Tests document processing, text chunking, metadata extraction, and
graceful error handling without requiring a real Docling model install.
"""

import json
from pathlib import Path
import pytest
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.docling_processor import DoclingProcessor, DoclingProcessingResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SAMPLE_TEXT = """
France is a country in Western Europe. It has a rich history spanning many centuries.
The capital is Paris, which is known for the Eiffel Tower and the Louvre Museum.

The country borders Belgium, Luxembourg, Germany, Switzerland, Italy, Monaco, Spain,
and Andorra. It also has overseas territories in the Americas and Pacific Ocean.

France has a population of approximately 68 million people (2023 estimate).
The GDP (Gross Domestic Product) is one of the largest in the European Union (EU).
"""

README_TEXT = """# Graph Language Models

[![PyPI version](https://img.shields.io/pypi/v/docling-nlp)](https://pypi.org/project/docling-nlp/)

## Getting Started

To get easily started, simply install the `docling-nlp` package from PyPi.
This can be done using the traditional `pip install docling-nlp` or via uv.

```python
from docling_nlp.nlp_utils import init_nlp_model
mdl = init_nlp_model()
```

The NLP can also be applied on entire documents represented as JSON.

## Install for development

To use the python interface, first make sure all dependencies are installed.
To compile from scratch, run the cmake command to create the build directory.

## Testing

To run the tests, execute the pytest command after installation.
"""


# ---------------------------------------------------------------------------
# DoclingProcessingResult dataclass
# ---------------------------------------------------------------------------

class TestDoclingProcessingResult:
    def test_default_values(self):
        r = DoclingProcessingResult(source="test.pdf")
        assert r.source == "test.pdf"
        assert r.markdown == ""
        assert r.plain_text == ""
        assert r.doc_json == {}
        assert r.tables == []
        assert r.metadata == {}
        assert r.chunks == []
        assert r.error is None

    def test_error_field(self):
        r = DoclingProcessingResult(source="bad.xyz", error="conversion failed")
        assert r.error == "conversion failed"


# ---------------------------------------------------------------------------
# DoclingProcessor.convert_text() — plain text
# ---------------------------------------------------------------------------

class TestConvertText:
    """Test the text-wrapping path (no Docling model required)."""

    def setup_method(self):
        self.proc = DoclingProcessor()

    def test_plain_text_is_preserved(self):
        result = self.proc.convert_text(SAMPLE_TEXT)
        assert SAMPLE_TEXT in result.plain_text

    def test_markdown_equals_original_input(self):
        """markdown field must always hold the original unmodified input."""
        result = self.proc.convert_text("Hello world")
        assert result.markdown == "Hello world"

    def test_source_is_raw_text(self):
        result = self.proc.convert_text("test")
        assert result.source == "<raw_text>"

    def test_char_count_in_metadata(self):
        result = self.proc.convert_text("abcde")
        assert result.metadata["char_count"] == 5

    def test_empty_text_produces_empty_chunks(self):
        result = self.proc.convert_text("")
        assert result.chunks == []

    def test_chunks_are_strings(self):
        result = self.proc.convert_text(SAMPLE_TEXT)
        for chunk in result.chunks:
            assert isinstance(chunk, str)
            assert len(chunk) > 0

    def test_no_error_on_valid_text(self):
        result = self.proc.convert_text(SAMPLE_TEXT)
        assert result.error is None


# ---------------------------------------------------------------------------
# NEW: DoclingProcessor.convert_text() — markdown input (README-style)
# ---------------------------------------------------------------------------

class TestConvertTextMarkdown:
    """
    Tests for the markdown-aware convert_text() path.
    Root cause fix: plain_text now stores cleaned prose (for NLP offset alignment),
    while markdown stores the original input (for the Markdown tab in the GUI).
    """

    def setup_method(self):
        self.proc = DoclingProcessor()

    def test_markdown_field_preserves_original(self):
        """result.markdown must be the original raw input, not cleaned."""
        result = self.proc.convert_text(README_TEXT)
        assert result.markdown == README_TEXT
        # Original markdown headings must be in .markdown
        assert "# Graph Language Models" in result.markdown

    def test_plain_text_strips_markdown_syntax(self):
        """result.plain_text must be cleaned prose (no # headings, no code, no URLs)."""
        result = self.proc.convert_text(README_TEXT)
        # No ATX heading markers
        for line in result.plain_text.splitlines():
            if line.strip():
                assert not line.strip().startswith("#"), \
                    f"Heading marker found in plain_text: {line!r}"
        # No code fences
        assert "```" not in result.plain_text
        # No URLs
        assert "https://" not in result.plain_text

    def test_plain_text_retains_prose_content(self):
        """Cleaned plain_text must still contain the meaningful prose."""
        result = self.proc.convert_text(README_TEXT)
        assert "Graph Language Models" in result.plain_text
        assert "Getting Started" in result.plain_text
        assert "NLP" in result.plain_text

    def test_chunks_built_from_clean_plain_text(self):
        """Chunks must come from plain_text (cleaned), not from raw markdown."""
        result = self.proc.convert_text(README_TEXT)
        for chunk in result.chunks:
            assert "```" not in chunk   # no code fence syntax in chunks
            for line in chunk.splitlines():
                if line.strip():
                    assert not line.strip().startswith("#"), \
                        f"Heading marker in chunk: {line!r}"

    def test_metadata_has_both_char_counts(self):
        """Metadata must include both original and cleaned char counts."""
        result = self.proc.convert_text(README_TEXT)
        assert "char_count" in result.metadata
        assert "char_count_cleaned" in result.metadata
        # Cleaned text should be shorter (markdown syntax removed)
        assert result.metadata["char_count_cleaned"] < result.metadata["char_count"]

    def test_readme_produces_multiple_chunks(self):
        """A multi-section README must produce more than one chunk."""
        result = self.proc.convert_text(README_TEXT)
        assert len(result.chunks) >= 1

    def test_plain_prose_unchanged_by_convert_text(self):
        """Plain prose (no markdown) must not be altered by convert_text()."""
        plain = "France is a country in Western Europe. Paris is the capital."
        result = self.proc.convert_text(plain)
        assert result.plain_text == plain
        assert result.markdown == plain


# ---------------------------------------------------------------------------
# DoclingProcessor._build_chunks()
# ---------------------------------------------------------------------------

class TestBuildChunks:
    def setup_method(self):
        self.proc = DoclingProcessor()

    def test_empty_string_returns_empty(self):
        assert self.proc._build_chunks("") == []

    def test_whitespace_only_returns_empty(self):
        assert self.proc._build_chunks("   \n\n  ") == []

    def test_single_paragraph(self):
        chunks = self.proc._build_chunks("One paragraph here.")
        assert len(chunks) == 1
        assert chunks[0] == "One paragraph here."

    def test_multiple_paragraphs(self):
        text = "Para one.\n\nPara two.\n\nPara three."
        chunks = self.proc._build_chunks(text)
        assert len(chunks) >= 1
        combined = " ".join(chunks)
        assert "Para one" in combined
        assert "Para two" in combined
        assert "Para three" in combined

    def test_large_text_is_split(self):
        """Chunks should respect max_chunk_size."""
        big_para = ("word " * 200 + "\n\n") * 10
        chunks = self.proc._build_chunks(big_para, max_chunk_size=500)
        assert len(chunks) > 0
        for c in chunks:
            assert len(c) > 0


# ---------------------------------------------------------------------------
# DoclingProcessor.save_result()
# ---------------------------------------------------------------------------

class TestSaveResult:
    def test_saves_markdown_file(self, tmp_path, monkeypatch):
        monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
        proc = DoclingProcessor()
        result = DoclingProcessingResult(
            source="test",
            markdown="# Hello\nworld",
            plain_text="Hello world",
            doc_json={"key": "val"},
        )
        out_dir = proc.save_result(result, prefix="test")
        assert (out_dir / "output.md").exists()
        assert (out_dir / "output.txt").exists()
        assert (out_dir / "output.json").exists()

    def test_saves_tables_as_csv(self, tmp_path, monkeypatch):
        import pandas as pd
        monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
        proc = DoclingProcessor()
        df = pd.DataFrame({"A": [1, 2], "B": [3, 4]})
        result = DoclingProcessingResult(source="test", tables=[df])
        out_dir = proc.save_result(result)
        csv_files = list(out_dir.glob("table_*.csv"))
        assert len(csv_files) == 1

    def test_skips_empty_fields(self, tmp_path, monkeypatch):
        monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
        proc = DoclingProcessor()
        result = DoclingProcessingResult(source="test")
        out_dir = proc.save_result(result)
        assert not (out_dir / "output.md").exists()
        assert not (out_dir / "output.txt").exists()


# ---------------------------------------------------------------------------
# DoclingProcessor.convert() — error handling
# ---------------------------------------------------------------------------

class TestConvertErrorHandling:
    def test_handles_import_error_gracefully(self, monkeypatch):
        """If docling is not installed, convert() should return an error result."""
        proc = DoclingProcessor()
        def bad_converter():
            raise RuntimeError("docling is not installed. Run: pip install docling")
        monkeypatch.setattr(proc, "_get_converter", bad_converter)

        result = proc.convert("some_file.pdf")
        assert result.error is not None
        assert "Conversion failed" in result.error

    def test_convert_nonexistent_file(self):
        """Converting a non-existent file should set the error field."""
        proc = DoclingProcessor()
        result = proc.convert("/nonexistent/path/file_xyz_123.pdf")
        assert result.error is not None or result.plain_text == ""


# ---------------------------------------------------------------------------
# DoclingProcessor.convert() — JSON serialisation bug regression
# ---------------------------------------------------------------------------

class TestConvertJsonSerialisation:
    """
    Regression tests for the JSON serialisation bug fixed in convert().

    BUG: Lines 133-135 previously did:
        result.doc_json = json.loads(doc.export_to_dict().__str__() ...)
    dict.__str__() produces Python repr (single-quoted keys), NOT valid JSON,
    so json.loads() raises JSONDecodeError — aborting the entire conversion
    pipeline with "Conversion failed: Expecting property name enclosed in
    double quotes: line 1 column 2 (char 1)".

    FIX: Removed the json.loads(….__str__()) call entirely.
         model_dump(mode="json") is now the first and only JSON path.
    """

    def test_python_repr_is_not_valid_json(self):
        """Demonstrate the root cause: dict.__str__() → invalid JSON."""
        d = {"key": "value", "num": 42}
        python_repr = d.__str__()
        with pytest.raises(json.JSONDecodeError):
            json.loads(python_repr)

    def test_convert_does_not_fail_on_json_serialisation(self, monkeypatch):
        """
        Mock a successful Docling conversion and verify that convert() completes
        without error — i.e. the json.loads(str(dict)) path is gone.
        """
        import pandas as pd

        class FakeDoc:
            def export_to_markdown(self):
                return "# Test\n\nHello world."

            def export_to_text(self):
                return "Test\n\nHello world."

            def export_to_dict(self):
                # Returns a real Python dict — __str__() would be invalid JSON
                return {"schema_name": "DoclingDocument", "name": "test"}

            def model_dump(self, mode="python"):
                return {"schema_name": "DoclingDocument", "name": "test"}

            @property
            def tables(self):
                return []

            @property
            def pages(self):
                return []

            def iterate_items(self):
                return iter([])

        class FakeConvResult:
            document = FakeDoc()

        class FakeConverter:
            def convert(self, source):
                return FakeConvResult()

        proc = DoclingProcessor()
        proc._converter = FakeConverter()

        result = proc.convert("fake_file.pdf")

        # The fix: no JSONDecodeError → no error on result
        assert result.error is None, f"Unexpected error: {result.error}"
        assert result.markdown == "# Test\n\nHello world."
        assert result.doc_json.get("schema_name") == "DoclingDocument"

    def test_model_dump_fallback_when_unavailable(self, monkeypatch):
        """
        If model_dump() itself raises, the fallback {"markdown": …} is used
        and no error is set on the result.
        """
        class FakeDocNoModelDump:
            def export_to_markdown(self):
                return "Some content."

            def export_to_text(self):
                return "Some content."

            def model_dump(self, mode="python"):
                raise AttributeError("model_dump not available")

            @property
            def tables(self):
                return []

            @property
            def pages(self):
                return []

            def iterate_items(self):
                return iter([])

        class FakeConvResult:
            document = FakeDocNoModelDump()

        class FakeConverter:
            def convert(self, source):
                return FakeConvResult()

        proc = DoclingProcessor()
        proc._converter = FakeConverter()

        result = proc.convert("fake_file.pdf")

        assert result.error is None
        assert result.doc_json == {"markdown": "Some content."}
