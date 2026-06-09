#!/usr/bin/env python3
"""
Verify if private tags in DICOM files have meaningful names
"""
import pydicom
from pathlib import Path
from private_dicom_dict import register_private_dictionary


def display_name(name: str) -> str:
    """Normalize pydicom private tag display names."""
    return name.strip("[]")


def verify_tag_names():
    """Verify DICOM file tag names"""
    output_dir = Path("output")
    register_private_dictionary()

    # Read first DICOM file
    dicom_files = sorted(output_dir.glob("*.dcm"))
    if not dicom_files:
        print("Error: No DICOM files found")
        return 1

    # Read first file
    first_file = dicom_files[0]
    print(f"="*80)
    print(f"Verifying file: {first_file.name}")
    print(f"="*80)

    ds = pydicom.dcmread(first_file)

    # Display all private tags
    print("\n[Private Tags List]")
    print(f"{'Tag':<20} {'VR':<6} {'Name':<40} {'Value'}")
    print("-"*80)

    private_tags = []
    for elem in ds:
        if elem.tag.group == 0x0009:  # Private block
            private_tags.append(elem)

    # Sort by tag number
    private_tags.sort(key=lambda e: e.tag.element)

    for elem in private_tags:
        tag_str = f"({elem.tag.group:04X},{elem.tag.element:04X})"
        value_str = str(elem.value)
        if len(value_str) > 30:
            value_str = value_str[:27] + "..."

        print(f"{tag_str:<20} {elem.VR:<6} {display_name(elem.name):<40} {value_str}")

    # Statistics
    print(f"\n[Statistics]")
    print(f"  Private Creator tags: {sum(1 for e in private_tags if e.name == 'Private Creator')}")
    print(f"  Data tags: {sum(1 for e in private_tags if e.name != 'Private Creator')}")
    print(f"  Meaningful names: {sum(1 for e in private_tags if e.name != 'Private Creator' and e.name != 'Private tag data')}")
    private_tag_data_count = sum(1 for e in private_tags if e.name == 'Private tag data')
    print(f"  'Private tag data': {private_tag_data_count}")

    # Check if expected names exist
    expected_names = [
        "Final Diagnosis",
        "Diagnosis Source",
        "Lesion Number",
        "Body Location",
        "Ethnic Group",
        "Occupation",
        "Skin Type",
        "History of Melanoma",
    ]

    found_names = [display_name(e.name) for e in private_tags if e.name != 'Private Creator']

    print(f"\n[Expected Field Names Check]")
    missing_names = []
    for expected in expected_names:
        if expected in found_names:
            print(f"  [OK] {expected}")
        else:
            print(f"  [FAIL] {expected} - Not found")
            missing_names.append(expected)

    return 1 if missing_names else 0

if __name__ == "__main__":
    raise SystemExit(verify_tag_names())
