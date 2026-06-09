#!/usr/bin/env python3
"""
Verify DICOM file metadata fields, especially whether private tags are correctly added
"""
import pydicom
from pathlib import Path
import json
from private_dicom_dict import register_private_dictionary


def display_name(name: str) -> str:
    """Normalize pydicom private tag display names."""
    return name.strip("[]")

def print_private_tags(dicom_file):
    """Print all private tags in DICOM file"""
    print(f"\n{'='*80}")
    print(f"Checking file: {dicom_file.name}")
    print(f"{'='*80}")

    ds = pydicom.dcmread(dicom_file)

    # Print standard DICOM fields
    print("\n[Standard DICOM Fields]")
    standard_fields = [
        'PatientID', 'PatientName', 'PatientAge', 'PatientSex',
        'StudyID', 'StudyDescription', 'SeriesDescription', 'Modality',
        'SOPInstanceUID', 'SOPClassUID'
    ]

    for field in standard_fields:
        if hasattr(ds, field):
            print(f"  {field:25s}: {getattr(ds, field)}")

    # Print all private tags
    print("\n[Private Tags]")
    private_tags_found = False

    # Iterate through all data elements
    for elem in ds:
        # Check if this is a private tag (tag group is odd)
        if elem.tag.group % 2 == 1:
            private_tags_found = True
            tag_info = f"  {elem.tag}  {display_name(elem.name):40s}: {elem.value}"
            print(tag_info)

    if not private_tags_found:
        print("  [WARN] No private tags found!")

    # Print image information
    print("\n[Image Information]")
    if hasattr(ds, 'Rows'):
        print(f"  Image size: {ds.Columns} x {ds.Rows}")
    if hasattr(ds, 'SamplesPerPixel'):
        print(f"  Color channels: {ds.SamplesPerPixel}")
    if hasattr(ds, 'PhotometricInterpretation'):
        print(f"  Photometric interpretation: {ds.PhotometricInterpretation}")
    if hasattr(ds, 'BitsAllocated'):
        print(f"  Bit depth: {ds.BitsAllocated}")
    if hasattr(ds, 'file_meta'):
        print(f"  Transfer syntax: {ds.file_meta.TransferSyntaxUID}")
        print(f"  SOP Class UID: {ds.file_meta.MediaStorageSOPClassUID}")

    return private_tags_found

def verify_metadata_in_dicom():
    """Verify metadata in all DICOM files"""
    register_private_dictionary()
    output_dir = Path("output")

    if not output_dir.exists():
        print(f"Error: Output directory not found: {output_dir}")
        return

    dicom_files = sorted(output_dir.glob("*.dcm"))

    if not dicom_files:
        print("Error: No DICOM files found")
        return

    print(f"Found {len(dicom_files)} DICOM file(s)")

    # Check first 3 files in detail
    for i, dicom_file in enumerate(dicom_files[:3], 1):
        print_private_tags(dicom_file)

        # Add separator if not the last file
        if i < min(3, len(dicom_files)):
            print("\n")

    # Statistics for all files
    print(f"\n\n{'='*80}")
    print("[Statistics]")
    print(f"{'='*80}")

    files_with_private_tags = 0
    files_without_private_tags = 0

    for dicom_file in dicom_files:
        ds = pydicom.dcmread(dicom_file)
        has_private = any(elem.tag.group % 2 == 1 for elem in ds)
        if has_private:
            files_with_private_tags += 1
        else:
            files_without_private_tags += 1

    print(f"Total files: {len(dicom_files)}")
    print(f"Files with private tags: {files_with_private_tags}")
    print(f"Files without private tags: {files_without_private_tags}")

    # Read extracted metadata JSON, check an example
    json_file = Path("output/extracted_metadata.json")
    if json_file.exists():
        with open(json_file, 'r', encoding='utf-8') as f:
            metadata_list = json.load(f)

        if metadata_list:
            print(f"\n\n{'='*80}")
            print("[Comparison Example: Metadata from CSV vs Tags in DICOM]")
            print(f"{'='*80}")

            # Find first item with metadata
            for item in metadata_list:
                if 'metadata' in item and item['metadata']:
                    print(f"\nStudy ID: {item['study_id']}")
                    print("\nMetadata fields extracted from CSV:")
                    for key, value in item['metadata'].items():
                        if key.startswith('private:'):
                            print(f"  {key:40s}: {value}")

                    # Read corresponding DICOM file
                    dicom_path = Path(f"output/{item['study_id']}.dcm")
                    if dicom_path.exists():
                        ds = pydicom.dcmread(dicom_path)
                        print("\nPrivate tags in DICOM file:")
                        for elem in ds:
                            if elem.tag.group % 2 == 1:
                                print(f"  {elem.tag}  {display_name(elem.name):40s}: {elem.value}")
                    break

    print(f"\n{'='*80}\n")

if __name__ == "__main__":
    verify_metadata_in_dicom()
