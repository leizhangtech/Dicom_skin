#!/usr/bin/env python3
"""Smoke test for pydicom private tag dictionary registration."""

from pathlib import Path

import pydicom
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid

from private_dicom_dict import register_private_dictionary


def test_private_tag_creation() -> int:
    """Create, save, read, and verify a DERM1 private tag dataset."""
    register_private_dictionary()

    ds = Dataset()
    ds.file_meta = FileMetaDataset()
    ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds.file_meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.7"
    ds.file_meta.MediaStorageSOPInstanceUID = generate_uid()
    ds.SOPClassUID = ds.file_meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = ds.file_meta.MediaStorageSOPInstanceUID
    ds.PatientID = "TEST001"
    ds.Modality = "XC"
    ds.add_new((0x0009, 0x0010), "LO", "DERM1")
    ds.add_new((0x0009, 0x1010), "LO", "Benign Keratotic")
    ds.add_new((0x0009, 0x1011), "LO", "Triage")
    ds.add_new((0x0009, 0x1012), "IS", "2")

    test_dir = Path("data/test_dicom")
    test_dir.mkdir(parents=True, exist_ok=True)
    output_path = test_dir / "test_private.dcm"
    ds.save_as(output_path, enforce_file_format=True)

    read_ds = pydicom.dcmread(output_path)
    expected_names = {"Final Diagnosis", "Diagnosis Source", "Lesion Number"}
    found_names = {
        elem.name.strip("[]")
        for elem in read_ds
        if elem.tag.group == 0x0009 and elem.tag.element >= 0x1000
    }

    print("=" * 80)
    print("Private tag registration smoke test")
    print("=" * 80)
    for elem in read_ds:
        if elem.tag.group == 0x0009:
            print(f"  {elem.tag} - VR:{elem.VR} - Name:{elem.name.strip('[]')} - Value:{elem.value}")

    missing = sorted(expected_names - found_names)
    if missing:
        print(f"[FAIL] Missing private tag names: {', '.join(missing)}")
        return 1

    print("[OK] Private tag names are available after registration.")
    return 0


if __name__ == "__main__":
    raise SystemExit(test_private_tag_creation())
