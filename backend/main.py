from __future__ import annotations

import tempfile
import csv
import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import pydicom
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydicom.dataset import Dataset
from pydicom.sequence import Sequence

from dicom_metadata_viewer import inspect_dicom_file, read_dicom_relaxed


ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "output_derm_dicom"
ICD11_MAPPING_PATH = ROOT_DIR / "final_diagnosis_icd11_mapping.csv"
DIRECTORY_REGISTRY: Dict[str, Path] = {"default": OUTPUT_DIR.resolve()}


app = FastAPI(title="Dermoscopy DICOM Viewer API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


BINARY_OR_UNSAFE_VRS = {"OB", "OD", "OF", "OL", "OV", "OW", "SQ", "UN"}
PIXEL_DATA_TAG = (0x7FE0, 0x0010)

LATERALITY_OPTIONS = [
    {"label": "Right", "code": "R"},
    {"label": "Left", "code": "L"},
    {"label": "Both/Midline", "code": "B"},
    {"label": "Unpaired/Unknown", "code": "U"},
]

ANATOMIC_REGION_OPTIONS = [
    {"label": "Head", "code": "69536005", "scheme": "SCT", "meaning": "Head"},
    {"label": "Hand", "code": "85562004", "scheme": "SCT", "meaning": "Hand"},
    {"label": "Mouth", "code": "123851003", "scheme": "SCT", "meaning": "Mouth"},
    {
        "label": "Chest, Abdomen and Pelvis",
        "code": "416775004",
        "scheme": "SCT",
        "meaning": "Chest, Abdomen and Pelvis",
    },
    {"label": "Upper Limb", "code": "53120007", "scheme": "SCT", "meaning": "Upper Limb"},
    {"label": "Lower Limb", "code": "61685007", "scheme": "SCT", "meaning": "Lower Limb"},
]


def _code_item(code: str, scheme: str, meaning: str) -> Dataset:
    item = Dataset()
    item.CodeValue = code
    item.CodingSchemeDesignator = scheme
    item.CodeMeaning = meaning
    return item


def _load_diagnosis_options() -> List[Dict[str, str]]:
    options = []
    with ICD11_MAPPING_PATH.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            options.append(
                {
                    "label": row["source_final_diagnosis"],
                    "code": row["icd11_code"],
                    "scheme": row["coding_scheme"],
                    "meaning": row["icd11_title"],
                }
            )
    return options


def _parse_tag(tag: str) -> tuple[int, int]:
    match = re.fullmatch(r"\(([0-9A-Fa-f]{4}),([0-9A-Fa-f]{4})\)", tag.strip())
    if not match:
        raise HTTPException(status_code=400, detail="Tag must use format (gggg,eeee).")
    return int(match.group(1), 16), int(match.group(2), 16)


def _directory_id(path: Path) -> str:
    digest = hashlib.sha256(str(path.resolve()).encode("utf-8")).hexdigest()[:16]
    return f"dir_{digest}"


def _resolve_directory(directory_id: Optional[str] = None) -> Path:
    key = directory_id or "default"
    path = DIRECTORY_REGISTRY.get(key)
    if not path:
        raise HTTPException(status_code=404, detail="DICOM directory is not registered. Load the folder again.")
    return path


def _safe_dicom_path(filename: str, directory_id: Optional[str] = None) -> Path:
    if not filename.lower().endswith(".dcm"):
        raise HTTPException(status_code=400, detail="Only .dcm files are supported.")
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Nested paths are not allowed.")

    directory = _resolve_directory(directory_id)
    path = (directory / filename).resolve()
    if directory not in path.parents:
        raise HTTPException(status_code=400, detail="Invalid DICOM path.")
    if not path.exists():
        raise HTTPException(status_code=404, detail="DICOM file not found.")
    return path


def _inspect(path: Path) -> Dict[str, Any]:
    try:
        return inspect_dicom_file(path)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not inspect DICOM: {exc}") from exc


def _apply_text_edit(dataset: Dataset, tag: str, value: str) -> None:
    tag_tuple = _parse_tag(tag)
    if tag_tuple == PIXEL_DATA_TAG:
        raise HTTPException(status_code=400, detail="Pixel Data cannot be edited as text.")
    if tag_tuple not in dataset:
        raise HTTPException(status_code=404, detail=f"Tag {tag} was not found in the DICOM file.")
    element = dataset[tag_tuple]
    if element.VR in BINARY_OR_UNSAFE_VRS:
        raise HTTPException(status_code=400, detail=f"Tag {tag} with VR {element.VR} cannot be edited as text.")
    if len(value) > 256:
        raise HTTPException(status_code=400, detail="Text value is too long.")
    element.value = value


def _apply_choice_edit(dataset: Dataset, field: str, value: str) -> None:
    if field == "final_diagnosis":
        match = next((item for item in _load_diagnosis_options() if item["code"] == value), None)
        if not match:
            raise HTTPException(status_code=400, detail="Invalid final diagnosis option.")
        dataset.ConceptNameCodeSequence = Sequence(
            [_code_item(match["code"], match["scheme"], match["meaning"])]
        )
        return

    if field == "laterality":
        if value not in {item["code"] for item in LATERALITY_OPTIONS}:
            raise HTTPException(status_code=400, detail="Invalid laterality option.")
        dataset.Laterality = value
        return

    if field == "anatomic_region":
        match = next((item for item in ANATOMIC_REGION_OPTIONS if item["code"] == value), None)
        if not match:
            raise HTTPException(status_code=400, detail="Invalid anatomic region option.")
        dataset.AnatomicRegionSequence = Sequence(
            [_code_item(match["code"], match["scheme"], match["meaning"])]
        )
        return

    raise HTTPException(status_code=400, detail=f"Unsupported choice field: {field}")


@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/api/dicoms")
def list_dicoms(directory_id: Optional[str] = None) -> Dict[str, Any]:
    directory = _resolve_directory(directory_id)
    directory.mkdir(exist_ok=True)
    files = []
    for path in sorted(p for p in directory.iterdir() if p.is_file() and p.suffix.lower() == ".dcm"):
        files.append(
            {
                "file_name": path.name,
                "size_bytes": path.stat().st_size,
                "modified_time": path.stat().st_mtime,
            }
        )
    return {
        "directory_id": directory_id or "default",
        "directory_path": str(directory),
        "files": files,
    }


@app.post("/api/dicoms/directory")
def register_dicom_directory(payload: Dict[str, Any]) -> Dict[str, Any]:
    raw_path = str(payload.get("path", "")).strip().strip('"')
    if not raw_path:
        raise HTTPException(status_code=400, detail="Folder path is required.")
    directory = Path(raw_path).expanduser().resolve()
    if not directory.exists() or not directory.is_dir():
        raise HTTPException(status_code=404, detail="Folder was not found.")

    directory_id = _directory_id(directory)
    DIRECTORY_REGISTRY[directory_id] = directory
    return list_dicoms(directory_id)


@app.get("/api/folders/pick-dicom-folder")
@app.get("/api/dicoms/pick-directory")
def pick_dicom_directory() -> Dict[str, Any]:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Folder picker is not available: {exc}") from exc

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        selected = filedialog.askdirectory(
            title="Select DICOM folder",
            initialdir=str(OUTPUT_DIR if OUTPUT_DIR.exists() else ROOT_DIR),
        )
    finally:
        root.destroy()

    if not selected:
        return list_dicoms("default")

    directory = Path(selected).resolve()
    directory_id = _directory_id(directory)
    DIRECTORY_REGISTRY[directory_id] = directory
    return list_dicoms(directory_id)


@app.get("/api/dicoms/{filename}")
def inspect_output_dicom(filename: str, directory_id: Optional[str] = None) -> Dict[str, Any]:
    path = _safe_dicom_path(filename, directory_id)
    return _inspect(path)


@app.get("/api/editor/options")
def editor_options() -> Dict[str, Any]:
    return {
        "text_editable_tags": {},
        "final_diagnosis": _load_diagnosis_options(),
        "laterality": LATERALITY_OPTIONS,
        "anatomic_region": ANATOMIC_REGION_OPTIONS,
    }


@app.patch("/api/dicoms/{filename}/metadata")
def update_dicom_metadata(filename: str, payload: Dict[str, Any], directory_id: Optional[str] = None) -> Dict[str, Any]:
    path = _safe_dicom_path(filename, directory_id)
    edit_type = payload.get("edit_type")
    value = str(payload.get("value", ""))

    dataset = read_dicom_relaxed(path)
    if edit_type == "text":
        _apply_text_edit(dataset, str(payload.get("tag", "")), value)
    elif edit_type == "choice":
        _apply_choice_edit(dataset, str(payload.get("field", "")), value)
    else:
        raise HTTPException(status_code=400, detail="edit_type must be text or choice.")

    try:
        pydicom.dcmwrite(path, dataset, write_like_original=False)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not write DICOM: {exc}") from exc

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
