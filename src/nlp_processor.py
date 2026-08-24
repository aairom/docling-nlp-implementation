"""
nlp_processor.py — NLP Entity & Relation Extraction Layer
===========================================================
Wraps the `docling-nlp` library, which has a C++ core compiled via pybind11.

C++ Integration Architecture
------------------------------
docling-nlp is structured as follows:
  ┌─────────────────────────────────────────┐
  │  Python API  (docling_nlp.nlp_utils)    │
  │  ┌─────────────────────────────────┐    │
  │  │  pybind11 bindings              │    │
  │  │  ┌───────────────────────────┐  │    │
  │  │  │  C++ NLP Core             │  │    │
  │  │  │  - Term extraction        │  │    │
  │  │  │  - Sentence detection     │  │    │
  │  │  │  - Language detection     │  │    │
  │  │  │  - Abbreviation handling  │  │    │
  │  │  │  - Verb/relation extraction│  │    │
  │  │  └───────────────────────────┘  │    │
  │  └─────────────────────────────────┘    │
  └─────────────────────────────────────────┘

The Python code in this file calls the pybind11-wrapped C++ functions.
This is the C++ integration component of the demo application.

Features demonstrated:
  - apply_on_text():  process arbitrary text
  - apply_on_doc():   process a Docling-converted document JSON
  - Language detection
  - Term extraction (single-term, enum-term, etc.)
  - Sentence segmentation
  - Parenthesis/reference detection
  - Numeric value extraction
  - Abbreviation detection (e.g. "NLP (Natural Language Processing)")
  - Verb/relation detection

Input pre-processing
---------------------
Markdown text (README files, documentation) must be cleaned before being
passed to apply_on_text(). The C++ model expects clean prose; markdown
syntax (headings, code blocks, badge links) degrades tokenisation and
NLP quality. clean_markdown_for_nlp() in utils.py handles this.
"""

from dataclasses import dataclass, field
from typing import Optional
from loguru import logger

from src.utils import force_model_download, is_verbose_model_loading, clean_markdown_for_nlp, is_markdown_text


# ---------------------------------------------------------------------------
# Result data classes
# ---------------------------------------------------------------------------

@dataclass
class NLPEntity:
    """Represents a single extracted NLP entity."""
    entity_type: str      # sentence | term | expression | parenthesis | numval
    subtype: str          # e.g. single-term, enum-term-mark-3, ival, …
    text: str             # Original text span
    char_start: int = 0   # Start character offset in source text
    char_end: int = 0     # End character offset in source text


@dataclass
class NLPResult:
    """Holds all NLP artefacts extracted from a piece of text."""
    source_text: str
    # The cleaned text that was actually passed to the C++ NLP engine.
    # For markdown input this differs from source_text (which retains the original).
    nlp_input_text: str = ""
    language: str = "unknown"
    language_confidence: float = 0.0
    entities: list[NLPEntity] = field(default_factory=list)
    sentences: list[str] = field(default_factory=list)
    terms: list[str] = field(default_factory=list)
    expressions: list[str] = field(default_factory=list)
    numeric_values: list[str] = field(default_factory=list)
    abbreviations: list[str] = field(default_factory=list)  # e.g. "NLP", "AI"
    verbs: list[str] = field(default_factory=list)           # verb instances
    names: list[str] = field(default_factory=list)           # proper names / person names
    raw_properties: list[dict] = field(default_factory=list)
    raw_instances: list[dict] = field(default_factory=list)
    error: Optional[str] = None

    def to_summary(self) -> dict:
        """Return a JSON-serialisable summary of the NLP result."""
        return {
            "language": self.language,
            "language_confidence": round(self.language_confidence, 4),
            "entity_count": len(self.entities),
            "sentence_count": len(self.sentences),
            "term_count": len(self.terms),
            "expression_count": len(self.expressions),
            "numeric_value_count": len(self.numeric_values),
            "abbreviation_count": len(self.abbreviations),
            "verb_count": len(self.verbs),
            "name_count": len(self.names),
        }


# ---------------------------------------------------------------------------
# Core NLP processor
# ---------------------------------------------------------------------------

class NLPProcessor:
    """
    Wraps docling-nlp's Python interface to the C++ NLP engine.

    The C++ core is accessed via pybind11 bindings packaged inside docling-nlp.
    Methods:
        process_text(text)        — apply NLP on a raw text string
        process_chunks(chunks)    — apply NLP on a list of text chunks
        process_doc(doc_json)     — apply NLP on a Docling document JSON
    """

    def __init__(self):
        """
        Lazy-initialize the C++-backed NLP model.
        Model loading downloads pretrained weights if not cached locally.
        """
        self._model = None
        logger.info("NLPProcessor initialized (C++ model not yet loaded)")

    def _get_model(self):
        """
        Lazily load and return the docling-nlp model (C++ backed via pybind11).
        On first call this will download pretrained NLP model weights.
        """
        if self._model is not None:
            return self._model

        try:
            # --- Import: docling-nlp model loading utility ---
            from docling_nlp.utils.load_pretrained_models import load_pretrained_nlp_models
            from docling_nlp.nlp_utils import init_nlp_model

            # Download pretrained weights (C++ NLP model)
            logger.info("Loading pretrained NLP models (C++ core via pybind11)…")
            load_pretrained_nlp_models(
                force=force_model_download(),
                verbose=is_verbose_model_loading(),
            )

            # Initialise the C++ NLP model via pybind11 bindings
            self._model = init_nlp_model()
            logger.info("C++ NLP model loaded successfully via pybind11")

        except ImportError as exc:
            raise RuntimeError(
                "docling-nlp is not installed. Run: pip install docling-nlp"
            ) from exc
        return self._model

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def process_text(self, text: str) -> NLPResult:
        """
        Apply the C++ NLP engine to a raw text string.

        PRE-PROCESSING: If the text contains markdown syntax (detected by
        is_markdown_text()), it is cleaned with clean_markdown_for_nlp() before
        being passed to the C++ engine. The original text is preserved in
        result.source_text; the cleaned version is stored in result.nlp_input_text
        so the GUI can show both.

        This calls mdl.apply_on_text(text) from the docling-nlp Python API
        which internally invokes the compiled C++ NLP routines via pybind11.

        Args:
            text: Any plain-text or markdown string

        Returns:
            NLPResult with entities, sentences, terms, language, etc.
        """
        result = NLPResult(source_text=text)
        if not text or not text.strip():
            result.error = "Empty text input"
            return result

        # --- FIX: clean markdown before passing to C++ NLP engine ---
        # The C++ model expects clean prose, not markdown syntax.
        # Markdown headings use '#' which docling-nlp treats as a path anchor,
        # badge URLs are noisy noise strings, code blocks are not prose, etc.
        if is_markdown_text(text):
            nlp_input = clean_markdown_for_nlp(text)
            logger.debug("Markdown detected — cleaned text before NLP processing")
        else:
            nlp_input = text

        result.nlp_input_text = nlp_input

        if not nlp_input.strip():
            result.error = "Text is empty after markdown cleaning"
            return result

        try:
            model = self._get_model()

            # --- Core C++ NLP call ---
            # apply_on_text returns a result object with .properties and .instances
            raw = model.apply_on_text(nlp_input)

            # Parse the result into our NLPResult structure
            self._parse_raw_result(raw, result)
            logger.info(
                f"NLP processed: lang={result.language} | "
                f"entities={len(result.entities)} | terms={len(result.terms)}"
            )

        except Exception as exc:
            error_msg = f"NLP processing failed: {exc}"
            logger.error(error_msg)
            result.error = error_msg

        return result

    def process_chunks(self, chunks: list[str]) -> list[NLPResult]:
        """
        Apply NLP to a list of text chunks (e.g. document paragraphs).
        Each chunk is processed independently by the C++ engine.

        Returns:
            List of NLPResult objects, one per input chunk.
        """
        results = []
        for idx, chunk in enumerate(chunks):
            logger.debug(f"Processing chunk {idx + 1}/{len(chunks)}")
            results.append(self.process_text(chunk))
        return results

    def process_doc(self, doc_json: dict) -> NLPResult:
        """
        Apply NLP directly on a Docling document JSON object.
        Uses mdl.apply_on_doc() which applies C++ NLP to every text block.

        Args:
            doc_json: Docling document as a Python dict

        Returns:
            NLPResult with aggregated entities across the entire document.
        """
        result = NLPResult(source_text="<docling_document>")
        if not doc_json:
            result.error = "Empty document JSON"
            return result

        try:
            model = self._get_model()

            # --- Core C++ NLP call on full document ---
            enriched = model.apply_on_doc(doc_json)

            # Flatten all block-level NLP results into a single NLPResult
            all_text_parts = []
            for block_result in (enriched if isinstance(enriched, list) else [enriched]):
                if hasattr(block_result, "properties") and hasattr(block_result, "instances"):
                    chunk_result = NLPResult(source_text="")
                    self._parse_raw_result(block_result, chunk_result)
                    result.entities.extend(chunk_result.entities)
                    result.sentences.extend(chunk_result.sentences)
                    result.terms.extend(chunk_result.terms)
                    if chunk_result.language != "unknown":
                        result.language = chunk_result.language
                        result.language_confidence = chunk_result.language_confidence

            logger.info(f"Document NLP complete: {len(result.entities)} entities found")

        except Exception as exc:
            error_msg = f"Document NLP failed: {exc}"
            logger.error(error_msg)
            result.error = error_msg

        return result

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _parse_raw_result(self, raw, result: NLPResult) -> None:
        """
        Parse the raw output from apply_on_text() / apply_on_doc() into
        our NLPResult dataclass.

        docling-nlp 1.2.0 API change
        -----------------------------
        In docling-nlp >= 1.x, apply_on_text() returns a plain Python dict:

          {
            "properties": {"headers": [...], "data": [[...], ...]},
            "instances":  {"headers": [...], "data": [[...], ...]},
            "applied_models": [...],
            "text": "...",
            ...
          }

        Older versions (< 1.x) returned an object with pandas DataFrame
        attributes (.properties, .instances). Both forms are handled here.
        The dict form uses zero-indexed positional data + a separate headers
        list; we zip(headers, row) to get named fields.

        Entity types returned by the C++ engine (as of v1.2.0):
          sentence, term, expression, name, numval, parenthesis,
          cite, link, quote, abbreviation, verb
        """

        # ── Helper: turn a raw result into (props_rows, inst_rows) as
        #           list-of-dicts regardless of dict vs DataFrame form ──────
        props_rows = []
        inst_rows = []

        if isinstance(raw, dict):
            # docling-nlp >= 1.x returns a plain dict with headers+data arrays
            try:
                ph = raw.get("properties", {}).get("headers", [])
                pd_ = raw.get("properties", {}).get("data", [])
                props_rows = [dict(zip(ph, row)) for row in pd_]
            except Exception as e:
                logger.debug(f"Could not read properties from dict: {e}")

            try:
                ih = raw.get("instances", {}).get("headers", [])
                id_ = raw.get("instances", {}).get("data", [])
                inst_rows = [dict(zip(ih, row)) for row in id_]
            except Exception as e:
                logger.debug(f"Could not read instances from dict: {e}")

        else:
            # Legacy: object with pandas DataFrame attributes
            try:
                import pandas as pd
                props_df = raw.properties if hasattr(raw, "properties") else pd.DataFrame()
                if not props_df.empty and "type" in props_df.columns:
                    props_rows = props_df.to_dict(orient="records")
            except Exception as e:
                logger.debug(f"Could not read legacy properties: {e}")

            try:
                import pandas as pd
                inst_df = raw.instances if hasattr(raw, "instances") else pd.DataFrame()
                if not inst_df.empty:
                    inst_rows = inst_df.to_dict(orient="records")
            except Exception as e:
                logger.debug(f"Could not read legacy instances: {e}")

        # ── Parse language from properties ──────────────────────────────────
        result.raw_properties = props_rows
        for row in props_rows:
            if str(row.get("type", "")) == "language":
                result.language = str(row.get("label", "unknown"))
                result.language_confidence = float(row.get("confidence", 0.0))
                break

        # ── Parse entity instances — all annotation layers ──────────────────
        result.raw_instances = inst_rows
        for row in inst_rows:
            etype    = str(row.get("type", ""))
            subtype  = str(row.get("subtype", ""))
            original = str(row.get("original", row.get("name", "")))
            char_i   = int(row.get("char_i", 0))
            char_j   = int(row.get("char_j", 0))

            if not etype:
                continue

            entity = NLPEntity(
                entity_type=etype,
                subtype=subtype,
                text=original,
                char_start=char_i,
                char_end=char_j,
            )
            result.entities.append(entity)

            # Categorise into named convenience lists (all annotation layers)
            if etype == "sentence":
                result.sentences.append(original)
            elif etype == "term":
                result.terms.append(original)
            elif etype == "expression":
                result.expressions.append(original)
            elif etype == "numval":
                result.numeric_values.append(original)
            elif etype == "abbreviation":
                result.abbreviations.append(original)
            elif etype == "verb":
                result.verbs.append(original)
            elif etype == "name":
                result.names.append(original)
            # parenthesis / cite / link / quote → in entities only

    # ------------------------------------------------------------------
    # Utility: render coloured highlight HTML
    # ------------------------------------------------------------------

    def render_highlighted_text(self, text: str, entities: list[NLPEntity]) -> str:
        """
        Build an HTML string with entity spans colour-coded by type.
        Used in the Streamlit GUI to visually annotate NLP results.
        """
        if not entities:
            return f"<p>{text}</p>"

        # Saturated colours that stay readable on both Streamlit dark & light themes.
        # Each entry is (background, text-colour) so the span always forces dark text.
        TYPE_COLORS = {
            "term":         ("#22c55e", "#052e16"),   # vivid green  / near-black
            "sentence":     ("#3b82f6", "#eff6ff"),   # vivid blue   / near-white
            "expression":   ("#eab308", "#1c1917"),   # vivid amber  / near-black
            "numval":       ("#ef4444", "#fff1f2"),   # vivid red    / near-white
            "parenthesis":  ("#6b7280", "#f9fafb"),   # slate grey   / near-white
            "abbreviation": ("#f97316", "#1c1917"),   # vivid orange / near-black
            "verb":         ("#a855f7", "#faf5ff"),   # vivid purple / near-white
            "name":         ("#06b6d4", "#083344"),   # vivid cyan   / near-black
        }

        # Sort entities by start position
        sorted_entities = sorted(entities, key=lambda e: e.char_start)

        html_parts = []
        cursor = 0
        for ent in sorted_entities:
            start, end = ent.char_start, ent.char_end
            # Clamp to text length
            start = min(start, len(text))
            end = min(end, len(text))
            if start < cursor or start >= end:
                continue

            # Plain text before this entity
            if cursor < start:
                html_parts.append(text[cursor:start])

            # Coloured entity span — explicit fg colour forces readability on dark theme
            bg, fg = TYPE_COLORS.get(ent.entity_type, ("#64748b", "#f8fafc"))
            label = f"{ent.entity_type}" + (f":{ent.subtype}" if ent.subtype else "")
            span = (
                f'<mark style="background:{bg}; color:{fg}; border-radius:4px; '
                f'padding:2px 5px; font-size:0.88em; font-weight:600;" '
                f'title="{label}">{text[start:end]}</mark>'
            )
            html_parts.append(span)
            cursor = end

        # Remainder of text
        if cursor < len(text):
            html_parts.append(text[cursor:])

        return "<p>" + "".join(html_parts) + "</p>"
