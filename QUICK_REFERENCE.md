# Quick Reference

## Common Commands

Run the converter:

```powershell
.\.venv\Scripts\python.exe dicom_converter.py
```

Verify color image data:

```powershell
.\.venv\Scripts\python.exe verify_rgb.py output\AA0337.dcm
```

Show readable private tag names:

```powershell
.\.venv\Scripts\python.exe show_dicom_with_names.py
```

Validate private tag names:

```powershell
.\.venv\Scripts\python.exe verify_tag_names.py
```

## Important Files

| Purpose | File |
| --- | --- |
| Converter | `dicom_converter.py` |
| Configuration | `config.py` |
| Metadata mapping | `metadata_config.json` |
| Private tag dictionary | `private_dicom_dict.py` |
| Color verification | `verify_rgb.py` |
| Full metadata viewer | `dicom_metadata_viewer.py` |
| Private-tag-aware viewer | `show_dicom_with_names.py` |

## Private Tag Structure

- Private Creator: `DERM1`
- Creator tag: `(0009,0010)`
- Data tag range: `(0009,1010)` through `(0009,1070)`
- Defined private fields: 31

## Result Interpretation

- `[OK]`: The checked field or file passed validation.
- `[WARN]`: The file is readable, but something should be reviewed.
- `[FAIL]`: The file or field failed validation.

Last updated: 2026-06-09
