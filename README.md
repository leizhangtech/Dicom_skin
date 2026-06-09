# DICOM Converter for Dermatoscopic Images

A Python tool for converting dermatoscopic images into DICOM files with embedded clinical metadata. The project supports batch conversion, configurable metadata mapping, private DICOM tags for dermatology fields, and color verification for generated files.

## Features

- Batch conversion from image files to DICOM.
- Metadata extraction from CSV files.
- Configurable DICOM field mapping through `metadata_config.json`.
- JPEG/YBR output for smaller DICOM files, with optional uncompressed RGB output.
- Private DICOM tag registration under the `DERM1` private creator.
- Viewer and verification utilities for inspecting generated DICOM files.

## Project Layout

```text
Dicom_skin/
  config.py                    Main path and DICOM configuration
  dicom_converter.py           Batch image-to-DICOM converter
  dicom_viewer.py              DICOM image and metadata viewer
  dicom_metadata_viewer.py     Full metadata inspection tool
  private_dicom_dict.py        DERM1 private tag dictionary
  show_dicom_with_names.py     Private-tag-aware DICOM text viewer
  verify_rgb.py                Color image verification tool
  metadata_config.json         Metadata and compression settings
  requirements.txt             Python dependencies
  data/
    dermatoscopic/             Source images
    matedata.csv               Metadata CSV
  output/                      Generated DICOM files
```

The converter also supports the legacy layout where `dermatoscopic/` and `matedata.csv` are placed directly in the project root.

## Requirements

- Python 3.8 or newer
- `pydicom`
- `Pillow`
- `numpy`
- `matplotlib` for viewer scripts

Install dependencies:

```bash
pip install -r requirements.txt
```

On this workspace, the local virtual environment already contains the required packages:

```powershell
.\.venv\Scripts\python.exe dicom_converter.py
```

## Metadata CSV

The converter expects at least these columns:

```csv
study_id,patient_age,lesion_number,final_diagnosis,source_of_final_diagnosis
AA0337,80,2,"Benign Keratotic (SK, lentigo)",Triage
AA1010,80,1,AK,Consultation
AA3487,69,1,BCC,Biopsy
```

`study_id` must match the image file name in `data/dermatoscopic/`.

## Run Conversion

```powershell
.\.venv\Scripts\python.exe dicom_converter.py
```

or:

```bash
python dicom_converter.py
```

Generated files are written to `output/`. The extracted metadata preview is written to `output/extracted_metadata.json`.

## Verify Output

Verify color image data:

```powershell
.\.venv\Scripts\python.exe verify_rgb.py output\AA0337.dcm
```

View private tags with readable names:

```powershell
.\.venv\Scripts\python.exe show_dicom_with_names.py
```

Inspect all DICOM metadata:

```powershell
.\.venv\Scripts\python.exe dicom_metadata_viewer.py output\AA0337.dcm
```

## DICOM Details

- SOP Class UID: `1.2.840.10008.5.1.4.1.1.7` (Secondary Capture Image Storage)
- JPEG Transfer Syntax: `1.2.840.10008.1.2.4.50` (JPEG Baseline)
- Default Photometric Interpretation: `YBR_FULL_422`
- Modality: `XC` (External-camera Photography)
- Private Creator: `DERM1` at `(0009,0010)`
- Private data tags: `(0009,1010)` through `(0009,1070)`

## Notes

These DICOM files are intended for research, education, and archive workflows. Validate the generated output against local clinical, legal, and institutional requirements before clinical use.
