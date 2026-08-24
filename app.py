"""
app.py — Docling NLP Demo — Streamlit GUI Application
=======================================================
Main entry point for the Docling NLP demonstration application.

Architecture:
  ┌───────────────────────────────────────────────────────┐
  │                  Streamlit GUI (app.py)               │
  │  Input Panel            │  Output / Results Panel     │
  │  - Text input           │  - Language detection       │
  │  - File upload          │  - Entity highlights        │
  │  - URL input            │  - Term/sentence tables     │
  │  - Sample loader        │  - Markdown preview         │
  │                         │  - Table extraction         │
  │                         │  - JSON export              │
  └──────────┬──────────────┴────────────┬────────────────┘
             │                           │
  ┌──────────▼──────────┐   ┌────────────▼──────────────┐
  │  DoclingProcessor   │   │     NLPProcessor           │
  │  (Python/docling)   │   │  (C++ core via pybind11)   │
  │  - PDF/DOCX/HTML    │   │  - Term extraction         │
  │  - Markdown export  │   │  - Language detection      │
  │  - Table extraction │   │  - Sentence segmentation   │
  └─────────────────────┘   └────────────────────────────┘

Usage:
    streamlit run app.py [-- --server.port 8501]
"""

import json
from pathlib import Path
from typing import Optional

import streamlit as st
import pandas as pd

from src.docling_processor import DoclingProcessor, DoclingProcessingResult
from src.nlp_processor import NLPProcessor, NLPResult
from src.utils import list_input_files, get_input_dir, get_output_dir, merge_nlp_results

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Docling NLP Demo",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "About": (
            "**Docling NLP Demo** — Document parsing + C++ NLP entity extraction.\n\n"
            "- [docling](https://github.com/docling-project/docling)\n"
            "- [docling-nlp](https://github.com/docling-project/docling-nlp)"
        )
    },
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------

st.markdown("""
<style>
    .main-header { font-size: 2rem; font-weight: 700; color: #1f2937; margin-bottom: 0; }
    .sub-header  { font-size: 0.95rem; color: #6b7280; margin-top: 0; margin-bottom: 1.5rem; }
    .badge-cpp   {
        background: #1d4ed8; color: white; padding: 2px 8px;
        border-radius: 4px; font-size: 0.75rem; font-weight: 600;
    }
    .badge-py    {
        background: #15803d; color: white; padding: 2px 8px;
        border-radius: 4px; font-size: 0.75rem; font-weight: 600;
    }
    .result-box  {
        background: #f8fafc; border: 1px solid #e2e8f0;
        border-radius: 8px; padding: 1rem; margin: 0.5rem 0;
    }
    .entity-legend span {
        display: inline-block; margin-right: 1rem;
        padding: 2px 6px; border-radius: 3px; font-size: 0.82rem;
    }
    .error-box {
        background: #fef2f2; border: 1px solid #fca5a5;
        border-radius: 6px; padding: 0.75rem; color: #991b1b;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Session state initialization
# ---------------------------------------------------------------------------

if "doc_result" not in st.session_state:
    st.session_state.doc_result: Optional[DoclingProcessingResult] = None
if "nlp_result" not in st.session_state:
    st.session_state.nlp_result: Optional[NLPResult] = None
if "nlp_results_chunks" not in st.session_state:
    st.session_state.nlp_results_chunks: list = []
if "processor_loaded" not in st.session_state:
    st.session_state.processor_loaded = False

# ---------------------------------------------------------------------------
# Processor singletons (cached to avoid reload on every interaction)
# ---------------------------------------------------------------------------

@st.cache_resource(show_spinner="Loading Docling processor…")
def get_docling_processor() -> DoclingProcessor:
    """Cache the DoclingProcessor so it is not re-instantiated on every run."""
    return DoclingProcessor()


@st.cache_resource(show_spinner="Loading C++ NLP model via pybind11…")
def get_nlp_processor() -> NLPProcessor:
    """Cache the NLPProcessor (which wraps the C++ NLP core)."""
    return NLPProcessor()


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

st.markdown('<div class="main-header">📄 Docling NLP Demo</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-header">'
    'Document parsing powered by <strong>docling</strong> '
    '<span class="badge-py">Python</span>&nbsp;+ '
    'NLP entity extraction powered by <strong>docling-nlp</strong> '
    '<span class="badge-cpp">C++ core via pybind11</span>'
    '</div>',
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Sidebar — Configuration
# ---------------------------------------------------------------------------

with st.sidebar:
    st.header("⚙️ Configuration")
    st.caption("Settings applied to all processing modes.")

    show_raw_json = st.checkbox("Show raw JSON output", value=False)
    save_to_disk = st.checkbox("Save results to output/", value=True)
    highlight_entities = st.checkbox("Highlight entities in text", value=True)

    st.divider()
    st.subheader("Entity Filter")
    show_sentences = st.checkbox("Sentences", value=True)
    show_terms = st.checkbox("Terms", value=True)
    show_expressions = st.checkbox("Expressions", value=False)
    show_numvals = st.checkbox("Numeric values", value=True)
    show_parentheses = st.checkbox("Parentheses", value=False)
    show_abbreviations = st.checkbox("Abbreviations", value=True)
    show_verbs = st.checkbox("Verbs", value=False)
    show_names = st.checkbox("Names", value=True)

    enabled_types = set()
    if show_sentences: enabled_types.add("sentence")
    if show_terms: enabled_types.add("term")
    if show_expressions: enabled_types.add("expression")
    if show_numvals: enabled_types.add("numval")
    if show_parentheses: enabled_types.add("parenthesis")
    if show_abbreviations: enabled_types.add("abbreviation")
    if show_verbs: enabled_types.add("verb")
    if show_names: enabled_types.add("name")

    st.divider()
    st.markdown(
        "**Libraries:**\n"
        "- [docling](https://github.com/docling-project/docling) — document parsing\n"
        "- [docling-nlp](https://github.com/docling-project/docling-nlp) — C++ NLP engine"
    )

# ---------------------------------------------------------------------------
# Input Section
# ---------------------------------------------------------------------------

st.header("1️⃣  Input")

tab_text, tab_file, tab_url, tab_sample = st.tabs([
    "📝 Raw Text", "📂 File Upload", "🌐 URL / Path", "🧪 Sample"
])

input_text: Optional[str] = None
input_source: Optional[str] = None
process_mode: str = "text"   # "text" | "document"

# --- Tab 1: Raw Text ---
with tab_text:
    st.caption(
        "Enter any plain text. The C++ NLP engine will extract terms, sentences, "
        "language, and other entities."
    )
    text_input = st.text_area(
        "Input text",
        height=200,
        placeholder=(
            "Paste any text here…\n\n"
            "Example: France is a country in Western Europe. "
            "It includes overseas territories in the Americas and the Atlantic Ocean."
        ),
        label_visibility="collapsed",
    )
    run_text = st.button("▶  Run NLP on Text", type="primary", key="run_text")
    if run_text and text_input.strip():
        input_text = text_input.strip()
        process_mode = "text"

# --- Tab 2: File Upload ---
with tab_file:
    st.caption(
        "Upload a document (PDF, DOCX, PPTX, XLSX, HTML, TXT, MD, PNG, JPEG, …). "
        "Docling will parse the document, then the C++ NLP engine will annotate the text."
    )
    uploaded = st.file_uploader(
        "Upload a document",
        type=[
            "pdf", "docx", "pptx", "xlsx", "html", "htm",
            "txt", "md", "png", "jpg", "jpeg", "tiff", "epub",
        ],
        label_visibility="collapsed",
    )
    run_file = st.button("▶  Process Document", type="primary", key="run_file")
    if run_file and uploaded is not None:
        # Save uploaded file to a temp location under input/
        tmp_path = get_input_dir() / uploaded.name
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_bytes(uploaded.getvalue())
        input_source = str(tmp_path)
        process_mode = "document"

# --- Tab 3: URL / Path ---
with tab_url:
    st.caption(
        "Enter a URL (e.g. an arXiv PDF) or a local file path. "
        "Docling will fetch and convert it."
    )
    url_input = st.text_input(
        "URL or file path",
        placeholder="https://arxiv.org/pdf/2408.09869  or  /path/to/file.pdf",
        label_visibility="collapsed",
    )
    run_url = st.button("▶  Fetch & Process", type="primary", key="run_url")
    if run_url and url_input.strip():
        input_source = url_input.strip()
        process_mode = "document"

# --- Tab 4: Sample Inputs ---
with tab_sample:
    st.caption("Pre-loaded sample inputs for a quick end-to-end demonstration.")

    sample_options = {
        "France (Wikipedia excerpt)": (
            "France (French: [fʁɑ̃s] Listen), officially the French Republic "
            "(French: République française [ʁepyblik fʁɑ̃sɛz]),[14] is a country "
            "located primarily in Western Europe. It also includes overseas regions "
            "and territories in the Americas and the Atlantic, Pacific and Indian "
            "Oceans,[XII] giving it one of the largest discontiguous exclusive "
            "economic zones in the world. France has a total area of 643,801 km² "
            "and a population of approximately 68 million people. Paris is the capital "
            "and most populous city with around 2.1 million residents in the city proper."
        ),
        "AI & Machine Learning excerpt": (
            "Artificial intelligence (AI) is intelligence demonstrated by machines, "
            "as opposed to the natural intelligence displayed by animals including humans. "
            "AI research has been defined as the field of study of intelligent agents, "
            "which refers to any system that perceives its environment and takes actions "
            "that maximize its chance of achieving its goals. "
            "Machine learning (ML) is a subset of artificial intelligence (AI) that "
            "provides systems the ability to automatically learn and improve from "
            "experience without being explicitly programmed. Deep learning uses neural "
            "networks with many layers (hence 'deep') to model complex patterns in data."
        ),
        "Scientific abstract": (
            "We present a novel approach to document understanding that combines "
            "layout analysis with natural language processing (NLP) to extract "
            "structured information from unstructured PDF documents. "
            "Our method achieves a precision of 94.3% and a recall of 91.7% on the "
            "DocBank benchmark dataset (Zhang et al., 2020). "
            "The system processes approximately 1.2 million tokens per second on "
            "a standard CPU using our C++ NLP backend compiled with pybind11 bindings. "
            "Key innovations include: (1) hierarchical text chunking, "
            "(2) cross-reference resolution, and (3) table structure detection."
        ),
    }

    sample_files = list_input_files()
    sample_file_names = {f.name: str(f) for f in sample_files}

    # Combine built-in samples with any files found in input/
    all_samples = {
        **{f"📄 File: {name}": ("__file__", path)
           for name, path in sample_file_names.items()},
        **{f"📝 Text: {name}": ("__text__", text)
           for name, text in sample_options.items()},
    }

    if all_samples:
        chosen_sample = st.selectbox(
            "Choose a sample",
            list(all_samples.keys()),
            label_visibility="collapsed",
        )
        run_sample = st.button("▶  Run Sample", type="primary", key="run_sample")
        if run_sample:
            kind, value = all_samples[chosen_sample]
            if kind == "__file__":
                input_source = value
                process_mode = "document"
            else:
                input_text = value
                process_mode = "text"
    else:
        st.info("No sample files found in `input/`. Using built-in text samples.")
        chosen_text_sample = st.selectbox(
            "Choose a text sample",
            list(sample_options.keys()),
            label_visibility="collapsed",
        )
        run_ts = st.button("▶  Run Sample", type="primary", key="run_ts2")
        if run_ts:
            input_text = sample_options[chosen_text_sample]
            process_mode = "text"


# ---------------------------------------------------------------------------
# Processing Logic
# ---------------------------------------------------------------------------

def run_pipeline_on_text(text: str):
    """
    Run NLP pipeline on raw text input (Raw Text tab or Sample tab text).

    FIX 1: convert_text() now stores cleaned plain_text separately from
            the original markdown (result.markdown), so offset alignment works.
    FIX 2: Text is processed per-chunk so long README-style docs get full
            coverage. chunk_results are stored and merged into a unified result.
    FIX 3: The old code called process_text(text) once on the full blob.
            Now we chunk → process each chunk → merge, so no truncation.
    """
    nlp_proc = get_nlp_processor()
    doc_proc = get_docling_processor()

    # Wrap text in a DoclingProcessingResult; clean plain_text is computed inside
    st.session_state.doc_result = doc_proc.convert_text(text)
    doc_result = st.session_state.doc_result
    chunks = doc_result.chunks

    if chunks:
        with st.spinner(f"Running C++ NLP on {len(chunks)} chunk(s)…"):
            # FIX: process per chunk — no more single truncated call
            chunk_results = nlp_proc.process_chunks(chunks)
            st.session_state.nlp_results_chunks = chunk_results
            # FIX: merge all chunk results instead of re-running on truncated text
            st.session_state.nlp_result = merge_nlp_results(chunk_results)
    else:
        # Fallback: single call on the (cleaned) plain text
        with st.spinner("Running C++ NLP engine (docling-nlp)…"):
            st.session_state.nlp_result = nlp_proc.process_text(
                doc_result.plain_text or text
            )
            st.session_state.nlp_results_chunks = []

    if save_to_disk:
        try:
            out_dir = doc_proc.save_result(doc_result, prefix="nlp_text")
            st.success(f"Results saved → `{out_dir}`")
        except Exception as e:
            st.warning(f"Could not save results: {e}")


def run_pipeline_on_document(source: str):
    """
    Run full document parsing + NLP pipeline on a file/URL.

    FIX: The old merge strategy called process_text(plain_text[:5000]) which
         silently truncated long documents. Now we use merge_nlp_results() on
         the already-computed chunk_results — no text is ever truncated.
    """
    doc_proc = get_docling_processor()
    nlp_proc = get_nlp_processor()

    # Step 1: Parse document with Docling (Python layer)
    with st.spinner(f"Parsing document with Docling: `{Path(source).name if Path(source).exists() else source}`…"):
        st.session_state.doc_result = doc_proc.convert(source)

    if st.session_state.doc_result.error:
        st.error(f"Document conversion failed: {st.session_state.doc_result.error}")
        return

    # Step 2: Apply C++ NLP to each text chunk
    chunks = st.session_state.doc_result.chunks
    if chunks:
        with st.spinner(f"Running C++ NLP on {len(chunks)} text chunk(s)…"):
            chunk_results = nlp_proc.process_chunks(chunks)
            st.session_state.nlp_results_chunks = chunk_results
            # FIX: merge chunk results — no 5000-char truncation
            st.session_state.nlp_result = merge_nlp_results(chunk_results)
    else:
        st.warning("No text chunks extracted from document.")
        st.session_state.nlp_result = None
        st.session_state.nlp_results_chunks = []

    if save_to_disk:
        try:
            out_dir = doc_proc.save_result(st.session_state.doc_result, prefix="doc_nlp")
            st.success(f"Results saved → `{out_dir}`")
        except Exception as e:
            st.warning(f"Could not save results: {e}")


# Trigger processing
if input_text and process_mode == "text":
    run_pipeline_on_text(input_text)
elif input_source and process_mode == "document":
    run_pipeline_on_document(input_source)


# ---------------------------------------------------------------------------
# Output / Results Section
# ---------------------------------------------------------------------------

st.header("2️⃣  Results")

doc_result: Optional[DoclingProcessingResult] = st.session_state.get("doc_result")
nlp_result: Optional[NLPResult] = st.session_state.get("nlp_result")

if doc_result is None and nlp_result is None:
    st.info(
        "👆 Select an input mode above and press the **Run** button to see results here. "
        "Try the **Sample** tab for a quick demo."
    )
    st.stop()

# --- Error display ---
if doc_result and doc_result.error:
    st.markdown(
        f'<div class="error-box">❌ <strong>Error:</strong> {doc_result.error}</div>',
        unsafe_allow_html=True,
    )
    st.stop()

if nlp_result and nlp_result.error and not nlp_result.entities:
    st.markdown(
        f'<div class="error-box">⚠️ <strong>NLP Warning:</strong> {nlp_result.error}</div>',
        unsafe_allow_html=True,
    )

# --- Results tabs ---
result_tabs = st.tabs([
    "🔤 NLP Overview",
    "🏷️ Entities",
    "📖 Extracted Text",
    "📊 Tables",
    "📝 Markdown",
    "📦 JSON",
])

# ===========================
# Tab 1: NLP Overview
# ===========================
with result_tabs[0]:
    if nlp_result:
        st.subheader("NLP Summary")
        summary = nlp_result.to_summary()

        # Metric cards — show all annotation layers
        col1, col2, col3, col4, col5, col6, col7, col8 = st.columns(8)
        with col1:
            flag = "🌐"
            lang_label = nlp_result.language.upper() if nlp_result.language != "unknown" else "?"
            conf_label = f"({nlp_result.language_confidence:.0%})" if nlp_result.language_confidence > 0 else ""
            st.metric(f"{flag} Language", f"{lang_label} {conf_label}".strip())
        with col2:
            st.metric("📝 Sentences", summary["sentence_count"])
        with col3:
            st.metric("🏷️ Terms", summary["term_count"])
        with col4:
            st.metric("💬 Expressions", summary["expression_count"])
        with col5:
            st.metric("🔢 Numeric", summary["numeric_value_count"])
        with col6:
            st.metric("🔤 Abbreviations", summary["abbreviation_count"])
        with col7:
            st.metric("🔷 Verbs", summary["verb_count"])
        with col8:
            st.metric("👤 Names", summary["name_count"])

        st.divider()

        # Entity type distribution chart
        if nlp_result.entities:
            type_counts = {}
            for ent in nlp_result.entities:
                if ent.entity_type in enabled_types:
                    type_counts[ent.entity_type] = type_counts.get(ent.entity_type, 0) + 1

            if type_counts:
                chart_df = pd.DataFrame(
                    {"Entity Type": list(type_counts.keys()), "Count": list(type_counts.values())}
                )
                st.bar_chart(chart_df.set_index("Entity Type"))
        else:
            st.info("No entities extracted. Check that docling-nlp is installed correctly.")

        # Document metadata (if available)
        if doc_result and doc_result.metadata:
            st.subheader("Document Metadata")
            meta_df = pd.DataFrame([doc_result.metadata])
            st.dataframe(meta_df, use_container_width=True)
    else:
        st.info("NLP results not available.")

# ===========================
# Tab 2: Entity Details
# ===========================
with result_tabs[1]:
    if nlp_result and nlp_result.entities:
        st.subheader("Extracted Entities")

        # Entity legend — saturated colours + forced text colour for dark-theme readability
        _LEGEND_STYLE = (
            "display:inline-block; margin:2px 6px 4px 0; padding:3px 10px; "
            "border-radius:5px; font-size:0.82rem; font-weight:700; "
            "letter-spacing:0.02em;"
        )
        st.markdown(
            '<div style="line-height:2.2;">'
            f'<span style="{_LEGEND_STYLE} background:#22c55e; color:#052e16;">term</span>'
            f'<span style="{_LEGEND_STYLE} background:#3b82f6; color:#eff6ff;">sentence</span>'
            f'<span style="{_LEGEND_STYLE} background:#eab308; color:#1c1917;">expression</span>'
            f'<span style="{_LEGEND_STYLE} background:#ef4444; color:#fff1f2;">numval</span>'
            f'<span style="{_LEGEND_STYLE} background:#6b7280; color:#f9fafb;">parenthesis</span>'
            f'<span style="{_LEGEND_STYLE} background:#f97316; color:#1c1917;">abbreviation</span>'
            f'<span style="{_LEGEND_STYLE} background:#a855f7; color:#faf5ff;">verb</span>'
            f'<span style="{_LEGEND_STYLE} background:#06b6d4; color:#083344;">name</span>'
            '</div><br>',
            unsafe_allow_html=True,
        )

        # Highlighted text view
        # FIX: use plain_text (= cleaned text that NLP actually saw) so offsets align.
        # FIX: removed 3000-char hard cap — now paginates in chunks of 4000 chars.
        if highlight_entities and doc_result:
            # plain_text is the cleaned version; offsets from NLP match this text
            source_text = doc_result.plain_text or doc_result.markdown
            if source_text:
                nlp_proc = get_nlp_processor()
                filtered_ents = [e for e in nlp_result.entities if e.entity_type in enabled_types]

                PAGE_SIZE = 4000
                total_pages = max(1, (len(source_text) + PAGE_SIZE - 1) // PAGE_SIZE)
                if total_pages > 1:
                    page_num = st.number_input(
                        f"Page (1–{total_pages})", min_value=1, max_value=total_pages,
                        value=1, step=1, key="highlight_page"
                    )
                else:
                    page_num = 1

                page_start = (page_num - 1) * PAGE_SIZE
                page_end = page_start + PAGE_SIZE
                page_text = source_text[page_start:page_end]

                # Filter entities that fall within this page's char range
                page_ents = [
                    e for e in filtered_ents
                    if e.char_end > page_start and e.char_start < page_end
                ]
                # Shift entity offsets to be relative to page_start
                from src.nlp_processor import NLPEntity
                shifted_ents = [
                    NLPEntity(
                        entity_type=e.entity_type,
                        subtype=e.subtype,
                        text=e.text,
                        char_start=e.char_start - page_start,
                        char_end=e.char_end - page_start,
                    )
                    for e in page_ents
                ]
                highlighted = nlp_proc.render_highlighted_text(page_text, shifted_ents)
                st.markdown(
                    f'<div class="result-box" style="font-size:0.9rem; line-height:1.7">'
                    f'{highlighted}</div>',
                    unsafe_allow_html=True,
                )
                if total_pages > 1:
                    st.caption(
                        f"Page {page_num}/{total_pages} "
                        f"(chars {page_start}–{min(page_end, len(source_text))} "
                        f"of {len(source_text)}) — use the page control above to navigate"
                    )

        st.subheader("Entity Table")
        rows = []
        for ent in nlp_result.entities:
            if ent.entity_type in enabled_types:
                rows.append({
                    "Type": ent.entity_type,
                    "Subtype": ent.subtype,
                    "Text": ent.text[:120],
                    "Start": ent.char_start,
                    "End": ent.char_end,
                })
        if rows:
            ent_df = pd.DataFrame(rows)
            st.dataframe(
                ent_df,
                use_container_width=True,
                column_config={
                    "Type": st.column_config.TextColumn("Type", width="small"),
                    "Subtype": st.column_config.TextColumn("Subtype", width="medium"),
                    "Text": st.column_config.TextColumn("Text", width="large"),
                },
            )
            # Download button
            csv = ent_df.to_csv(index=False)
            st.download_button(
                "⬇️ Download entities CSV",
                csv,
                "entities.csv",
                "text/csv",
            )
        else:
            st.info("No entities match the current filter (check sidebar).")

    # Chunk-level breakdown (for document processing)
    chunk_results = st.session_state.get("nlp_results_chunks", [])
    if chunk_results:
        with st.expander(f"📋 Chunk-level NLP breakdown ({len(chunk_results)} chunks)"):
            for idx, cr in enumerate(chunk_results):
                if cr.entities:
                    st.markdown(f"**Chunk {idx+1}** — `{cr.language}` ({len(cr.entities)} entities)")
                    chunk_rows = [{"Type": e.entity_type, "Text": e.text[:80]}
                                  for e in cr.entities if e.entity_type in enabled_types]
                    if chunk_rows:
                        st.dataframe(pd.DataFrame(chunk_rows), use_container_width=True)

# ===========================
# Tab 3: Extracted Text
# ===========================
with result_tabs[2]:
    if doc_result:
        st.subheader("Plain Text")
        text_to_show = doc_result.plain_text or "(No plain text extracted)"
        st.text_area(
            "Extracted text",
            value=text_to_show,
            height=400,
            label_visibility="collapsed",
        )
        st.download_button(
            "⬇️ Download as .txt",
            text_to_show,
            "extracted_text.txt",
            "text/plain",
        )

# ===========================
# Tab 4: Tables
# ===========================
with result_tabs[3]:
    if doc_result and doc_result.tables:
        st.subheader(f"Extracted Tables ({len(doc_result.tables)})")
        for idx, df in enumerate(doc_result.tables):
            st.markdown(f"**Table {idx + 1}**")
            st.dataframe(df, use_container_width=True)
            csv = df.to_csv(index=False)
            st.download_button(
                f"⬇️ Download Table {idx+1} as CSV",
                csv,
                f"table_{idx+1}.csv",
                "text/csv",
                key=f"dl_table_{idx}",
            )
    else:
        st.info(
            "No tables extracted. Tables are available when processing documents "
            "with tabular content (PDF with tables, DOCX, XLSX, HTML, etc.)."
        )

# ===========================
# Tab 5: Markdown
# ===========================
with result_tabs[4]:
    if doc_result and doc_result.markdown:
        st.subheader("Markdown Export")
        col_md_left, col_md_right = st.columns(2)
        with col_md_left:
            st.caption("📄 Raw Markdown")
            st.code(doc_result.markdown[:5000], language="markdown")
        with col_md_right:
            st.caption("🖥️ Rendered")
            st.markdown(doc_result.markdown[:5000])
        st.download_button(
            "⬇️ Download as .md",
            doc_result.markdown,
            "document.md",
            "text/markdown",
        )
    else:
        st.info("Markdown output not available.")

# ===========================
# Tab 6: JSON
# ===========================
with result_tabs[5]:
    if show_raw_json:
        col_j1, col_j2 = st.columns(2)

        with col_j1:
            st.subheader("Document JSON")
            if doc_result and doc_result.doc_json:
                st.json(doc_result.doc_json, expanded=False)
                st.download_button(
                    "⬇️ Download document.json",
                    json.dumps(doc_result.doc_json, indent=2, ensure_ascii=False),
                    "document.json",
                    "application/json",
                )

        with col_j2:
            st.subheader("NLP Result JSON")
            if nlp_result:
                nlp_json = {
                    "summary": nlp_result.to_summary(),
                    "properties": nlp_result.raw_properties,
                    "instances": nlp_result.raw_instances[:100],  # cap to 100 rows
                }
                st.json(nlp_json, expanded=False)
                st.download_button(
                    "⬇️ Download nlp_result.json",
                    json.dumps(nlp_json, indent=2, ensure_ascii=False),
                    "nlp_result.json",
                    "application/json",
                )
    else:
        st.info("Enable **'Show raw JSON output'** in the sidebar to see the full JSON representation.")


# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------
st.divider()
st.markdown(
    '<div style="text-align:center; color:#9ca3af; font-size:0.82rem; padding:0.5rem 0;">'
    '🐍 Python layer: <strong>docling</strong> &nbsp;|&nbsp; '
    '⚙️ C++ NLP core: <strong>docling-nlp</strong> (pybind11) &nbsp;|&nbsp; '
    'License: MIT &nbsp;|&nbsp; '
    '<a href="https://github.com/docling-project/docling-nlp" style="color:#6b7280">docling-nlp on GitHub</a>'
    '</div>',
    unsafe_allow_html=True,
)
