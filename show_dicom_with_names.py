#!/usr/bin/env python3
"""
DICOM Viewer - Display private tags with correct names
Due to pydicom limitations, we need to manually look up private tag names
"""
import pydicom
from pathlib import Path
from private_dicom_dict import DERMOSCOPY_PRIVATE_DICT, FIELD_TO_TAG

def get_private_tag_name(tag, private_creator_value):
    """
    Get meaningful name for private tag

    Args:
        tag: pydicom.tag.Tag object
        private_creator_value: Private Creator value (e.g., "DERM1")

    Returns:
        Meaningful tag name, or default name if not found
    """
    # Only process private tags in group 0x0009
    if tag.group != 0x0009 or tag.element < 0x1000:
        return None

    # Calculate low byte as dictionary key
    low_byte = tag.element & 0xFF

    # Look up in dictionary
    if private_creator_value in pydicom._private_dict.private_dictionaries:
        private_dict = pydicom._private_dict.private_dictionaries[private_creator_value]
        if low_byte in private_dict:
            # Return name defined in dictionary (format: (VR, VM, name, retired, keyword))
            return private_dict[low_byte][2]

    # If in our custom dictionary
    if private_creator_value == 'DERM1' and low_byte in DERMOSCOPY_PRIVATE_DICT:
        return DERMOSCOPY_PRIVATE_DICT[low_byte][2]

    return None

def display_dicom_with_private_names(dicom_path):
    """
    Display DICOM file with meaningful names for private tags

    Args:
        dicom_path: Path to DICOM file
    """
    import pydicom._private_dict
    from private_dicom_dict import register_private_dictionary

    # Register private dictionary
    register_private_dictionary()

    # Read DICOM file
    ds = pydicom.dcmread(dicom_path)

    # Find Private Creator
    private_creator = None
    for elem in ds:
        if elem.tag.group == 0x0009 and elem.tag.element == 0x0010:
            private_creator = elem.value
            break

    print("="*100)
    print(f"DICOM File: {dicom_path.name}")
    print("="*100)

    # Display standard DICOM fields
    print("\n[Standard DICOM Fields]")
    standard_fields = [
        'PatientID', 'PatientName', 'PatientAge', 'PatientSex',
        'StudyID', 'StudyDescription', 'SeriesDescription', 'Modality'
    ]
    for field in standard_fields:
        if hasattr(ds, field):
            value = getattr(ds, field)
            print(f"  {field:25s}: {value}")

    # Display private tags
    print("\n[Private Tags]")
    print(f"{'Tag':<20} {'VR':<6} {'Name':<40} {'Value'}")
    print("-"*100)

    # Collect all private tags
    private_tags = []
    for elem in ds:
        if elem.tag.group == 0x0009:  # Private block
            if elem.tag.element == 0x0010:
                # Private Creator tag
                private_tags.append((elem, elem.value))
            else:
                # Data tag - find meaningful name
                name = get_private_tag_name(elem.tag, private_creator)
                if name:
                    private_tags.append((elem, name))
                else:
                    private_tags.append((elem, elem.name))

    # Sort and display by tag number
    private_tags.sort(key=lambda x: x[0].tag.element)

    for elem, name in private_tags:
        tag_str = f"({elem.tag.group:04X},{elem.tag.element:04X})"
        value_str = str(elem.value)
        if len(value_str) > 30:
            value_str = value_str[:27] + "..."
        print(f"{tag_str:<20} {elem.VR:<6} {name:<40} {value_str}")

    # Display image information
    print("\n[Image Information]")
    if hasattr(ds, 'Rows'):
        print(f"  Image size: {ds.Columns} x {ds.Rows}")
    if hasattr(ds, 'SamplesPerPixel'):
        print(f"  Color channels: {ds.SamplesPerPixel}")
    if hasattr(ds, 'PhotometricInterpretation'):
        print(f"  Photometric interpretation: {ds.PhotometricInterpretation}")

    print("\n" + "="*100)

def main():
    """Main function"""
    output_dir = Path("output")
    dicom_files = sorted(output_dir.glob("*.dcm"))

    if not dicom_files:
        print("Error: No DICOM files found")
        return

    # Display first 3 files
    for i, dicom_file in enumerate(dicom_files[:3], 1):
        display_dicom_with_private_names(dicom_file)
        if i < min(3, len(dicom_files)):
            print()

if __name__ == "__main__":
    main()
