# 3D Slicer Private Tag Quick Start

3D Slicer may display `DERM1` private DICOM tags as unknown unless the private dictionary is registered in the Slicer Python environment.

## Quick Registration

1. Open 3D Slicer.
2. Open `View` > `Python Interactor`.
3. Run the project script:

```python
exec(open(r"C:\Users\Lei\Documents\Codex\Dicom_skin\register_for_slicer.py").read())
```

4. Reload or re-import the DICOM files.
5. Check the metadata panel again.

## Expected Result

Before registration, tags may appear as unknown private tags.

After registration, labels such as `Final Diagnosis`, `Diagnosis Source`, and `Lesion Number` should be visible where Slicer uses pydicom private dictionary names.

## Troubleshooting

If tags still appear as unknown:

- Fully restart 3D Slicer and run the script again.
- Re-import the DICOM files after running the script.
- Confirm Slicer has access to `pydicom`.
- Confirm the DICOM files contain the private creator `DERM1` at `(0009,0010)`.

For local verification outside Slicer, run:

```powershell
.\.venv\Scripts\python.exe show_dicom_with_names.py
```
