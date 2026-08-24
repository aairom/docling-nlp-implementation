# Docling NLP Demo

> **Document parsing + C++ NLP entity extraction — fully local, no cloud dependencies.**

[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![docling](https://img.shields.io/badge/docling-latest-green)](https://github.com/docling-project/docling)
[![docling-nlp](https://img.shields.io/badge/docling--nlp-C%2B%2B%20core-orange)](https://github.com/docling-project/docling-nlp)
[![Streamlit](https://img.shields.io/badge/GUI-Streamlit-red)](https://streamlit.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![pybind11](https://img.shields.io/badge/C%2B%2B-pybind11-blue)](https://github.com/pybind/pybind11)

---

## What This Is

A fully functional demonstration application combining two IBM open-source libraries:

| Library | Role | Core Technology |
|---------|------|----------------|
| [**docling**](https://github.com/docling-project/docling) | Parse PDFs, DOCX, HTML, images, and 20+ formats | Python + ONNX models |
| [**docling-nlp**](https://github.com/docling-project/docling-nlp) | NLP entity/relation extraction | **C++ core via pybind11** |

The application provides a **Streamlit GUI** where you can:
- Input raw text, upload documents, or provide URLs
- See extracted entities highlighted in colour
- View language detection, terms, sentences, numeric values
- Preview Markdown-exported document content
- Inspect extracted tables as DataFrames
- Download results (CSV, JSON, Markdown, TXT)

---

## Architecture

```mermaid
flowchart LR
    USER["👤 User"] --> GUI

    subgraph GUI["🖥️ Streamlit GUI\napp.py"]
        IN["Input Panel\n(text/file/URL/sample)"]
        OUT["Results Panel\n(NLP/Entities/Tables/Markdown/JSON)"]
    end

    IN --> DP
    IN --> NLP

    subgraph PROC["src/ — Processing Layers"]
        DP["DoclingProcessor\n🐍 Python\ndocling_processor.py"]
        NLP["NLPProcessor\n⚙️ C++ via pybind11\nnlp_processor.py"]
        UTIL["Utils\nutils.py"]
    end

    DP --> DOCLING["docling\n(PyPI)"]
    NLP --> DOCLINGNLP["docling-nlp\n(PyPI — C++ core)"]
    PROC --> OUTPUT["📁 output/\n(timestamped results)"]
    PROC --> OUT
```

---

## C++ Integration — Why and How

### The C++ Component: `docling-nlp`

`docling-nlp` is **not** a pure Python library — it contains a compiled C++ NLP engine:

```
docling-nlp/
├── CMakeLists.txt            ← C++ build system
├── src/                      ← C++ source files
│   ├── nlp_engine.cpp        ← Core NLP logic (terms, sentences, etc.)
│   └── language_model.cpp    ← Language detection
└── docling_nlp/
    └── _bindings.so          ← pybind11-compiled shared library
```

Python calls `mdl.apply_on_text(text)`, which executes compiled C++ code.
This provides ~1.2M tokens/second processing speed on CPU.

### Why Not a Full C++ Frontend?

`docling` (the document parser) is Python-only — there are no C++ bindings or
equivalent C++ API for document parsing (PDF layout analysis, table detection,
multi-format support). Therefore:

- **C++ component used:** `docling-nlp` NLP core (via pybind11)
- **Python component used:** `docling` document parsing + Streamlit GUI
- **Architecture:** Python calls into C++ for all NLP operations

---

## Quick Start

```bash
# Setup (creates venv, installs dependencies)
./scripts/setup.sh

# Launch in detached mode (prints URL to console)
./scripts/start.sh

# Open: http://localhost:8501

# Stop gracefully
./scripts/stop.sh
```

### Manual Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
streamlit run app.py --server.port 8501
```

---

## Project Structure

```
docling-nlp-test/
├── app.py                    # Streamlit GUI entry point
├── requirements.txt          # Python dependencies
├── .env.example              # Environment variable template
├── .gitignore
│
├── src/
│   ├── docling_processor.py  # Python: Docling document parser
│   ├── nlp_processor.py      # C++ (pybind11): NLP entity extractor
│   └── utils.py              # Shared utilities (env, paths, flags)
│
├── tests/
│   ├── conftest.py
│   ├── test_utils.py
│   ├── test_docling_processor.py
│   └── test_nlp_processor.py
│
├── input/
│   ├── sample_text.txt       # AI/ML text sample
│   └── sample_document.md    # Markdown doc with tables
│
├── output/                   # Generated results (gitignored)
│
├── scripts/
│   ├── setup.sh              # Environment setup
│   ├── start.sh              # Launch app in detached mode
│   └── stop.sh               # Graceful shutdown
│
└── Docs/
    ├── Quickstart.md
    └── Architecture.md
```

---

## Features Demonstrated

| Feature | Implementation | Library |
|---------|---------------|---------|
| PDF / DOCX / HTML / image parsing | `DoclingProcessor.convert()` | `docling` (Python) |
| Markdown export | `doc.export_to_markdown()` | `docling` |
| Table extraction → pandas DataFrame | `tbl.export_to_dataframe()` | `docling` |
| Text chunking for NLP | `_build_chunks()` | Custom |
| Language detection | `mdl.apply_on_text()` → C++ | `docling-nlp` |
| Term extraction | `mdl.apply_on_text()` → C++ | `docling-nlp` |
| Sentence segmentation | `mdl.apply_on_text()` → C++ | `docling-nlp` |
| Expression detection | `mdl.apply_on_text()` → C++ | `docling-nlp` |
| Numeric value parsing | `mdl.apply_on_text()` → C++ | `docling-nlp` |
| Full-document NLP | `mdl.apply_on_doc(doc_json)` → C++ | `docling-nlp` |
| Colour-coded entity HTML | `render_highlighted_text()` | Custom |
| Timestamped output saves | `save_result()` | Custom |
| Recursive input file discovery | `list_input_files()` | Custom |

---

## Environment Variables

Copy `.env.example` to `.env` before running:

```bash
cp .env.example .env
```

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_PORT` | `8501` | Streamlit server port (not 5000 — AirDrop on macOS) |
| `OUTPUT_DIR` | `output` | Output results directory |
| `INPUT_DIR` | `input` | Input documents directory |
| `ENABLE_OCR` | `false` | Enable OCR for scanned PDFs (requires Tesseract) |
| `ENABLE_TABLE_EXTRACTION` | `true` | Enable Docling table detection |
| `FORCE_MODEL_DOWNLOAD` | `false` | Re-download C++ NLP model weights |
| `MAX_PAGES` | `0` | Limit pages per document (0 = no limit) |

---

## Running Tests

```bash
source venv/bin/activate
pytest tests/ -v
pytest tests/ -v --cov=src --cov-report=term-missing
```

Tests cover:
- Utility functions (env loading, file validation, path helpers)
- `DoclingProcessor` (text wrapping, chunking, save, error handling)
- `NLPProcessor` (result parsing, HTML rendering, graceful failures)

---

## Supported Input Formats

Via **docling**: PDF, DOCX, PPTX, XLSX, HTML, TXT, MD, PNG, JPG, TIFF, EPUB, ODP, ODS, ODT, and more.

---

## Workflow Diagram

```mermaid
sequenceDiagram
    actor U as User
    participant G as Streamlit GUI
    participant D as DoclingProcessor (Python)
    participant N as NLPProcessor (C++ via pybind11)
    participant O as output/

    U->>G: Input (text / file / URL)
    G->>D: convert() or convert_text()
    D-->>G: DoclingProcessingResult (markdown, tables, chunks)
    G->>N: process_text() or process_chunks()
    Note over N: C++ NLP core executes<br/>via pybind11 bindings
    N-->>G: NLPResult (language, entities, terms)
    G-->>U: Render all result tabs
    G->>O: save_result() → timestamped folder
```

---

## References

- [docling on GitHub](https://github.com/docling-project/docling)
- [docling-nlp on GitHub](https://github.com/docling-project/docling-nlp)
- [docling Documentation](https://docling-project.github.io/docling/)
- [Docling Technical Report (arXiv)](https://arxiv.org/abs/2408.09869)
- [pybind11](https://github.com/pybind/pybind11)

---

## License

**MIT License** — See [LICENSE](LICENSE) for full text.

Copyright (c) 2025 Docling NLP Demo Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
