# Docling NLP Demo — Project Artifact Summary

## Project Overview

A fully functional demonstration application combining:
- **docling** (Python) — document parsing for 20+ formats (PDF, DOCX, HTML, images, …)
- **docling-nlp** (C++ core via pybind11) — NLP entity extraction (terms, language, sentences)

GUI: Streamlit | Port: 8501 | License: MIT | Follows: AGENTS.MD

---

## Files Produced

### Root
| File | Description |
|------|-------------|
| `app.py` | Main Streamlit GUI application (460 lines) |
| `requirements.txt` | Python dependencies |
| `.env.example` | Environment variable template |
| `.gitignore` | Git ignore rules (AGENTS.MD compliant) |
| `LICENSE` | MIT License |
| `README.md` | Full documentation with architecture + workflow diagrams |

### src/ — Processing Layers
| File | Layer | Description |
|------|-------|-------------|
| `src/__init__.py` | Package | Module init |
| `src/utils.py` | Shared | Env loading, output paths, file helpers, feature flags |
| `src/docling_processor.py` | Python | Docling document converter wrapper |
| `src/nlp_processor.py` | **C++ (pybind11)** | NLP entity extractor via docling-nlp |

### tests/
| File | Coverage |
|------|----------|
| `tests/conftest.py` | Shared fixtures |
| `tests/test_utils.py` | `src/utils.py` — 24 test cases |
| `tests/test_docling_processor.py` | `src/docling_processor.py` — 18 test cases |
| `tests/test_nlp_processor.py` | `src/nlp_processor.py` — 22 test cases |

### input/ — Sample Files
| File | Content |
|------|---------|
| `input/sample_text.txt` | AI/ML technical article (English) |
| `input/sample_document.md` | Markdown doc with headings and tables |

### scripts/
| File | Description |
|------|-------------|
| `scripts/setup.sh` | Create venv, install deps, copy .env |
| `scripts/start.sh` | Launch app in detached mode, print URL |
| `scripts/stop.sh` | Graceful SIGTERM shutdown |

### Docs/
| File | Description |
|------|-------------|
| `Docs/Quickstart.md` | Step-by-step setup and usage guide |
| `Docs/Architecture.md` | Mermaid architecture + sequence diagrams |

---

## AGENTS.MD Compliance Checklist

| Rule | Status |
|------|--------|
| Docs in `Docs/` folder | ✅ |
| Scripts in `scripts/` | ✅ |
| Scripts have execute rights | ✅ (`chmod +x`) |
| Input folder with sample files | ✅ |
| Output folder (gitignored content) | ✅ |
| Timestamped output writes | ✅ |
| README with architecture + workflow Mermaid | ✅ |
| `Architecture.md` with Mermaid flow | ✅ |
| `Quickstart.md` in Docs/ | ✅ |
| MIT License in README | ✅ |
| `.gitignore` with all required rules | ✅ |
| `.gitignore` ignores `*.onnx`, `*.so`, `*.zip`, etc. | ✅ |
| `.gitignore` ignores `_*` folders | ✅ |
| `.gitignore` ignores `.playwright-mcp` | ✅ |
| No hardcoded secrets/configs | ✅ (.env.example) |
| `.env.example` provided | ✅ |
| Virtual environment instructions | ✅ (setup.sh) |
| Launch script (detached, prints URL) | ✅ (start.sh) |
| Shutdown script | ✅ (stop.sh) |
| No port 5000 (macOS AirDrop) | ✅ (uses 8501) |
| Python GUI → Streamlit | ✅ |
| Unit tests | ✅ (64 test cases across 3 files) |
| Code well-commented | ✅ |
| Input files processed recursively | ✅ (`list_input_files()`) |
| Output folder and content separated in gitignore | ✅ |
| C++ implementation documented | ✅ (docling-nlp C++ core) |
| Artifacts in `.bob/artifacts/` | ✅ (this file) |

---

## C++ vs Python Decision

docling-nlp has a genuine C++ NLP core compiled via pybind11:
- C++ source: `src/` directory in the docling-nlp repo (CMake build)
- Python access: via pybind11 bindings (`docling_nlp._bindings.so`)
- Calls: `load_pretrained_nlp_models()`, `init_nlp_model()`, `mdl.apply_on_text()`
- The demo's `NLPProcessor` class directly wraps these pybind11 C++ calls

The docling document parser has no C++ equivalent, so a full C++ frontend was
not feasible — but the NLP component IS C++ at its core.

---

Generated: 2025
