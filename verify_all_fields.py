#!/usr/bin/env python3
"""
Detailed verification of all fields in DICOM files to check if they are meaningful
"""
import pydicom
from pathlib import Path
from private_dicom_dict import register_private_dictionary, DERMOSCOPY_PRIVATE_DICT

def verify_dicom_fields(dicom_path):
    """Detailed verification of all fields in DICOM file"""

    # Register private dictionary
    register_private_dictionary()

    # Read DICOM file
    ds = pydicom.dcmread(dicom_path)

    print("="*100)
    print(f"Verifying file: {dicom_path.name}")
    print("="*100)

    # 1. Verify standard DICOM fields
    print("\n[Standard DICOM Field Verification]")
    print(f"{'Field Name':<30} {'Tag':<20} {'VR':<6} {'Value'}")
    print("-"*100)

    standard_fields_to_check = [
        'PatientID', 'PatientName', 'PatientAge', 'PatientSex',
        'StudyID', 'StudyDate', 'StudyTime', 'StudyDescription',
        'StudyInstanceUID', 'SeriesNumber', 'SeriesDescription',
        'SeriesInstanceUID', 'Modality', 'SOPInstanceUID', 'SOPClassUID',
        'Rows', 'Columns', 'SamplesPerPixel', 'PhotometricInterpretation',
        'BitsAllocated', 'BitsStored', 'HighBit', 'PixelRepresentation'
    ]

    missing_standard = []
    for field_name in standard_fields_to_check:
        if hasattr(ds, field_name):
            value = getattr(ds, field_name)
            # Try to get corresponding tag
            elem = ds.data_element(field_name)
            if elem and hasattr(elem, 'tag'):  # Is DataElement
                tag_str = f"({elem.tag.group:04X},{elem.tag.element:04X})"
                print(f"{field_name:<30} {tag_str:<20} {elem.VR:<6} {str(value)[:50]}")
            else:
                print(f"{field_name:<30} {'N/A':<20} {'N/A':<6} {str(value)[:50]}")
        else:
            missing_standard.append(field_name)

    if missing_standard:
        print(f"\nWarning: Missing standard fields: {', '.join(missing_standard)}")

    # 2. Verify private tags
    print(f"\n[Private Tag Detailed Verification]")

    # Find Private Creator
    private_creator = None
    private_creator_tag = None
    for elem in ds:
        if elem.tag.group == 0x0009 and elem.tag.element == 0x0010:
            private_creator = elem.value
            private_creator_tag = elem.tag
            break

    if not private_creator:
        print("Error: Private Creator not found!")
        return False

    print(f"Private Creator: {private_creator} @ {private_creator_tag}")
    print(f"\n{'Tag':<20} {'VR':<6} {'Dictionary Name':<40} {'Value'}")
    print("-"*100)

    # Collect all private tags
    private_tags = []
    for elem in ds:
        if elem.tag.group == 0x0009 and elem.tag.element > 0x0010:
            private_tags.append(elem)

    # Sort by tag number
    private_tags.sort(key=lambda e: e.tag.element)

    meaningful_count = 0
    unknown_count = 0
    unknown_tags = []

    for elem in private_tags:
        tag_str = f"({elem.tag.group:04X},{elem.tag.element:04X})"
        value_str = str(elem.value)
        if len(value_str) > 30:
            value_str = value_str[:27] + "..."

        # Find name in dictionary
        low_byte = elem.tag.element & 0xFF
        dict_name = None

        if private_creator in pydicom._private_dict.private_dictionaries:
            private_dict = pydicom._private_dict.private_dictionaries[private_creator]
            if low_byte in private_dict:
                dict_name = private_dict[low_byte][2]

        # If not found, try our custom dictionary
        if not dict_name and low_byte in DERMOSCOPY_PRIVATE_DICT:
            dict_name = DERMOSCOPY_PRIVATE_DICT[low_byte][2]

        if dict_name:
            meaningful_count += 1
            status = "Success"
            print(f"{tag_str:<20} {elem.VR:<6} {dict_name:<40} {value_str} {status}")
        else:
            unknown_count += 1
            status = "Unknown"
            unknown_tags.append((tag_str, value_str))
            print(f"{tag_str:<20} {elem.VR:<6} {'UNKNOWN':<40} {value_str} {status}")

    # 3. Summary
    print(f"\n[Verification Summary]")
    print(f"  Private Creator: {private_creator}")
    print(f"  Total private tags: {len(private_tags)}")
    print(f"  Meaningful names: {meaningful_count}")
    print(f"  Unknown tags: {unknown_count}")

    if unknown_tags:
        print(f"\nWarning: Unknown tag details:")
        for tag, value in unknown_tags:
            print(f"    {tag}: {value}")

    # 4. Check for duplicates or missing
    print(f"\n[Completeness Check]")
    expected_tags = len(DERMOSCOPY_PRIVATE_DICT)
    print(f"  Predefined private tags: {expected_tags}")
    print(f"  Actually used private tags: {len(private_tags)}")

    if meaningful_count == len(private_tags):
        print(f"  Success: All private tags have meaningful names")
    else:
        print(f"  Warning: Some tags lack dictionary definitions")

    print(f"\n" + "="*100 + "\n")

    return meaningful_count == len(private_tags) and unknown_count == 0


def main():
    """Main function"""
    output_dir = Path("output")
    dicom_files = sorted(output_dir.glob("*.dcm"))

    if not dicom_files:
        print("Error: No DICOM files found")
        return

    print(f"Found {len(dicom_files)} DICOM files")
    print("Detailed verification of first 3 files...\n")

    all_passed = True
    for i, dicom_file in enumerate(dicom_files[:3], 1):
        print(f"\n{'#'*100}")
        print(f"# File {i}/{len(dicom_files)}: {dicom_file.name}")
        print(f"{'#'*100}\n")

        passed = verify_dicom_fields(dicom_file)
        if not passed:
            all_passed = False

    # Quick check of all files
    print(f"\n{'='*100}")
    print(f"Quick check of all files...")
    print(f"{'='*100}\n")

    register_private_dictionary()

    for dicom_file in dicom_files:
        ds = pydicom.dcmread(dicom_file)

        # Count private tags
        private_tags = [e for e in ds if e.tag.group == 0x0009 and e.tag.element > 0x0010]
        private_creator = None

        for elem in ds:
            if elem.tag.group == 0x0009 and elem.tag.element == 0x0010:
                private_creator = elem.value
                break

        # Check how many tags have definitions
        meaningful = 0
        if private_creator == 'DERM1':
            for elem in private_tags:
                low_byte = elem.tag.element & 0xFF
                if low_byte in DERMOSCOPY_PRIVATE_DICT:
                    meaningful += 1

        status = "Success" if meaningful == len(private_tags) else "Warning"
        print(f"{status} {dicom_file.name:<20} {len(private_tags):2d} private tags, {meaningful:2d} with names")

    print(f"\n{'='*100}")
    if all_passed:
        print("Success: All verifications passed! All fields have meaningful names.")
    else:
        print("Warning: Some files have undefined tags.")
    print(f"{'='*100}\n")


if __name__ == "__main__":
    main()
