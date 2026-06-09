# DICOM Metadata Validation Notes

## Validation Goal

Confirm that generated DICOM files store standard metadata and `DERM1` private metadata correctly.

## Expected Structure

- Private Creator: `DERM1`
- Private Creator tag: `(0009,0010)`
- Private data tags: `(0009,1010)` through `(0009,1070)`
- Private fields defined in code: 31

## Why 3D Slicer May Show Unknown Tags

This is expected for private DICOM tags. Private tags are valid DICOM fields, but third-party viewers do not know their names unless the viewer has a matching private dictionary or plugin configuration.

Unknown tag names in a viewer do not automatically mean the data is invalid. Confirm the actual stored values with:

```powershell
.\.venv\Scripts\python.exe show_dicom_with_names.py
```

or:

```powershell
.\.venv\Scripts\python.exe dicom_metadata_viewer.py output\AA0337.dcm
```

## Recommended Checks

1. Run `dicom_converter.py`.
2. Run `verify_rgb.py` against one or more generated DICOM files.
3. Run `show_dicom_with_names.py` and confirm that private tags have readable `DERM1` names.
4. Open a generated DICOM in the intended external viewer and confirm image display.

## Clinical Use Note

Generated files should be validated against local clinical, legal, and institutional requirements before clinical use.
