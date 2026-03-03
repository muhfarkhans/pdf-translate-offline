"""FastAPI web application for offline PDF translation."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.background import BackgroundTask

from .main_pipeline import run_pipeline
from .utils import ensure_dirs, sanitize_filename

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TMP_DIR = PROJECT_ROOT / "tmp"
OUTPUT_DIR = PROJECT_ROOT / "output"

app = FastAPI(title="Offline PDF Translator", docs_url=None, redoc_url=None)

# Mount static files and templates
app.mount("/static", StaticFiles(directory=str(PROJECT_ROOT / "src" / "web" / "static")), name="static")
templates = Jinja2Templates(directory=str(PROJECT_ROOT / "src" / "web" / "templates"))

# In-memory job storage
_jobs: dict[str, dict] = {}


@app.on_event("startup")
def startup():
    ensure_dirs()


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/translate", response_class=HTMLResponse)
async def translate(
    request: Request,
    file: UploadFile = File(...),
    target_lang: str = Form("en"),
    dpi: int = Form(250),
    debug: bool = Form(False),
    model: str = Form("nllb"),
):
    # Validate file type
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return templates.TemplateResponse("index.html", {
            "request": request,
            "error": "Please upload a PDF file.",
        })

    # Validate target language
    if target_lang not in ("en", "id", "ja"):
        return templates.TemplateResponse("index.html", {
            "request": request,
            "error": "Invalid target language.",
        })

    job_id = str(uuid.uuid4())
    input_path = TMP_DIR / f"{job_id}.pdf"
    original_name = sanitize_filename(Path(file.filename).stem)
    output_filename = f"translated_{original_name}.pdf"
    output_path = OUTPUT_DIR / f"{job_id}.pdf"

    # Save uploaded file
    content = await file.read()
    input_path.write_bytes(content)

    try:
        result = run_pipeline(
            input_path=str(input_path),
            output_path=str(output_path),
            to_lang=target_lang,
            dpi=dpi,
            debug=debug,
            model_type=model,
        )
    except Exception as e:
        # Clean up tmp file on error
        input_path.unlink(missing_ok=True)
        return templates.TemplateResponse("index.html", {
            "request": request,
            "error": f"Translation failed: {e}",
        })
    finally:
        # Always clean up input file
        input_path.unlink(missing_ok=True)

    _jobs[job_id] = {
        "output_path": str(output_path),
        "output_filename": output_filename,
        "result": result,
    }

    return templates.TemplateResponse("result.html", {
        "request": request,
        "job_id": job_id,
        "result": result,
        "output_filename": output_filename,
    })


@app.get("/download/{job_id}")
async def download(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        return HTMLResponse("<h1>Job not found or already downloaded.</h1>", status_code=404)

    output_path = Path(job["output_path"])
    if not output_path.exists():
        return HTMLResponse("<h1>Output file not found.</h1>", status_code=404)

    filename = job["output_filename"]

    def cleanup():
        output_path.unlink(missing_ok=True)
        _jobs.pop(job_id, None)

    return FileResponse(
        path=str(output_path),
        filename=filename,
        media_type="application/pdf",
        background=BackgroundTask(cleanup),
    )


@app.get("/health")
async def health():
    return {"status": "ok"}
