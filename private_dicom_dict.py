"""DICOM private tag dictionary for dermoscopy metadata."""

import logging

logger = logging.getLogger(__name__)

# Private tag definitions
# Format: tag_number: (VR, VM, name, keyword)
# VR: Value Representation (LO=Long String, IS=Integer String, etc.)
# VM: Value Multiplicity (1=single value, 1-n=range)
# Private Creator: DERM1 (Block 0x0009)
#
# IMPORTANT: Tag numbers use low byte (0x00-0xFF), actual DICOM tag will be 0x1000 + low byte
# For example: 0x10 -> (0009,1010), 0x11 -> (0009,1011)

DERMOSCOPY_PRIVATE_DICT = {
    # Basic diagnosis information (0x10-0x1F)
    0x10: ('LO', '1', "Final Diagnosis", "FinalDiagnosis"),
    0x11: ('LO', '1', "Diagnosis Source", "DiagnosisSource"),
    0x12: ('IS', '1', "Lesion Number", "LesionNumber"),
    0x13: ('LO', '1', "Body Location", "BodyLocation"),
    0x14: ('LO', '1', "Exact Location", "ExactLocation"),
    0x15: ('LO', '1', "Laterality", "Laterality"),

    # Patient demographic information (0x20-0x2F)
    0x20: ('LO', '1', "Ethnic Group", "EthnicGroup"),
    0x21: ('LO', '1', "Occupation", "Occupation"),
    0x22: ('LO', '1', "Skin Type", "SkinType"),

    # Medical history information (0x30-0x3F)
    0x30: ('LO', '1', "History of Melanoma", "HistoryMelanoma"),
    0x31: ('IS', '1', "Melanoma Count", "MelanomaCount"),
    0x32: ('LO', '1', "Family History of Melanoma", "FamilyHistoryMelanoma"),
    0x33: ('LO', '1', "History of Non-Melanoma Skin Cancer", "HistoryNonMelanoma"),
    0x34: ('IS', '1', "Non-Melanoma Count", "NonMelanomaCount"),

    # Risk factors - Sun exposure (0x40-0x4F)
    0x40: ('LO', '1', "Outdoor Hobbies", "OutdoorHobbies"),
    0x41: ('LO', '1', "Hot Climate Residence", "HotClimateResidence"),
    0x42: ('LO', '1', "Sun Bed Use", "SunBedUse"),
    0x43: ('LO', '1', "Childhood Sunburn", "ChildhoodSunburn"),
    0x44: ('LO', '1', "Outdoor Work", "OutdoorWork"),

    # Lesion characteristics (0x50-0x5F)
    0x50: ('LO', '1', "Lesion Color Change", "LesionColorChange"),
    0x51: ('LO', '1', "Lesion Shape Change", "LesionShapeChange"),
    0x52: ('LO', '1', "Lesion Size Change", "LesionSizeChange"),
    0x53: ('LO', '1', "Lesion Recent Change", "LesionRecentChange"),
    0x54: ('LO', '1', "Lesion Duration", "LesionDuration"),
    0x55: ('LO', '1', "Lesion Examination", "LesionExamination"),
    0x56: ('LO', '1', "Lesion Symptoms", "LesionSymptoms"),
    0x57: ('LO', '1', "Previous Treatment", "PreviousTreatment"),

    # Consent and referral information (0x60-0x6F)
    0x60: ('LO', '1', "Consent Clinical Photos", "ConsentClinicalPhotos"),
    0x61: ('LO', '1', "Consent Research", "ConsentResearch"),
    0x62: ('IS', '1', "Referral Lesion Count", "ReferralLesionCount"),

    # Other (0x70-0x7F)
    0x70: ('LO', '1', "Immunosuppression", "Immunosuppression"),
}

# Field name to tag low byte mapping (for creating DICOM tags)
FIELD_TO_TAG = {
    'final_diagnosis': 0x10,
    'diagnosis_source': 0x11,
    'lesion_number': 0x12,
    'lesion_body_location': 0x13,
    'exact_location': 0x14,
    'laterality': 0x15,
    'ethnic_group': 0x20,
    'occupation': 0x21,
    'skin_type': 0x22,
    'history_melanoma': 0x30,
    'melanoma_count': 0x31,
    'family_history_melanoma': 0x32,
    'history_non_melanoma': 0x33,
    'non_melanoma_count': 0x34,
    'outdoor_hobbies': 0x40,
    'hot_climate_residence': 0x41,
    'sun_bed_use': 0x42,
    'childhood_sunburn': 0x43,
    'outdoor_work': 0x44,
    'lesion_color_change': 0x50,
    'lesion_shape_change': 0x51,
    'lesion_size_change': 0x52,
    'lesion_recent_change': 0x53,
    'lesion_duration': 0x54,
    'lesion_examination': 0x55,
    'lesion_symptoms': 0x56,
    'previous_treatment': 0x57,
    'consent_clinical_photos': 0x60,
    'consent_research': 0x61,
    'referral_lesion_count': 0x62,
    'immunosuppression': 0x70,
}


def register_private_dictionary() -> str:
    """
    Register private tag dictionary to pydicom
    This allows pydicom to correctly display private tag names
    """
    from pydicom.datadict import add_private_dict_entries

    entries = {
        (0x0009 << 16) | (0x1000 | element): (vr, vm, name, "")
        for element, (vr, vm, name, _keyword) in DERMOSCOPY_PRIVATE_DICT.items()
    }
    add_private_dict_entries("DERM1", entries)

    message = f"Registered {len(DERMOSCOPY_PRIVATE_DICT)} private tags to dictionary 'DERM1'"
    logger.debug(message)
    return message


if __name__ == "__main__":
    print("Dermatoscopy Private DICOM Dictionary")
    print(f"Number of defined private tags: {len(DERMOSCOPY_PRIVATE_DICT)}")
    print(f"\nNumber of field mappings: {len(FIELD_TO_TAG)}")
    print("\nTag definitions:")
    for tag, (vr, vm, name, keyword) in sorted(DERMOSCOPY_PRIVATE_DICT.items()):
        print(f"  0x{tag:02X}: {name:40s} (VR:{vr}, VM:{vm})")
