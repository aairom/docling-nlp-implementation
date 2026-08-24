# Quickstart Guide — Docling NLP Demo

## Prerequisites

| Requirement       | Version    | Notes                          |
|-------------------|------------|--------------------------------|
| Python            | ≥ 3.10     | 3.11 recommended               |
| pip               | ≥ 23.0     | `pip install --upgrade pip`    |
| macOS / Linux     | Any        | Windows also supported         |
| Internet access   | First run  | To download NLP model weights  |

> **Note:** `docling` requires Python ≥ 3.10 (dropped 3.9 in v2.70.0).

---

## Quick Setup (Automated)

```bash
# 1. Clone or enter the project directory
cd docling-nlp-test

# 2. Run the automated setup script
./scripts/setup.sh

# 3. Launch the application (detached, prints URL)
./scripts/start.sh

# 4. Open browser at:
#    http://localhost:8501
```

---

## Manual Setup

```bash
# 1. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate          # macOS/Linux
# .\venv\Scripts\activate          # Windows

# 2. Install all dependencies
pip install -r requirements.txt

# 3. Copy environment template
cp .env.example .env
# Edit .env if needed (port, output dir, etc.)

# 4. Run the Streamlit GUI directly
streamlit run app.py --server.port 8501
```

---

## Using the Application

### Tab: 📝 Raw Text
1. Paste any text in the text area
2. Click **▶ Run NLP on Text**
3. Results appear immediately in the **Results** section below

### Tab: 📂 File Upload
1. Upload a PDF, DOCX, PPTX, HTML, TXT, MD, PNG, JPEG, EPUB, or similar file
2. Click **▶ Process Document**
3. Docling parses the document; then the C++ NLP engine annotates the text

### Tab: 🌐 URL / Path
1. Enter a URL (e.g. `https://arxiv.org/pdf/2408.09869`) or local file path
2. Click **▶ Fetch & Process**

### Tab: 🧪 Sample
1. Select a built-in text sample or a file from `input/`
2. Click **▶ Run Sample**

---

## Viewing Results

| Result Tab      | What it shows                                           |
|-----------------|----------------------------------------------------------|
| 🔤 NLP Overview  | Language, sentence/term/entity counts, distribution chart |
| 🏷️ Entities      | Colour-coded entity table + highlighted text view         |
| 📖 Extracted Text| Plain text extracted from the document                   |
| 📊 Tables        | Any tables detected in the document (as DataFrames)      |
| 📝 Markdown      | Docling Markdown export (raw + rendered)                 |
| 📦 JSON          | Full document JSON + NLP JSON (enable in sidebar)        |

---

## Sidebar Options

| Option                    | Description                                          |
|---------------------------|------------------------------------------------------|
| Show raw JSON output      | Enables the JSON tab                                 |
| Save results to output/   | Writes timestamped files to `output/`                |
| Highlight entities in text| Shows colour-coded spans in the Entities tab         |
| Entity Filter checkboxes  | Show/hide specific entity types                      |

---

## Sample Inputs

Two sample files are provided in `input/`:

| File                    | Description                                    |
|-------------------------|------------------------------------------------|
| `sample_text.txt`       | AI/ML technical article (English text)         |
| `sample_document.md`    | Project documentation with tables and headings |

---

## Running Tests

```bash
# Activate the virtual environment first
source venv/bin/activate

# Run all unit tests
pytest tests/ -v

# Run with coverage report
pytest tests/ -v --cov=src --cov-report=term-missing
```

---

## Stopping the Application

```bash
./scripts/stop.sh
```

---

## Troubleshooting

| Problem                              | Solution                                            |
|--------------------------------------|-----------------------------------------------------|
| `ModuleNotFoundError: docling`       | `pip install docling`                               |
| `ModuleNotFoundError: docling_nlp`   | `pip install docling-nlp`                           |
| NLP model download fails             | Check internet connection; set `FORCE_MODEL_DOWNLOAD=true` in `.env` |
| Port 8501 in use                     | Change `APP_PORT` in `.env` and restart             |
| OCR not working for scanned PDFs     | Set `ENABLE_OCR=true` in `.env` (requires Tesseract)|
| Streamlit shows blank output         | Check `.streamlit.log` for errors                   |
