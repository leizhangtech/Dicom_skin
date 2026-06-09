#!/usr/bin/env python3
"""
Detailed verification of metadata field to DICOM tag mapping
"""
import pydicom
from pathlib import Path
import json
from private_dicom_dict import FIELD_TO_TAG, DERMOSCOPY_PRIVATE_DICT

# Field name mapping table (English field name -> Description)
FIELD_NAMES = {
    'lesion_number': 'Lesion Number',
    'final_diagnosis': 'Final Diagnosis',
    'diagnosis_source': 'Diagnosis Source',
    'lesion_body_location': 'Lesion Body Location',
    'ethnic_group': 'Ethnic Group',
    'occupation': 'Occupation',
    'skin_type': 'Skin Type',
    'history_melanoma': 'History of Melanoma',
    'melanoma_count': 'Melanoma Count',
    'family_history_melanoma': 'Family History of Melanoma',
    'history_non_melanoma': 'History of Non-Melanoma Skin Cancer',
    'non_melanoma_count': 'Non-Melanoma Count',
    'outdoor_hobbies': 'Outdoor Hobbies',
    'hot_climate_residence': 'Hot Climate Residence',
    'sun_bed_use': 'Sun Bed Use',
    'childhood_sunburn': 'Childhood Sunburn',
    'outdoor_work': 'Outdoor Work',
    'lesion_color_change': 'Lesion Color Change',
    'lesion_shape_change': 'Lesion Shape Change',
    'lesion_size_change': 'Lesion Size Change',
    'lesion_recent_change': 'Lesion Recent Change',
    'lesion_duration': 'Lesion Duration',
    'lesion_examination': 'Lesion Examination',
    'lesion_symptoms': 'Lesion Symptoms',
    'previous_treatment': 'Previous Treatment',
    'exact_location': 'Exact Location',
    'laterality': 'Laterality',
    'consent_clinical_photos': 'Consent Clinical Photos',
    'consent_research': 'Consent Research',
    'referral_lesion_count': 'Referral Lesion Count',
    'immunosuppression': 'Immunosuppression'
}

def get_field_name_description(field_name):
    """Get field description"""
    return FIELD_NAMES.get(field_name, field_name)

def analyze_dicom_file(dicom_path, csv_metadata):
    """Analyze metadata mapping for a single DICOM file"""
    ds = pydicom.dcmread(dicom_path)

    # Extract all private data tags, skipping the Private Creator element.
    private_tags = {}
    for elem in ds:
        if elem.tag.group == 0x0009 and elem.tag.element >= 0x1000:
            low_byte = elem.tag.element & 0xFF
            private_tags[low_byte] = elem.value

    # Sort by tag number
    sorted_tags = sorted(private_tags.items())

    print(f"\n{'='*100}")
    print(f"File: {dicom_path.name}")
    print(f"{'='*100}")
    print(f"\n[Standard DICOM Fields]")
    print(f"  PatientID: {ds.PatientID}")
    print(f"  PatientName: {ds.PatientName}")
    print(f"  PatientAge: {ds.PatientAge}")
    print(f"  StudyDescription: {ds.StudyDescription}")

    print(f"\n[Private Tag Detailed Mapping]")
    print(f"{'Tag':<10} {'Field Name (EN)':<35} {'Description':<20} {'Value'}")
    print(f"{'-'*100}")

    matched_count = 0
    total_count = 0

    tag_to_field = {tag: field for field, tag in FIELD_TO_TAG.items()}
    for low_byte, value in sorted_tags:
        if low_byte in tag_to_field:
            total_count += 1
            field_en = tag_to_field[low_byte]
            field_desc = DERMOSCOPY_PRIVATE_DICT.get(low_byte, ("", "", get_field_name_description(field_en), ""))[2]

            # Get corresponding value from CSV
            csv_key = f'private:{field_en}'
            csv_value = csv_metadata.get(csv_key, 'N/A')

            # Check if it matches
            match = str(value) == str(csv_value)
            if match:
                matched_count += 1
                status = "[OK]"
            else:
                status = "[FAIL]"

            print(f"(0009,{0x1000 | low_byte:04X}) {field_en:<35} {field_desc:<20} {status}")
            if len(str(value)) > 50:
                print(f"           DICOM Value: {str(value)[:50]}...")
                print(f"           CSV Value:   {str(csv_value)[:50]}...")
            else:
                print(f"           DICOM Value: {value}")

    print(f"\n{'-'*100}")
    print(f"Match Rate: {matched_count}/{total_count} ({matched_count*100//total_count if total_count > 0 else 0}%)")

    return matched_count, total_count

def main():
    """Main function"""
    output_dir = Path("output")
    json_file = Path("output/extracted_metadata.json")

    # Read metadata JSON
    with open(json_file, 'r', encoding='utf-8') as f:
        metadata_list = json.load(f)

    # Create study_id to metadata mapping
    metadata_map = {}
    for item in metadata_list:
        if 'metadata' in item:
            study_id = item['study_id']
            metadata_map[study_id] = item['metadata']

    # Get first DICOM file for detailed analysis
    dicom_files = sorted(output_dir.glob("*.dcm"))

    if not dicom_files:
        print("Error: No DICOM files found")
        return

    # Detailed analysis of first file
    first_dicom = dicom_files[0]
    csv_metadata = metadata_map.get(first_dicom.stem, {})
    analyze_dicom_file(first_dicom, csv_metadata)

    # Statistics for all files
    print(f"\n\n{'='*100}")
    print(f"[Overall Statistics]")
    print(f"{'='*100}")

    total_tags = 0
    for dicom_path in dicom_files:
        ds = pydicom.dcmread(dicom_path)
        tag_count = sum(1 for elem in ds if elem.tag.group == 0x0009 and elem.tag.element >= 0x1000)
        total_tags += tag_count
        print(f"  {dicom_path.stem}: {tag_count} private tags")

    avg_tags = total_tags / len(dicom_files)
    print(f"\nAverage per file: {avg_tags:.1f} private tags")

    # Verify metadata completeness for all files
    print(f"\n[Metadata Completeness Verification]")
    all_fields = set()
    for item in metadata_list:
        if 'metadata' in item:
            all_fields.update(item['metadata'].keys())

    private_fields = sorted([f.split(':')[1] for f in all_fields if f.startswith('private:')])

    print(f"Total defined private fields: {len(private_fields)}")
    print(f"\nField List:")
    for i, field in enumerate(private_fields, 1):
        field_desc = get_field_name_description(field)
        print(f"  {i:2d}. {field:<35} ({field_desc})")

    print(f"\n{'='*100}\n")

if __name__ == "__main__":
    main()
