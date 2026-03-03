# Offline PDF Translator (EN/ID/JA)

Privacy-first, fully-offline PDF translation tool. Translates between English, Indonesian, and Japanese using local NMT models. Includes a simple web UI for uploading and downloading translated PDFs.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Download Fonts

```bash
python scripts/download_model.py --fonts-only
```

## One-Time Model Download (internet required)

```bash
python scripts/download_model.py --model nllb
```

For the lighter fallback model:

```bash
python scripts/download_model.py --model marian
```

## Run Web UI (works offline)

```bash
uvicorn src.app:app --host 127.0.0.1 --port 8000
```

Open your browser to [http://127.0.0.1:8000](http://127.0.0.1:8000).

## CLI Usage

```bash
python -m src.main_pipeline --in input.pdf --out output.pdf --to ja --dpi 250
```

Options:
- `--to` — target language: `en`, `id`, or `ja`
- `--dpi` — render DPI (default 250)
- `--debug` — draw bounding boxes on output
- `--model` — `nllb` (default) or `marian`
- `--glossary` — path to glossary CSV

## Privacy

- All processing happens locally on your machine.
- No data is sent to any cloud service.
- The web UI binds to `127.0.0.1` only (not exposed to your network).
- Temporary files are cleaned up after each job.
