from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from dicom_metadata_viewer import inspect_dicom_file


ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "output_derm_dicom"


app = FastAPI(title="Dermoscopy DICOM Viewer API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _safe_output_dicom_path(filename: str) -> Path:
    if not filename.lower().endswith(".dcm"):
        raise HTTPException(status_code=400, detail="Only .dcm files are supported.")
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Nested paths are not allowed.")

    path = (OUTPUT_DIR / filename).resolve()
    output_root = OUTPUT_DIR.resolve()
    if output_root not in path.parents:
        raise HTTPException(status_code=400, detail="Invalid DICOM path.")
    if not path.exists():
        raise HTTPException(status_code=404, detail="DICOM file not found.")
    return path


def _inspect(path: Path) -> Dict[str, Any]:
    try:
        return inspect_dicom_file(path)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not inspect DICOM: {exc}") from exc


@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/api/dicoms")
def list_dicoms() -> Dict[str, List[Dict[str, Any]]]:
    OUTPUT_DIR.mkdir(exist_ok=True)
    files = []
    for path in sorted(OUTPUT_DIR.glob("*.dcm")):
        files.append(
            {
                "file_name": path.name,
                "size_bytes": path.stat().st_size,
                "modified_time": path.stat().st_mtime,
            }
        )
    return {"files": files}


@app.get("/api/dicoms/{filename}")
def inspect_output_dicom(filename: str) -> Dict[str, Any]:
    path = _safe_output_dicom_path(filename)
    return _inspect(path)


@app.post("/api/dicom/inspect")
async def inspect_uploaded_dicom(file: UploadFile = File(...)) -> JSONResponse:
    filename = file.filename or "uploaded.dcm"
    if not filename.lower().endswith(".dcm"):
        raise HTTPException(status_code=400, detail="Only .dcm uploads are supported.")

    suffix = Path(filename).suffix or ".dcm"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp_path = Path(tmp.name)
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            tmp.write(chunk)

    try:
        result = _inspect(tmp_path)
        result["file_name"] = filename
        return JSONResponse(result)
    finally:
        tmp_path.unlink(missing_ok=True)
