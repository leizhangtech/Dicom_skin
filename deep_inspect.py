#!/usr/bin/env python3
"""
Deep inspection of private tag structure in DICOM files
Use pydicom to detailed inspect raw bytes and tag structure
"""
import pydicom
from pathlib import Path
import binascii

def deep_inspect_dicom(dicom_path):
    """Deep inspection of private tag structure in DICOM file"""

    print("="*100)
    print(f"Deep inspection of file: {dicom_path.name}")
    print(f"File path: {dicom_path}")
    print("="*100)

    # Read DICOM file
    ds = pydicom.dcmread(dicom_path)

    # 1. Check transfer syntax
    print(f"\n[File Basic Information]")
    print(f"  Transfer syntax: {ds.file_meta.TransferSyntaxUID}")
    print(f"  SOP class: {ds.file_meta.MediaStorageSOPClassUID}")
    print(f"  Compressed: {ds.file_meta.TransferSyntaxUID.startswith('1.2.840.10008.1.2.4')}")

    # 2. Check all tags in group 0x0009
    print(f"\n[All Tags Detailed Structure in Group 0x0009]")
    print(f"{'Tag':<20} {'VR':<6} {'Byte Length':<10} {'Value Type':<15} {'Value'}")
    print("-"*100)

    group_0009_tags = []
    for elem in ds:
        if elem.tag.group == 0x0009:
            group_0009_tags.append(elem)

    # Sort by element
    group_0009_tags.sort(key=lambda e: e.tag.element)

    for elem in group_0009_tags:
        tag_str = f"({elem.tag.group:04X},{elem.tag.element:04X})"
        length = len(elem.value) if hasattr(elem.value, '__len__') else len(str(elem.value))

        # Determine tag type
        if elem.tag.element < 0x0100:
            tag_type = "Private Creator"
        elif elem.tag.element >= 0x1000 and elem.tag.element < 0x1100:
            tag_type = f"Data (Creator@0x{elem.tag.element & 0xFF00:04X})"
        else:
            tag_type = "Data"

        value_str = str(elem.value)
        if len(value_str) > 40:
            value_str = value_str[:37] + "..."

        print(f"{tag_str:<20} {elem.VR:<6} {length:<10} {tag_type:<15} {value_str}")

    # 3. Check Private Creator
    print(f"\n[Private Creator Check]")
    private_creator_found = False
    private_creator_elem = None
    private_creator_position = None

    for elem in group_0009_tags:
        if elem.tag.element < 0x0100:
            print(f"  Found Private Creator candidate:")
            print(f"    Tag: ({elem.tag.group:04X},{elem.tag.element:04X})")
            print(f"    VR: {elem.VR}")
            print(f"    Value: {elem.value}")
            print(f"    Length: {len(elem.value)} bytes")

            if elem.value == 'DERM1':
                private_creator_found = True
                private_creator_elem = elem
                private_creator_position = elem.tag.element
                print(f"    Success: This is our Private Creator!")
            print()

    if not private_creator_found:
        print("  Error: Private Creator 'DERM1' not found!")
        return False

    # 4. Verify data tag position relationship
    print(f"\n[Data Tag Position Verification]")
    print(f"  Private Creator position: 0x{private_creator_position:04X}")
    print(f"  Expected data tag range: (0009,0x{0x1000 | (private_creator_position & 0xFF):04X}) - (0009,0x{(0x1000 | (private_creator_position & 0xFF)) + 0xFF:04X})")

    data_tags_correct = 0
    data_tags_incorrect = 0

    for elem in group_0009_tags:
        if elem.tag.element >= 0x1000:
            # Calculate expected Private Creator position
            expected_creator_position = elem.tag.element & 0xFF00
            actual_creator_position = private_creator_position & 0xFF00

            if expected_creator_position == actual_creator_position:
                data_tags_correct += 1
                status = "Success"
            else:
                data_tags_incorrect += 1
                status = "Error"

            low_byte = elem.tag.element & 0xFF
            print(f"  {status} Tag ({elem.tag.group:04X},{elem.tag.element:04X})")
            print(f"     Low byte: 0x{low_byte:02X}")
            print(f"     Should belong to Creator position: 0x{expected_creator_position:04X}")
            print(f"     Actual Creator position: 0x{actual_creator_position:04X}")
            print(f"     VR: {elem.VR}, Value: {str(elem.value)[:40]}")

    # 5. Use raw bytes for verification
    print(f"\n[Raw Byte Verification (first 5 tags)]")
    with open(dicom_path, 'rb') as f:
        # Skip first 128 bytes of preamble and 4 bytes of DICOM prefix
        f.seek(132)

        # Read and parse some tags
        for i in range(50):  # Read first 50 tags
            # Read group and element
            group_bytes = f.read(2)
            element_bytes = f.read(2)

            if len(group_bytes) < 2 or len(element_bytes) < 2:
                break

            group = int.from_bytes(group_bytes, byteorder='little')
            element = int.from_bytes(element_bytes, byteorder='little')

            if group == 0x0009:
                # Read VR
                vr = f.read(2).decode('ascii', errors='ignore')

                # Based on transfer syntax decide how to read length
                if ds.file_meta.TransferSyntaxUID.startswith('1.2.840.10008.1.2.2'):  # Explicit VR
                    if vr in ['OB', 'OW', 'SQ', 'UN']:
                        f.read(2)  # reserved
                        length = int.from_bytes(f.read(4), byteorder='little')
                    else:
                        length = int.from_bytes(f.read(2), byteorder='little')
                else:
                    length = int.from_bytes(f.read(4), byteorder='little')

                if i < 10:  # Only show first 10
                    print(f"  ({group:04X},{element:04X}) VR:{vr} Length:{length}")

                if element >= 0x1000 and i >= 10:
                    break

    # 6. Summary
    print(f"\n[Inspection Summary]")
    print(f"  Private Creator exists: {'Success' if private_creator_found else 'Error'}")
    print(f"  Total data tags: {len([e for e in group_0009_tags if e.tag.element >= 0x1000])}")
    print(f"  Correct positions: {data_tags_correct}")
    print(f"  Incorrect positions: {data_tags_incorrect}")

    if data_tags_incorrect > 0:
        print(f"\n  Error found: Data tag positions do not comply with DICOM standard!")
        print(f"     This may prevent third-party viewers from recognizing private tags")
        return False
    else:
        print(f"\n  Success: All tag positions comply with DICOM standard")
        return True

    print(f"\n" + "="*100 + "\n")


def main():
    """Main function"""
    output_dir = Path("/Users/apple/Desktop/claude_code/skin/output")
    dicom_files = sorted(output_dir.glob("*.dcm"))

    if not dicom_files:
        print("Error: No DICOM files found")
        return

    print(f"Found {len(dicom_files)} DICOM files")
    print("Detailed inspection of first file...\n")

    # Inspect first file
    result = deep_inspect_dicom(dicom_files[0])

    print("\n" + "="*100)
    if result:
        print("Success: DICOM file structure is correct")
    else:
        print("Error: DICOM file structure has issues that need fixing")
    print("="*100 + "\n")


if __name__ == "__main__":
    main()
