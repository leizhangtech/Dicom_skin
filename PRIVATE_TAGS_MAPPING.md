# DICOM Private Tag Mapping

This document describes the private DICOM tags used to store dermatoscopy-specific metadata.

## Private Creator

- Creator name: `DERM1`
- Creator tag: `(0009,0010)`
- Data tag range: `(0009,1010)` through `(0009,1070)`

## Mapping

| Low byte | DICOM tag | VR | Field name |
| --- | --- | --- | --- |
| `0x10` | `(0009,1010)` | LO | Final Diagnosis |
| `0x11` | `(0009,1011)` | LO | Diagnosis Source |
| `0x12` | `(0009,1012)` | IS | Lesion Number |
| `0x13` | `(0009,1013)` | LO | Body Location |
| `0x14` | `(0009,1014)` | LO | Exact Location |
| `0x15` | `(0009,1015)` | LO | Laterality |
| `0x20` | `(0009,1020)` | LO | Ethnic Group |
| `0x21` | `(0009,1021)` | LO | Occupation |
| `0x22` | `(0009,1022)` | LO | Skin Type |
| `0x30` | `(0009,1030)` | LO | History of Melanoma |
| `0x31` | `(0009,1031)` | IS | Melanoma Count |
| `0x32` | `(0009,1032)` | LO | Family History of Melanoma |
| `0x33` | `(0009,1033)` | LO | History of Non-Melanoma Skin Cancer |
| `0x34` | `(0009,1034)` | IS | Non-Melanoma Count |
| `0x40` | `(0009,1040)` | LO | Outdoor Hobbies |
| `0x41` | `(0009,1041)` | LO | Hot Climate Residence |
| `0x42` | `(0009,1042)` | LO | Sun Bed Use |
| `0x43` | `(0009,1043)` | LO | Childhood Sunburn |
| `0x44` | `(0009,1044)` | LO | Outdoor Work |
| `0x50` | `(0009,1050)` | LO | Lesion Color Change |
| `0x51` | `(0009,1051)` | LO | Lesion Shape Change |
| `0x52` | `(0009,1052)` | LO | Lesion Size Change |
| `0x53` | `(0009,1053)` | LO | Lesion Recent Change |
| `0x54` | `(0009,1054)` | LO | Lesion Duration |
| `0x55` | `(0009,1055)` | LO | Lesion Examination |
| `0x56` | `(0009,1056)` | LO | Lesion Symptoms |
| `0x57` | `(0009,1057)` | LO | Previous Treatment |
| `0x60` | `(0009,1060)` | LO | Consent for Clinical Photos |
| `0x61` | `(0009,1061)` | LO | Consent for Research |
| `0x62` | `(0009,1062)` | IS | Referral Lesion Count |
| `0x70` | `(0009,1070)` | LO | Immunosuppression |

## VR Notes

- `LO`: Long String.
- `IS`: Integer String. If the source CSV contains a non-integer value for one of these fields, the converter stores it as `LO` to avoid invalid DICOM values.

## Viewing Private Tags

Standard DICOM viewers may show private tags as unknown unless a private dictionary is configured. Use:

```powershell
.\.venv\Scripts\python.exe show_dicom_with_names.py
```

for a local readable view of the `DERM1` tags.
