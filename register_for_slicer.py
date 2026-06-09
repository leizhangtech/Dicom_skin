#!/usr/bin/env python3
"""
3D Slicer Script: Register DERM1 Private Tags
Run this script in 3D Slicer's Python Interactor

Usage:
1. Open 3D Slicer
2. Go to View -> Python Interactor
3. Run: execfile('/Users/apple/Desktop/claude_code/skin/register_for_slicer.py')
"""

def register_derm1_tags():
    """
    Register DERM1 private tags to pydicom's private dictionary
    This allows 3D Slicer to recognize these tags
    """
    try:
        import pydicom._private_dict as pd
    except ImportError:
        print("Error: Cannot import pydicom")
        print("Please ensure pydicom is installed in 3D Slicer's Python environment")
        return

    # Complete DERM1 tag definitions
    # Format: low_byte: (VR, VM, name, retired, keyword)
    DERM1_dict = {
        0x10: ('LO', '1', 'Final Diagnosis', False, 'FinalDiagnosis'),
        0x11: ('LO', '1', 'Diagnosis Source', False, 'DiagnosisSource'),
        0x12: ('IS', '1', 'Lesion Number', False, 'LesionNumber'),
        0x13: ('LO', '1', 'Body Location', False, 'BodyLocation'),
        0x14: ('LO', '1', 'Exact Location', False, 'ExactLocation'),
        0x15: ('LO', '1', 'Laterality', False, 'Laterality'),

        0x20: ('LO', '1', 'Ethnic Group', False, 'EthnicGroup'),
        0x21: ('LO', '1', 'Occupation', False, 'Occupation'),
        0x22: ('LO', '1', 'Skin Type', False, 'SkinType'),

        0x30: ('LO', '1', 'History of Melanoma', False, 'HistoryMelanoma'),
        0x31: ('IS', '1', 'Melanoma Count', False, 'MelanomaCount'),
        0x32: ('LO', '1', 'Family History of Melanoma', False, 'FamilyHistoryMelanoma'),
        0x33: ('LO', '1', 'History of Non-Melanoma', False, 'HistoryNonMelanoma'),
        0x34: ('IS', '1', 'Non-Melanoma Count', False, 'NonMelanomaCount'),

        0x40: ('LO', '1', 'Outdoor Hobbies', False, 'OutdoorHobbies'),
        0x41: ('LO', '1', 'Hot Climate Residence', False, 'HotClimateResidence'),
        0x42: ('LO', '1', 'Sun Bed Use', False, 'SunBedUse'),
        0x43: ('LO', '1', 'Childhood Sunburn', False, 'ChildhoodSunburn'),
        0x44: ('LO', '1', 'Outdoor Work', False, 'OutdoorWork'),

        0x50: ('LO', '1', 'Lesion Color Change', False, 'LesionColorChange'),
        0x51: ('LO', '1', 'Lesion Shape Change', False, 'LesionShapeChange'),
        0x52: ('LO', '1', 'Lesion Size Change', False, 'LesionSizeChange'),
        0x53: ('LO', '1', 'Lesion Recent Change', False, 'LesionRecentChange'),
        0x54: ('LO', '1', 'Lesion Duration', False, 'LesionDuration'),
        0x55: ('LO', '1', 'Lesion Examination', False, 'LesionExamination'),
        0x56: ('LO', '1', 'Lesion Symptoms', False, 'LesionSymptoms'),
        0x57: ('LO', '1', 'Previous Treatment', False, 'PreviousTreatment'),

        0x60: ('LO', '1', 'Consent Clinical Photos', False, 'ConsentClinicalPhotos'),
        0x61: ('LO', '1', 'Consent Research', False, 'ConsentResearch'),
        0x62: ('IS', '1', 'Referral Lesion Count', False, 'ReferralLesionCount'),

        0x70: ('LO', '1', 'Immunosuppression', False, 'Immunosuppression'),
    }

    # Register to pydicom private dictionary
    pd.private_dictionaries['DERM1'] = DERM1_dict

    # Output success message
    print("="*70)
    print("[OK] DERM1 private tags registered successfully!")
    print("="*70)
    print(f"Registered: {len(DERM1_dict)} tags")
    print(f"Private Creator: DERM1")
    print(f"Tag range: (0009,1010)-(0009,1070)")
    print()
    print("Registered tags:")
    print("-"*70)

    for low_byte, (vr, vm, name, _, keyword) in sorted(DERM1_dict.items()):
        tag = f"(0009,{0x1000 | low_byte:04X})"
        print(f"  {tag:<15} VR:{vr:<3}  {name}")

    print()
    print("="*70)
    print("Next steps:")
    print("="*70)
    print("1. Right-click in the DICOM browser")
    print("2. Select 'Refresh' or 'Reload Database'")
    print("3. Or restart 3D Slicer")
    print("4. Reload DICOM files")
    print("5. Private tags will display with meaningful names")
    print("="*70)
    print()
    print("Note: This script needs to be run every time 3D Slicer starts")
    print("      Or create a Slicer extension for permanent effect")
    print()

# Auto-execute registration
if __name__ == "__main__":
    register_derm1_tags()
