# claude.md — Offline PDF Translator (EN/ID/JA) + Local Web UI (Upload & Download)

## Goal

Build a **privacy-first, fully-offline** PDF translation tool for **English (en)**, **Indonesian (id)**, and **Japanese (ja)** that runs on a **laptop**, with a **simple local web UI** so user can **upload PDF → choose target language → download translated PDF**.

MVP translation approach: **Background page image + translated text overlay**
This keeps the output visually close to input because the original page is rendered as a background and translated text is drawn on top within detected text boxes.

## Privacy Constraints (Hard Requirements)

* No document contents sent to third parties.
* No cloud APIs.
* After one-time model download, translation runs **offline**:

  * `HF_HUB_OFFLINE=1`
  * `TRANSFORMERS_OFFLINE=1`
* Local-only web UI bound to `127.0.0.1` (not exposed to LAN by default).
* Temp files stored locally and deleted after job finishes.
* Disable verbose logging of text content.

---

## MVP Features

### 1) Local Web UI

* Upload PDF
* Choose target language: `en | id | ja`
* Optional:

  * DPI (default 250)
  * Debug (draw bounding boxes)
* Click “Translate”
* Download result: `translated_<original>.pdf`

### 2) Text-Based PDF Translation

* Extract text blocks and bounding boxes via PyMuPDF.
* Translate per block using offline NMT.
* Rebuild output PDF with background+overlay using ReportLab.

### 3) Scan PDF Handling (MVP behavior)

* Detect near-empty extracted text.
* Show UI message: “PDF appears to be scanned; OCR not enabled in MVP.”
  (Implement OCR as a next iteration, not required for MVP.)

---

## Tech Stack (Recommended)

* Backend Web: **FastAPI**
* Templates: **Jinja2** (simple HTML)
* Upload handling: FastAPI `UploadFile`
* Translation: `transformers` + `torch` + `sentencepiece`
* PDF parsing/rendering: `pymupdf` + `reportlab`
* Progress: optional simple status polling endpoint

---

## Repo Layout

```text
pdf-translate-offline/
  claude.md
  README.md
  requirements.txt
  scripts/
    download_model.py
  src/
    app.py                # FastAPI entry
    web/
      templates/
        index.html
        result.html
      static/
        styles.css
    main_pipeline.py      # glue: extract -> translate -> render
    pdf_extract.py
    translate.py
    pdf_render.py
    glossary.py
    utils.py
  assets/
    fonts/
      NotoSans-Regular.ttf
      NotoSansJP-Regular.ttf
  tmp/                    # runtime temp (gitignored)
  output/                 # generated files (gitignored)
```

---

## Web UI Behavior

### Endpoints

* `GET /`
  Shows upload form.
* `POST /translate`
  Receives file + options, runs pipeline, returns result page with download link.
* `GET /download/{job_id}`
  Returns output PDF as attachment.
* `GET /health`
  Simple OK check.

### UI Form Fields

* File input: PDF only
* Target language dropdown: EN / ID / JA
* Advanced:

  * DPI number (default 250)
  * Debug checkbox (draw bbox rectangles)
  * Glossary upload optional (CSV)
* Submit button: “Translate”

### Job Handling (MVP)

* MVP can run translation synchronously (simple).
* If needed (slow models), upgrade to background jobs:

  * store status in memory dict `jobs[job_id] = {state, progress, output_path}`
  * polling endpoint `GET /status/{job_id}`

Default for MVP: synchronous for simplicity.

---

## CLI Spec (Keep CLI for Power Users)

```bash
python -m src.main_pipeline --in input.pdf --out output.pdf --to ja --dpi 250
```

The Web UI should call the same pipeline module so logic is shared.

---

## Dependencies (requirements.txt)

* fastapi
* uvicorn[standard]
* jinja2
* python-multipart
* pymupdf
* reportlab
* transformers
* torch
* sentencepiece
* protobuf
* tqdm

---

## Offline / No-Network Enforcement

### Runtime defaults

In `src/app.py` and `src/main_pipeline.py` set:

* `os.environ["HF_HUB_OFFLINE"]="1"`
* `os.environ["TRANSFORMERS_OFFLINE"]="1"`

### One-time model download

A script `scripts/download_model.py` that:

* downloads selected model into local cache while internet is available.
* after that, runs should work offline.

---

## Translation Model Choice (MVP)

Start with one of these:

1. **NLLB-200 distilled** (better multilingual; heavier)
2. **MarianMT/OPUS-MT** fallback (lighter)

MVP recommendation:

* Implement translator class with two modes:

  * `--model nllb` default
  * `--model marian` fallback

Add simple caching of repeated strings.

---

## Implementation Tasks (Claude Code Checklist)

### Task 1 — Bootstrap + README

* Create project structure.
* Add `.gitignore` for `tmp/`, `output/`, `__pycache__/`, HF cache etc.
* README includes:

  * install steps
  * model download step
  * run web UI: `uvicorn src.app:app --reload`
  * open browser: `http://127.0.0.1:8000`

### Task 2 — PDF Block Extraction (`pdf_extract.py`)

Implement:

* `extract_blocks(pdf_path) -> List[PageBlocks]`
  Where each page includes:
* `width, height`
* `blocks: [{bbox:(x0,y0,x1,y1), text:str}]`

Filter:

* skip empty blocks
* normalize whitespace
* keep reading order (top-to-bottom, left-to-right)

Add helper:

* `is_scan_pdf(page_blocks) -> bool` based on text length thresholds.

### Task 3 — Translator (`translate.py`)

Implement:

* `Translator(target_lang, source_lang="auto", model="nllb")`
* `translate_texts(texts: list[str]) -> list[str]`
  Requirements:
* batch translate
* cache by exact string
* refuse to run if offline env is set and model missing

### Task 4 — PDF Rendering (`pdf_render.py`)

Implement:

* `render_translated_pdf(input_pdf, output_pdf, page_blocks, translations_by_page, dpi, fonts, debug=False)`
  Steps per page:

1. Render original page to image (PNG in memory) via PyMuPDF.
2. Create ReportLab canvas with exact page size.
3. Draw background image full-page.
4. For each block:

   * wrap translated text to bbox width
   * auto-shrink font size to fit bbox height
   * draw text with padding inside bbox
5. Debug mode: draw bbox rectangles.

Fonts:

* Latin: `NotoSans-Regular.ttf`
* Japanese: `NotoSansJP-Regular.ttf`

### Task 5 — Shared Pipeline (`main_pipeline.py`)

Implement:

* `run_pipeline(input_path, output_path, to_lang, dpi, debug, glossary_path=None) -> dict`
  Returns summary:
* pages processed
* blocks processed
* scan_pdf_detected boolean

### Task 6 — Web App (`app.py`)

Implement FastAPI app:

* Mount static: `/static`
* Templates: `index.html`, `result.html`

Routes:

* `GET /` render upload page
* `POST /translate`

  * validate file is PDF
  * save upload to `tmp/{job_id}.pdf`
  * run pipeline
  * store output at `output/{job_id}.pdf`
  * render result page with download link
* `GET /download/{job_id}`

  * return FileResponse with correct filename
* cleanup:

  * after download OR after fixed time (MVP can cleanup immediately after serving download if safe)

Binding:

* Run uvicorn with `--host 127.0.0.1` by default.

### Task 7 — HTML Templates

`index.html`:

* Simple layout, instructions: “Local-only. No upload to internet.”
* File input + dropdown language + advanced options
* Submit button
* Show errors in a banner area

`result.html`:

* Success message + summary (pages, blocks)
* If scan detected: show warning about OCR not supported yet
* Download button

### Task 8 — Basic QA

* Run on 1–3 sample PDFs:

  * mostly text
  * multi-column if possible
* Confirm:

  * output PDF opens
  * looks close to input
  * fonts render Japanese properly
  * debug boxes align reasonably

---

## Acceptance Criteria (MVP)

* Runs fully offline after model download.
* Local web UI on `http://127.0.0.1:8000` supports upload and download.
* Output PDF visually matches input (background preserved).
* Translates detected text blocks to selected target language.
* Does not leak document text into logs.

---

## Run Instructions (README content to include)

1. Install deps:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

2. One-time model download (internet allowed):

```bash
python scripts/download_model.py --model nllb
```

3. Run Web UI (offline allowed):

```bash
uvicorn src.app:app --host 127.0.0.1 --port 8000
```

4. Open:

* `http://127.0.0.1:8000`

---

## Notes / Edge Cases

* Table-heavy PDFs: many tiny blocks → shrink font aggressively; allow truncation with “…” as last resort.
* Mixed scripts: if target is `ja`, default to JP font; else Latin font.
* Future enhancement:

  * OCR for scanned PDFs (PaddleOCR offline)
  * Better reading order for multi-column
  * Optional output “searchable” layer or hidden text

---

End of claude.md
