# 3D Slicer Private Tag Guide

This guide explains how to make 3D Slicer display readable names for the project's `DERM1` private DICOM tags.

## Background

The converter stores dermatology metadata in valid DICOM private tags:

- Private Creator: `DERM1`
- Creator tag: `(0009,0010)`
- Data tag range: `(0009,1010)` through `(0009,1070)`

3D Slicer can read the DICOM files, but it may show private tags as unknown unless the private tag dictionary is registered in Slicer's Python environment.

## Recommended Method

Run the included registration script in Slicer's Python Interactor:

```python
exec(open(r"C:\Users\Lei\Documents\Codex\Dicom_skin\register_for_slicer.py").read())
```

Then reload or re-import the DICOM files.

## Verification

Use the project viewer to confirm the tags independently of Slicer:

```powershell
.\.venv\Scripts\python.exe show_dicom_with_names.py
```

Expected private tag names include:

- Final Diagnosis
- Diagnosis Source
- Lesion Number
- Body Location
- Exact Location
- Laterality

## Persistent Configuration

For long-term use, consider packaging the private dictionary as a Slicer extension or adding the registration code to a local Slicer startup script. The project keeps the script-based method as the default because it is simple, explicit, and easy to verify.
