#!/usr/bin/env python
"""
3D Slicer Script: View DERM1 Private Tags
Run this script in 3D Slicer's Python Interactor to view private tags from loaded DICOM files

Usage:
1. Load DICOM files in 3D Slicer
2. Open Python Interactor (View -> Python Interactor)
3. Run: execfile('/Users/apple/Desktop/claude_code/skin/SlicerPrivateTagViewer.py')
"""

def show_derm1_private_tags():
    """Display DERM1 private tags for currently loaded volumes"""
    import slicer

    # DERM1 tag definitions
    tag_names = {
        0x10: "Final Diagnosis",
        0x11: "Diagnosis Source",
        0x12: "Lesion Number",
        0x13: "Body Location",
        0x14: "Exact Location",
        0x15: "Laterality",
        0x20: "Ethnic Group",
        0x21: "Occupation",
        0x22: "Skin Type",
        0x30: "History of Melanoma",
        0x31: "Melanoma Count",
        0x32: "Family History of Melanoma",
        0x33: "History of Non-Melanoma",
        0x34: "Non-Melanoma Count",
        0x40: "Outdoor Hobbies",
        0x41: "Hot Climate Residence",
        0x42: "Sun Bed Use",
        0x43: "Childhood Sunburn",
        0x44: "Outdoor Work",
        0x50: "Lesion Color Change",
        0x51: "Lesion Shape Change",
        0x52: "Lesion Size Change",
        0x53: "Lesion Recent Change",
        0x54: "Lesion Duration",
        0x55: "Lesion Examination",
        0x56: "Lesion Symptoms",
        0x57: "Previous Treatment",
        0x60: "Consent Clinical Photos",
        0x61: "Consent Research",
        0x62: "Referral Lesion Count",
        0x70: "Immunosuppression",
    }

    print("=" * 80)
    print("DERM1 Private Tag Viewer")
    print("=" * 80)

    # Get DICOM database instance
    db = slicer.dicomDatabase

    if not db:
        print("Error: Cannot access DICOM database")
        return

    # Get all patients
    patients = db.patients()
    if not patients:
        print("Error: No loaded DICOM files found")
        print("Please load DICOM files in DICOM Browser first")
        return

    print(f"\nFound {len(patients)} patient(s)\n")

    # Display private tags for each patient
    for patient in patients:
        studies = db.studiesForPatient(patient)
        for study in studies:
            series = db.seriesForStudy(study)
            for serie in series:
                files = db.filesForSeries(serie)
                for file in files:
                    # Read file using pydicom (built into Slicer)
                    try:
                        import pydicom
                        ds = pydicom.dcmread(file)

                        # Display basic information
                        patient_id = getattr(ds, 'PatientID', 'Unknown')
                        patient_name = getattr(ds, 'PatientName', 'Unknown')

                        print("-" * 80)
                        print(f"Patient: {patient_name} (ID: {patient_id})")
                        print(f"File: {file}")
                        print("-" * 80)

                        # Find Private Creator
                        private_creator_found = False
                        for elem in ds:
                            if elem.tag.group == 0x0009 and elem.tag.element == 0x0010:
                                print(f"\nPrivate Creator: {elem.value}")
                                private_creator_found = True
                                break

                        if not private_creator_found:
                            print("\nNo DERM1 private tags found")
                            continue

                        # Display all DERM1 private tags
                        print("\nPrivate Tags:")
                        print(f"{'Tag':<20} {'Field Name':<30} {'Value'}")
                        print("-" * 80)

                        found_tags = False
                        for elem in ds:
                            if elem.tag.group == 0x0009 and elem.tag.element >= 0x1000:
                                low_byte = elem.tag.element & 0xFF
                                if low_byte in tag_names:
                                    tag_hex = f"({elem.tag.group:04X},{elem.tag.element:04X})"
                                    tag_name = tag_names[low_byte]
                                    value = str(elem.value)
                                    if len(value) > 40:
                                        value = value[:37] + "..."
                                    print(f"{tag_hex:<20} {tag_name:<30} {value}")
                                    found_tags = True

                        if not found_tags:
                            print("No data tags found")
                        else:
                            print(f"\nTotal {len([t for t in ds if t.tag.group == 0x0009 and t.tag.element >= 0x1000])} private tag(s) found")

                        print()

                    except Exception as e:
                        print(f"Error reading file: {e}")

    print("=" * 80)


# Create a simple GUI module (optional)
class DermatoscopicPrivateTagViewer:
    """3D Slicer Module: View Dermatoscopic Private Tags"""

    def __init__(self, parent):
        import qt
        self.parent = parent
        self.layout = parent.layout()

        # Create label
        self.infoLabel = qt.QLabel("DERM1 Private Tag Viewer")
        self.infoLabel.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.layout.addWidget(self.infoLabel)

        # Create button
        self.showButton = qt.QPushButton("Show Currently Loaded Private Tags")
        self.showButton.connect('clicked()', self.showTags)
        self.layout.addWidget(self.showButton)

        # Create text area to display results
        self.textArea = qt.QTextEdit()
        self.textArea.readOnly = True
        self.layout.addWidget(self.textArea)

    def showTags(self):
        """Display tag information"""
        import slicer
        import pydicom

        # Clear text area
        self.textArea.clear()

        # Tag definitions
        tag_names = {
            0x10: "Final Diagnosis", 0x11: "Diagnosis Source", 0x12: "Lesion Number",
            0x13: "Body Location", 0x14: "Exact Location", 0x15: "Laterality",
            0x20: "Ethnic Group", 0x21: "Occupation", 0x22: "Skin Type",
            0x30: "History of Melanoma", 0x32: "Family History of Melanoma",
            0x33: "History of Non-Melanoma", 0x40: "Outdoor Hobbies",
            0x41: "Hot Climate Residence", 0x42: "Sun Bed Use",
            0x43: "Childhood Sunburn", 0x44: "Outdoor Work",
            0x51: "Lesion Shape Change", 0x52: "Lesion Size Change",
            0x53: "Lesion Recent Change", 0x54: "Lesion Duration",
            0x55: "Lesion Examination", 0x56: "Lesion Symptoms",
            0x57: "Previous Treatment", 0x60: "Consent Clinical Photos",
            0x61: "Consent Research", 0x62: "Referral Lesion Count",
            0x70: "Immunosuppression",
        }

        result = []

        # Get all files from DICOM database
        db = slicer.dicomDatabase
        if not db:
            self.textArea.text = "Error: Cannot access DICOM database"
            return

        patients = db.patients()
        if not patients:
            self.textArea.text = "Error: No loaded DICOM files found<br><br>Please load DICOM files in DICOM Browser first"
            return

        try:
            result.append("<h2>DERM1 Private Tags</h2>")

            # Iterate through all patients
            for patient in patients:
                studies = db.studiesForPatient(patient)
                for study in studies:
                    series = db.seriesForStudy(study)
                    for serie in series:
                        files = db.filesForSeries(serie)

                        if files:
                            # Read first file
                            file_path = files[0]
                            ds = pydicom.dcmread(file_path)

                            patient_id = getattr(ds, 'PatientID', 'Unknown')
                            patient_name = getattr(ds, 'PatientName', 'Unknown')

                            result.append(f"<h3>Patient: {patient_name} (ID: {patient_id})</h3>")
                            result.append("<table border='1' style='border-collapse: collapse;'>")
                            result.append("<tr><th>Tag</th><th>Field Name</th><th>Value</th></tr>")

                            found_tags = False
                            for elem in ds:
                                if elem.tag.group == 0x0009 and elem.tag.element >= 0x1000:
                                    low_byte = elem.tag.element & 0xFF
                                    if low_byte in tag_names:
                                        tag_hex = f"({elem.tag.group:04X},{elem.tag.element:04X})"
                                        tag_name = tag_names[low_byte]
                                        value = str(elem.value).replace('<', '&lt;').replace('>', '&gt;')
                                        if len(value) > 50:
                                            value = value[:47] + "..."
                                        result.append(f"<tr><td>{tag_hex}</td><td>{tag_name}</td><td>{value}</td></tr>")
                                        found_tags = True

                            result.append("</table>")

                            if not found_tags:
                                result.append("<p>No DERM1 private tags found</p>")

            self.textArea.html = ''.join(result)

        except Exception as e:
            self.textArea.text = f"Error: {str(e)}"
            import traceback
            print(traceback.format_exc())


# Run this function directly in Python Interactor
def show_gui_viewer():
    """Display GUI viewer"""
    import slicer
    import qt

    # Create new window
    window = qt.QWidget()
    window.setWindowTitle("DERM1 Private Tag Viewer")
    window.setMinimumSize(600, 400)

    layout = qt.QVBoxLayout()
    window.setLayout(layout)

    viewer = DermatoscopicPrivateTagViewer(window)
    window.show()

    print("[OK] DERM1 Private Tag Viewer opened")
    print("[OK] Please load DICOM files in 3D Slicer, then click 'Show Tags' button")


# Main function
if __name__ == "__main__":
    print("="*80)
    print("DERM1 Private Tag Viewer - 3D Slicer Script")
    print("="*80)
    print()
    print("Available functions:")
    print("  1. show_derm1_private_tags() - Display tags in console")
    print("  2. show_gui_viewer() - Open GUI viewer")
    print()
    print("Usage:")
    print("  show_derm1_private_tags()")
    print("  show_gui_viewer()")
    print()
    print("="*80)
