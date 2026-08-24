"""
test_nlp_processor.py — Unit tests for src/nlp_processor.py
=============================================================
Tests NLP result dataclasses, entity parsing, highlighted text
rendering, graceful error handling, and README-style markdown input.
"""

from pathlib import Path
import pytest
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.nlp_processor import NLPProcessor, NLPResult, NLPEntity


# ---------------------------------------------------------------------------
# README-style input fixture
# ---------------------------------------------------------------------------

README_EXCERPT = """# Graph Language Models

[![PyPI version](https://img.shields.io/pypi/v/docling-nlp)](https://pypi.org/project/docling-nlp/)

## Getting Started

To get easily started, simply install the docling-nlp package from PyPi.
This can be done using pip install docling-nlp or via uv add docling-nlp.

The NLP can also be applied on entire documents represented as JSON.

## Creating Graphs from NLP entities and relations in document collections

To create graphs, you need two ingredients, namely,

1. a collection of text or documents
2. a set of NLP models that provide entities and relations

## Install for development

To use the python interface, first make sure all dependencies are installed.
To compile from scratch, simply run the cmake command to create the build directory.

## Testing

To run the tests, simply execute the pytest command after installation.
"""


# ---------------------------------------------------------------------------
# NLPEntity dataclass
# ---------------------------------------------------------------------------

class TestNLPEntity:
    def test_defaults(self):
        e = NLPEntity(entity_type="term", subtype="single-term", text="France")
        assert e.char_start == 0
        assert e.char_end == 0

    def test_custom_offsets(self):
        e = NLPEntity("term", "single-term", "Paris", 10, 15)
        assert e.char_start == 10
        assert e.char_end == 15


# ---------------------------------------------------------------------------
# NLPResult dataclass
# ---------------------------------------------------------------------------

class TestNLPResult:
    def setup_method(self):
        self.result = NLPResult(
            source_text="France is a country.",
            language="en",
            language_confidence=0.95,
            entities=[
                NLPEntity("term", "single-term", "France", 0, 6),
                NLPEntity("term", "single-term", "country", 12, 19),
                NLPEntity("sentence", "", "France is a country.", 0, 20),
                NLPEntity("numval", "ival", "42", 100, 102),
                NLPEntity("abbreviation", "", "NLP", 200, 203),
                NLPEntity("verb", "", "install", 300, 307),
                NLPEntity("name", "", "Paris", 400, 405),
            ],
            sentences=["France is a country."],
            terms=["France", "country"],
            numeric_values=["42"],
            abbreviations=["NLP"],
            verbs=["install"],
            names=["Paris"],
        )

    def test_to_summary_counts(self):
        s = self.result.to_summary()
        assert s["language"] == "en"
        assert s["sentence_count"] == 1
        assert s["term_count"] == 2
        assert s["numeric_value_count"] == 1
        assert s["entity_count"] == 7

    def test_to_summary_has_abbreviation_count(self):
        """summary must include abbreviation_count."""
        s = self.result.to_summary()
        assert "abbreviation_count" in s
        assert s["abbreviation_count"] == 1

    def test_to_summary_has_verb_count(self):
        """summary must include verb_count."""
        s = self.result.to_summary()
        assert "verb_count" in s
        assert s["verb_count"] == 1

    def test_to_summary_has_name_count(self):
        """summary must include name_count."""
        s = self.result.to_summary()
        assert "name_count" in s
        assert s["name_count"] == 1

    def test_to_summary_confidence_rounded(self):
        s = self.result.to_summary()
        assert s["language_confidence"] == 0.95

    def test_empty_result(self):
        empty = NLPResult(source_text="")
        s = empty.to_summary()
        assert s["entity_count"] == 0
        assert s["language"] == "unknown"
        assert s["abbreviation_count"] == 0
        assert s["verb_count"] == 0
        assert s["name_count"] == 0

    def test_nlp_input_text_field_exists(self):
        """NLPResult must have nlp_input_text field for cleaned text."""
        r = NLPResult(source_text="test", nlp_input_text="cleaned test")
        assert r.nlp_input_text == "cleaned test"


# ---------------------------------------------------------------------------
# NLPProcessor initialization
# ---------------------------------------------------------------------------

class TestNLPProcessorInit:
    def test_model_not_loaded_at_init(self):
        proc = NLPProcessor()
        assert proc._model is None

    def test_process_empty_text_returns_error(self):
        proc = NLPProcessor()
        result = proc.process_text("")
        assert result.error is not None

    def test_process_whitespace_returns_error(self):
        proc = NLPProcessor()
        result = proc.process_text("   ")
        assert result.error is not None

    def test_process_doc_with_empty_dict_returns_error(self):
        proc = NLPProcessor()
        result = proc.process_doc({})
        assert result.error is not None


# ---------------------------------------------------------------------------
# NEW: Markdown pre-processing in process_text()
# ---------------------------------------------------------------------------

class TestProcessTextMarkdownCleaning:
    """
    Tests that process_text() cleans markdown before passing to the C++ engine.
    Root cause fix: the old code passed raw markdown directly to apply_on_text(),
    which gave poor NLP results due to #-prefixed headings, badge URLs, etc.
    """

    # ── dict-API mock (docling-nlp >= 1.x) ─────────────────────────────────
    _DICT_RESULT = {
        "properties": {
            "headers": ["type", "subj_hash", "subj_name", "subj_path", "label", "confidence"],
            "data": [["language", 123, "TEXT", "#", "en", 0.9]],
        },
        "instances": {
            "headers": ["type", "subtype", "subj_hash", "subj_name", "subj_path",
                        "conf", "hash", "ihash", "coor_i", "coor_j",
                        "char_i", "char_j", "ctok_i", "ctok_j", "wtok_i", "wtok_j",
                        "wtok-match", "name", "original"],
            "data": [
                ["term", "single-term", 0, "TEXT", "#", 1.0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 0, 1, "NLP", "NLP"],
                ["sentence", "proper", 0, "TEXT", "#", 1.0, 0, 0, 0, 0, 0, 11, 0, 0, 0, 0, 1, "NLP models.", "NLP models."],
            ],
        },
        "model-application": {"message": "success", "success": True},
        "text": "NLP models.",
        "type": "text",
        "dloc": "#",
    }

    def test_readme_text_sets_nlp_input_text(self):
        """
        process_text() on markdown must store the cleaned version in nlp_input_text.
        We don't need the live C++ model — just verify the pre-processing step.
        """
        proc = NLPProcessor()

        class MockModel:
            def apply_on_text(self_inner, text):
                return TestProcessTextMarkdownCleaning._DICT_RESULT

        proc._model = MockModel()

        result = proc.process_text(README_EXCERPT)

        # nlp_input_text must be the cleaned (de-markdowned) version
        assert result.nlp_input_text != ""
        assert "#" not in result.nlp_input_text          # no ATX heading markers
        assert "```" not in result.nlp_input_text         # no code fences
        assert "https://" not in result.nlp_input_text    # no URLs

        # Original markdown is preserved in source_text
        assert result.source_text == README_EXCERPT

    def test_clean_text_longer_than_empty(self):
        """After cleaning README-style input, the prose must be non-empty."""
        proc = NLPProcessor()
        captured = []

        class MockModel:
            def apply_on_text(self_inner, text):
                captured.append(text)
                return {"properties": {"headers": [], "data": []},
                        "instances": {"headers": [], "data": []}}

        proc._model = MockModel()
        proc.process_text(README_EXCERPT)

        assert len(captured) == 1
        assert len(captured[0].strip()) > 50  # substantial prose remains after cleaning

    def test_plain_prose_not_altered(self):
        """Plain text without markdown syntax should be passed through unchanged."""
        plain = "France is a country in Western Europe. Paris is the capital."
        proc = NLPProcessor()
        captured = []

        class MockModel:
            def apply_on_text(self_inner, text):
                captured.append(text)
                return {"properties": {"headers": [], "data": []},
                        "instances": {"headers": [], "data": []}}

        proc._model = MockModel()
        proc.process_text(plain)

        # Plain text must reach the engine unmodified
        assert captured[0] == plain

    def test_markdown_all_syntax_stripped(self):
        """Comprehensive: a README blob should have no markdown chars after clean."""
        proc = NLPProcessor()
        captured = []

        class MockModel:
            def apply_on_text(self_inner, text):
                captured.append(text)
                return {"properties": {"headers": [], "data": []},
                        "instances": {"headers": [], "data": []}}

        proc._model = MockModel()
        proc.process_text(README_EXCERPT)

        cleaned = captured[0]
        assert "```" not in cleaned
        assert "[![" not in cleaned
        # No remaining ATX-style heading markers (lines starting with #)
        for line in cleaned.splitlines():
            stripped = line.strip()
            if stripped:
                assert not stripped.startswith("#"), f"Found '#' line: {stripped!r}"


# ---------------------------------------------------------------------------
# NLPProcessor.process_chunks()
# ---------------------------------------------------------------------------

class TestProcessChunks:
    def test_empty_list(self):
        proc = NLPProcessor()
        def mock_model():
            raise RuntimeError("Model not available in test environment")
        proc._get_model = mock_model
        results = proc.process_chunks([])
        assert results == []

    def test_one_empty_chunk(self):
        proc = NLPProcessor()
        results = proc.process_chunks([""])
        assert len(results) == 1
        assert results[0].error is not None


# ---------------------------------------------------------------------------
# NLPProcessor.render_highlighted_text()
# ---------------------------------------------------------------------------

class TestRenderHighlightedText:
    def setup_method(self):
        self.proc = NLPProcessor()

    def test_empty_entities_returns_plain(self):
        html = self.proc.render_highlighted_text("Hello world", [])
        assert "Hello world" in html
        assert "<p>" in html

    def test_entity_is_highlighted(self):
        entities = [NLPEntity("term", "single-term", "France", 0, 6)]
        html = self.proc.render_highlighted_text("France is a country", entities)
        assert "<mark" in html
        assert "France" in html

    def test_multiple_entities(self):
        text = "France and Paris are famous."
        entities = [
            NLPEntity("term", "single-term", "France", 0, 6),
            NLPEntity("term", "single-term", "Paris", 11, 16),
        ]
        html = self.proc.render_highlighted_text(text, entities)
        assert html.count("<mark") >= 2

    def test_out_of_bounds_entities_handled(self):
        """Entities beyond text length should not crash."""
        text = "Short text"
        entities = [NLPEntity("term", "single-term", "nothing", 999, 1010)]
        html = self.proc.render_highlighted_text(text, entities)
        assert "Short text" in html

    def test_overlapping_entities_handled(self):
        """Overlapping entities should not crash."""
        text = "The French Republic"
        entities = [
            NLPEntity("term", "single-term", "French Republic", 4, 19),
            NLPEntity("term", "single-term", "French", 4, 10),  # overlaps
        ]
        html = self.proc.render_highlighted_text(text, entities)
        assert html is not None
        assert "<p>" in html

    def test_numval_color_coding(self):
        """numval entities: vivid red background (#ef4444) + near-white text."""
        text = "42 is a number"
        entities = [NLPEntity("numval", "ival", "42", 0, 2)]
        html = self.proc.render_highlighted_text(text, entities)
        assert "#ef4444" in html   # vivid red bg
        assert "#fff1f2" in html   # near-white fg

    def test_sentence_color_coding(self):
        """sentence entities: vivid blue background (#3b82f6) + near-white text."""
        text = "France is beautiful."
        entities = [NLPEntity("sentence", "", "France is beautiful.", 0, 20)]
        html = self.proc.render_highlighted_text(text, entities)
        assert "#3b82f6" in html   # vivid blue bg
        assert "#eff6ff" in html   # near-white fg

    def test_term_color_coding(self):
        """term entities: vivid green background (#22c55e) + near-black text."""
        text = "France is a country"
        entities = [NLPEntity("term", "single-term", "France", 0, 6)]
        html = self.proc.render_highlighted_text(text, entities)
        assert "#22c55e" in html   # vivid green bg
        assert "#052e16" in html   # near-black fg

    def test_abbreviation_color_coding(self):
        """abbreviation entities: vivid orange background (#f97316) + near-black text."""
        text = "NLP is powerful"
        entities = [NLPEntity("abbreviation", "", "NLP", 0, 3)]
        html = self.proc.render_highlighted_text(text, entities)
        assert "#f97316" in html   # vivid orange bg
        assert "#1c1917" in html   # near-black fg

    def test_verb_color_coding(self):
        """verb entities: vivid purple background (#a855f7) + near-white text."""
        text = "install the package"
        entities = [NLPEntity("verb", "", "install", 0, 7)]
        html = self.proc.render_highlighted_text(text, entities)
        assert "#a855f7" in html   # vivid purple bg
        assert "#faf5ff" in html   # near-white fg

    def test_name_color_coding(self):
        """name entities: vivid cyan background (#06b6d4) + near-black text."""
        text = "IBM is a company"
        entities = [NLPEntity("name", "", "IBM", 0, 3)]
        html = self.proc.render_highlighted_text(text, entities)
        assert "#06b6d4" in html   # vivid cyan bg
        assert "#083344" in html   # near-black fg

    def test_span_has_explicit_color_attribute(self):
        """Every entity span must carry an explicit color: style attribute."""
        text = "France is great"
        entities = [NLPEntity("term", "single-term", "France", 0, 6)]
        html = self.proc.render_highlighted_text(text, entities)
        assert "color:" in html    # explicit fg colour must be present

    def test_span_has_font_weight_bold(self):
        """Entity spans must be bold so text is readable at smaller font sizes."""
        text = "France is great"
        entities = [NLPEntity("term", "single-term", "France", 0, 6)]
        html = self.proc.render_highlighted_text(text, entities)
        assert "font-weight:600" in html


# ---------------------------------------------------------------------------
# NLPProcessor._parse_raw_result() — with mocked pandas data
# ---------------------------------------------------------------------------

class TestParseRawResult:
    """
    Tests for _parse_raw_result().
    docling-nlp >= 1.x returns a plain dict; legacy (<1.x) returned an object
    with pandas DataFrame attributes. Both paths are tested.
    """

    # ── dict-API helpers (docling-nlp >= 1.x) ──────────────────────────────

    def _make_dict_raw(self, props_data=None, inst_data=None):
        """Build a dict-form raw result as returned by docling-nlp >= 1.x."""
        prop_headers = ["type", "subj_hash", "subj_name", "subj_path", "label", "confidence"]
        inst_headers = ["type", "subtype", "subj_hash", "subj_name", "subj_path",
                        "conf", "hash", "ihash", "coor_i", "coor_j",
                        "char_i", "char_j", "ctok_i", "ctok_j", "wtok_i", "wtok_j",
                        "wtok-match", "name", "original"]
        return {
            "properties": {"headers": prop_headers, "data": props_data or []},
            "instances": {"headers": inst_headers, "data": inst_data or []},
            "type": "text", "dloc": "#",
        }

    def _inst_row(self, etype, subtype, original, char_i, char_j):
        """Build an instance data row with the full column list."""
        return [etype, subtype, 0, "TEXT", "#", 1.0, 0, 0, 0, 0,
                char_i, char_j, 0, 0, 0, 0, 1, original, original]

    # ── dict-API tests ──────────────────────────────────────────────────────

    def test_dict_api_parses_language(self):
        """Dict-form: language property extracted correctly."""
        raw = self._make_dict_raw(
            props_data=[["language", 0, "TEXT", "#", "en", 0.92]]
        )
        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(raw, result)
        assert result.language == "en"
        assert abs(result.language_confidence - 0.92) < 0.001

    def test_dict_api_language_among_multiple_props(self):
        """Dict-form: language found even when mixed with other properties."""
        raw = self._make_dict_raw(
            props_data=[
                ["other_prop", 0, "TEXT", "#", "x", 0.1],
                ["language", 0, "TEXT", "#", "en", 0.88],
            ]
        )
        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(raw, result)
        assert result.language == "en"
        assert abs(result.language_confidence - 0.88) < 0.001

    def test_dict_api_parses_term_and_sentence(self):
        """Dict-form: term and sentence instances extracted into lists."""
        raw = self._make_dict_raw(
            inst_data=[
                self._inst_row("term", "single-term", "France", 0, 6),
                self._inst_row("sentence", "proper", "France is a country.", 0, 20),
                self._inst_row("numval", "ival", "42", 50, 52),
            ]
        )
        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(raw, result)

        assert len(result.entities) == 3
        assert "France" in result.terms
        assert "France is a country." in result.sentences
        assert "42" in result.numeric_values

    def test_dict_api_parses_abbreviation(self):
        """Dict-form: abbreviation instance captured in result.abbreviations."""
        raw = self._make_dict_raw(
            inst_data=[self._inst_row("abbreviation", "", "NLP", 0, 3)]
        )
        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(raw, result)
        assert "NLP" in result.abbreviations

    def test_dict_api_parses_verb(self):
        """Dict-form: verb instance captured in result.verbs."""
        raw = self._make_dict_raw(
            inst_data=[self._inst_row("verb", "", "install", 0, 7)]
        )
        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(raw, result)
        assert "install" in result.verbs

    def test_dict_api_parses_name(self):
        """Dict-form: name instance captured in result.names."""
        raw = self._make_dict_raw(
            inst_data=[self._inst_row("name", "", "IBM", 0, 3)]
        )
        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(raw, result)
        assert "IBM" in result.names

    def test_dict_api_empty_data_is_harmless(self):
        """Dict-form with empty data lists should not crash."""
        raw = self._make_dict_raw()
        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(raw, result)
        assert result.entities == []
        assert result.language == "unknown"

    # ── legacy pandas-object tests (kept for backwards-compat coverage) ─────

    def test_legacy_parses_language_from_properties(self):
        """Legacy object-form: language extracted from pandas DataFrame."""
        import pandas as pd

        class MockRaw:
            properties = pd.DataFrame([
                {"type": "language", "label": "en", "confidence": 0.92}
            ])
            instances = pd.DataFrame()

        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(MockRaw(), result)
        assert result.language == "en"
        assert abs(result.language_confidence - 0.92) < 0.001

    def test_legacy_parses_entities_from_instances(self):
        """Legacy object-form: entities extracted from pandas DataFrame."""
        import pandas as pd

        class MockRaw:
            properties = pd.DataFrame()
            instances = pd.DataFrame([
                {"type": "term", "subtype": "single-term",
                 "original": "France", "char_i": 0, "char_j": 6},
                {"type": "sentence", "subtype": "",
                 "original": "France is a country.", "char_i": 0, "char_j": 20},
                {"type": "numval", "subtype": "ival",
                 "original": "42", "char_i": 50, "char_j": 52},
            ])

        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(MockRaw(), result)

        assert len(result.entities) == 3
        assert "France" in result.terms
        assert "France is a country." in result.sentences
        assert "42" in result.numeric_values

    def test_legacy_parses_abbreviation(self):
        """Legacy object-form: abbreviation entity captured."""
        import pandas as pd

        class MockRaw:
            properties = pd.DataFrame()
            instances = pd.DataFrame([
                {"type": "abbreviation", "subtype": "",
                 "original": "NLP", "char_i": 0, "char_j": 3},
            ])

        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(MockRaw(), result)
        assert "NLP" in result.abbreviations

    def test_legacy_parses_verb(self):
        """Legacy object-form: verb entity captured."""
        import pandas as pd

        class MockRaw:
            properties = pd.DataFrame()
            instances = pd.DataFrame([
                {"type": "verb", "subtype": "",
                 "original": "install", "char_i": 0, "char_j": 7},
            ])

        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(MockRaw(), result)
        assert "install" in result.verbs

    def test_handles_missing_properties_gracefully(self):
        """Should not raise even if raw result has no properties attr."""
        class MockRaw:
            pass

        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(MockRaw(), result)
        assert result.language == "unknown"

    def test_legacy_handles_empty_dataframes(self):
        """Legacy object-form with empty DataFrames should not crash."""
        import pandas as pd

        class MockRaw:
            properties = pd.DataFrame()
            instances = pd.DataFrame()

        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(MockRaw(), result)
        assert result.entities == []
        assert result.language == "unknown"

    def test_legacy_language_among_multiple_properties(self):
        """
        BUG FIX: original code used props_df.get() (column getter, not row filter).
        Fix uses props_df['type'] == 'language'. Verify language is found correctly.
        """
        import pandas as pd

        class MockRaw:
            properties = pd.DataFrame([
                {"type": "language", "label": "en", "confidence": 0.88},
                {"type": "other_property", "label": "x", "confidence": 0.1},
            ])
            instances = pd.DataFrame()

        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(MockRaw(), result)
        assert result.language == "en"
        assert abs(result.language_confidence - 0.88) < 0.001

    def test_properties_without_type_column_handled(self):
        """Properties DataFrame without 'type' column should not crash."""
        import pandas as pd

        class MockRaw:
            properties = pd.DataFrame([{"label": "en", "confidence": 0.5}])
            instances = pd.DataFrame()

        proc = NLPProcessor()
        result = NLPResult(source_text="test")
        proc._parse_raw_result(MockRaw(), result)
        assert result.language == "unknown"
