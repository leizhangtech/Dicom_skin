# Dermoscopy DICOM Converter

Python converter for dermoscopic images and HIC metadata CSV files.

The current main entry point is `Derm_DICOM_Converter.py`. It converts source
images to DICOM while preserving the image data path and rebuilding metadata
with standard DICOM dermoscopy fields.

## Main Files

```text
Derm_DICOM_Converter.py             Main converter
dicom_metadata_viewer.py            DICOM metadata and image viewer
final_diagnosis_icd11_mapping.csv   final_diagnosis to ICD-11 mapping table
requirements.txt                    Python dependencies
run.bat                             Windows runner
run.sh                              Linux/macOS runner
open_vscode.bat                     Open this folder in VS Code
data/test_dicoms_ok/                Reference DICOM samples
docs/                               Local DICOM/HIC reference documents
```

## Install

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

Default input paths:

- Images: `data/dermatoscopic`
- Metadata CSV: `data/matedata.csv`
- Output: `output_derm_dicom`

```powershell
.\.venv\Scripts\python.exe Derm_DICOM_Converter.py
```

or:

```powershell
.\run.bat
```

Useful options:

```powershell
.\.venv\Scripts\python.exe Derm_DICOM_Converter.py `
  --input-dir data\dermatoscopic `
  --metadata-csv data\matedata.csv `
  --output-dir output_derm_dicom
```

Use the DICOM Supplement 212 dermoscopic SOP Class UID instead of the reference
sample's Secondary Capture SOP Class:

```powershell
.\.venv\Scripts\python.exe Derm_DICOM_Converter.py --dermoscopic-sop-class
```

## Metadata Mapping

The converter writes these key metadata structures:

- `(0008,0060) Modality = DMS`
- `(0008,2218) AnatomicRegionSequence`
- `(0020,0060) Laterality`
- `(0040,0555) AcquisitionContextSequence`
- `(0082,0010) AssessedAttributeValueSequence`
- `(0040,A043) ConceptNameCodeSequence` for final diagnosis ICD-11 code

`final_diagnosis` values are mapped through
`final_diagnosis_icd11_mapping.csv` and the matching dictionary in
`Derm_DICOM_Converter.py`.

## Validate

Compile check:

```powershell
.\.venv\Scripts\python.exe -m py_compile Derm_DICOM_Converter.py
```

Run the converter on local source data:

```powershell
.\.venv\Scripts\python.exe Derm_DICOM_Converter.py --output-dir output_derm_dicom_test --temp-dir temp_derm_dicom_test
```

Inspect a generated DICOM file:

```powershell
.\.venv\Scripts\python.exe dicom_metadata_viewer.py output_derm_dicom\AA0337.dcm
```

Export metadata JSON and a preview image:

```powershell
.\.venv\Scripts\python.exe dicom_metadata_viewer.py output_derm_dicom\AA0337.dcm `
  --json-out output_derm_dicom\AA0337_metadata.json `
  --save-image output_derm_dicom\AA0337_preview.png
```

This project is intended for research and data conversion workflows. Validate
the generated DICOM files against local clinical, legal, and institutional
requirements before clinical use.

## React DICOM Viewer

Install frontend dependencies:

```powershell
cd frontend
npm install
cd ..
```

Start the Python API on `127.0.0.1:8010`:

```powershell
.\.venv\Scripts\python.exe run_api.py
```

Start the React frontend in another terminal:

```powershell
cd frontend
npm run dev
```

Open:

```text
http://127.0.0.1:5173
```

The viewer supports selecting files from `output_derm_dicom` and uploading a
local `.dcm` file for one-off inspection.

Use the `Editor` tab to update metadata values for DICOM files selected from
`output_derm_dicom`. Uploaded files are read-only. Free-text edits are available
for top-level non-binary metadata tags. Final Diagnosis ICD-11, Anatomic Region,
and Laterality use controlled drop-down choices. Every edit shows a confirmation
prompt before the DICOM file is written.
