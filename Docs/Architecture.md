# Architecture — Docling NLP Demo

## High-Level Architecture

```mermaid
flowchart TD
    subgraph GUI["🖥️ Streamlit GUI Layer (app.py)"]
        direction LR
        INPUT["Input Panel\n─────────────\n• Raw Text\n• File Upload\n• URL / Path\n• Sample Loader"]
        OUTPUT["Output Panel\n─────────────\n• NLP Overview\n• Entity Table\n• Highlighted Text\n• Tables (DataFrames)\n• Markdown Export\n• JSON Export"]
    end

    subgraph PYTHON_LAYER["🐍 Python Processing Layer (src/)"]
        DOC_PROC["DoclingProcessor\n(docling_processor.py)\n─────────────\n• DocumentConverter\n• PDF/DOCX/HTML/img parsing\n• Markdown export\n• Table extraction\n• Text chunking\n• Metadata collection"]
        UTILS["Utils\n(utils.py)\n─────────────\n• env loading (.env)\n• Output dir management\n• Timestamped file saves\n• Recursive file listing\n• Feature flags"]
    end

    subgraph CPP_LAYER["⚙️ C++ NLP Layer — pybind11 (src/)"]
        NLP_PROC["NLPProcessor\n(nlp_processor.py)\n─────────────\n• Python pybind11 API\n  → C++ NLP core\n• Language detection\n• Term extraction\n• Sentence segmentation\n• Expression detection\n• Numeric value parsing\n• Highlighted HTML render"]
    end

    subgraph DOCLING_LIBS["📦 External Libraries"]
        DOCLING["docling\n(PyPI)\n─────────────\nPure Python\n• DocumentConverter\n• PdfPipelineOptions\n• DoclingDocument\n• ONNX models (layout/table)"]
        DOCLING_NLP["docling-nlp\n(PyPI)\n─────────────\nC++ + pybind11\n• load_pretrained_nlp_models()\n• init_nlp_model()\n• mdl.apply_on_text()\n• mdl.apply_on_doc()"]
    end

    subgraph FS["📁 File System"]
        INPUT_DIR["input/\n• sample_text.txt\n• sample_document.md\n• user uploads"]
        OUTPUT_DIR["output/\n• result_YYYYMMDD_HHMMSS/\n  ├── output.md\n  ├── output.txt\n  ├── output.json\n  ├── metadata.json\n  └── table_01.csv"]
    end

    INPUT --> DOC_PROC
    INPUT --> NLP_PROC
    DOC_PROC --> DOCLING
    NLP_PROC --> DOCLING_NLP
    DOC_PROC --> OUTPUT
    NLP_PROC --> OUTPUT
    UTILS --> DOC_PROC
    UTILS --> NLP_PROC
    UTILS --> OUTPUT_DIR
    INPUT_DIR --> INPUT
```

---

## Processing Workflow

```mermaid
sequenceDiagram
    actor User
    participant GUI as Streamlit GUI
    participant DP as DoclingProcessor
    participant NLP as NLPProcessor (C++)
    participant Disk as output/

    User->>GUI: Provides input (text / file / URL)
    GUI->>GUI: Detect input mode

    alt Raw text input
        GUI->>DP: convert_text(text)
        DP-->>GUI: DoclingProcessingResult (chunks, metadata)
        GUI->>NLP: process_text(text)
    else Document input
        GUI->>DP: convert(source)
        Note over DP: Docling parses PDF/DOCX/HTML<br/>ONNX layout + table models run
        DP-->>GUI: DoclingProcessingResult<br/>(markdown, tables, chunks)
        GUI->>NLP: process_chunks(chunks)
    end

    Note over NLP: C++ NLP core via pybind11<br/>load_pretrained_models()<br/>init_nlp_model()<br/>apply_on_text()

    NLP-->>GUI: NLPResult<br/>(language, entities, terms,<br/>sentences, expressions)

    GUI->>GUI: Render results in tabs
    GUI->>Disk: save_result() → timestamped output/

    GUI-->>User: Display NLP Overview, Entities,<br/>Markdown, Tables, JSON
```

---

## Component Responsibilities

### `app.py` — Streamlit GUI
- **Role:** User-facing interface. Handles all input/output rendering.
- **Framework:** Streamlit (open-source, Python-native per AGENTS.MD)
- **Port:** 8501 (never 5000 — reserved for AirDrop on macOS)
- **Dependencies:** Both `DoclingProcessor` and `NLPProcessor`

### `src/docling_processor.py` — Document Layer (Python)
- **Role:** Wraps `docling.DocumentConverter`
- **Inputs:** File paths, URLs (PDF, DOCX, PPTX, XLSX, HTML, images, …)
- **Outputs:** Markdown, plain text, structured JSON, pandas DataFrames (tables), metadata
- **Technology:** Pure Python (`docling` library, ONNX models for layout/table analysis)

### `src/nlp_processor.py` — NLP Layer (C++ via pybind11)
- **Role:** Wraps `docling-nlp`'s Python API to the compiled C++ NLP engine
- **C++ Integration:**
  - `docling-nlp` compiles a C++ NLP core using CMake
  - Python access is via `pybind11` bindings
  - This is the C++ component of the application
- **Features:** Language detection, term extraction, sentence segmentation,
  expression detection, numeric value parsing, HTML highlight rendering
- **Key calls:**
  - `load_pretrained_nlp_models()` — downloads C++ NLP model weights
  - `init_nlp_model()` — initialises the pybind11-wrapped C++ engine
  - `mdl.apply_on_text(text)` — runs the C++ NLP pipeline on text
  - `mdl.apply_on_doc(doc)` — runs C++ NLP on a full Docling document

### `src/utils.py` — Utilities
- **Role:** Shared helpers: env loading, path management, feature flags
- **AGENTS.MD compliance:** Recursive input file discovery, timestamped output dirs,
  no hardcoded values (reads from `.env`)

---

## C++ vs Python Decision

| Layer               | Language       | Reason                                               |
|---------------------|----------------|------------------------------------------------------|
| Document parsing    | Python         | `docling` is Python-native; no C++ bindings exist    |
| NLP core            | **C++**        | `docling-nlp` has a C++ core compiled via pybind11   |
| Python NLP API      | Python         | pybind11 wrapper to the C++ core                     |
| GUI                 | Python         | Streamlit (preferred per AGENTS.MD for Python apps)  |
| Build system (NLP)  | CMake + C++    | `docling-nlp` uses CMake for its C++ compilation     |

**C++ is present in this application** via `docling-nlp`: the NLP engine
(term extraction, language detection, sentence segmentation) is implemented
in C++ and exposed to Python through pybind11 bindings. Installing
`docling-nlp` from PyPI automatically includes the pre-compiled C++ binary.

---

## Directory Structure

```
docling-nlp-test/
├── app.py                    # 🖥️ Streamlit GUI entry point
├── requirements.txt          # Python dependencies
├── .env.example              # Environment variable template
├── .gitignore                # Git ignore rules
│
├── src/                      # Processing source modules
│   ├── __init__.py
│   ├── docling_processor.py  # 🐍 Python: Docling document parser
│   ├── nlp_processor.py      # ⚙️ C++ (pybind11): NLP entity extractor
│   └── utils.py              # Shared utilities
│
├── tests/                    # Unit tests (pytest)
│   ├── conftest.py
│   ├── test_utils.py
│   ├── test_docling_processor.py
│   └── test_nlp_processor.py
│
├── input/                    # Sample input documents
│   ├── sample_text.txt       # AI/ML text article
│   └── sample_document.md    # Markdown document with tables
│
├── output/                   # Generated results (gitignored content)
│
├── scripts/                  # Bash automation
│   ├── setup.sh              # Virtual env + dependency setup
│   ├── start.sh              # Launch app in detached mode
│   └── stop.sh               # Graceful shutdown
│
└── Docs/                     # Project documentation
    ├── Quickstart.md
    └── Architecture.md       # ← This file
```
