#!/usr/bin/env python3
"""
Dermatology DICOM converter.

This converter keeps the image handling approach from dicom_converter.py and
rebuilds the metadata layout to follow the HIC dermoscopy mapping worksheet and
the DICOM dermoscopy supplement:

- Modality is DMS.
- Patient, study, series, anatomic region, laterality, and institution fields
  are stored in standard DICOM attributes.
- Dermoscopy-specific clinical fields are stored in standard sequence
  structures used by the HIC reference DICOM files:
  AcquisitionContextSequence, AssessedAttributeValueSequence, and
  ConceptNameCodeSequence.

The reference file data/test_dicoms_ok/ant_hill_mob.dcm uses Secondary Capture
Image Storage with DMS metadata. For interoperability with that test set this
script defaults to Secondary Capture SOP Class, while exposing
--dermoscopic-sop-class for the DICOM Supplement 212 SOP Class UID.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence as TypingSequence

import numpy as np
import pydicom
from PIL import Image
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.encaps import encapsulate
from pydicom.sequence import Sequence
from pydicom.uid import ExplicitVRLittleEndian, JPEGBaseline8Bit, generate_uid


logger = logging.getLogger("Derm_DICOM_Converter")


SECONDARY_CAPTURE_STORAGE = "1.2.840.10008.5.1.4.1.1.7"
DERMOSCOPIC_PHOTOGRAPHY_STORAGE = "1.2.840.10008.5.1.4.1.1.77.1.7"


CSV_COLUMNS = {
    "study_id": "study_id",
    "age": "patient_age",
    "lesion_number": "lesion_number",
    "final_diagnosis": "final_diagnosis",
    "diagnosis_stage": "source_of_final_diagnosis",
    "ethnic_group": "Ethnic group",
    "history_melanoma": "Have you ever had a malignant melanoma?",
    "melanoma_count": "What is the total number of cases of confirmed malignant melanoma?",
    "family_history_melanoma": "Has a member of family ever had a malignant melanoma?",
    "family_melanoma_count": "What is the total number of first degree relatives affected (biological parent, siblings or children)?",
    "history_non_melanoma": "Have you ever had a non-melanoma skin cancer?",
    "non_melanoma_count": "What is the total number of cases of confirmed non-melanoma skin cancer?",
    "skin_type": "Which of the following best describes your skin type?",
    "body_location": "Where on your body is the lesion?",
    "laterality": "Laterality",
    "size_change": "Has the lesion changed in size?",
    "shape_change": "Has the lesion changed in shape?",
    "colour_change": "Has the lesion changed in colour?",
    "symptoms": "Has the lesion had any of the following symptoms?",
    "lesion_exam": "Examination of the lesion",
    "previous_procedures": "Has this area been treated previously with any of the following?",
    "exact_location": "Exact Location",
    "lesion_duration": "How long have you had this lesion?",
}


FITZPATRICK_CODES = {
    "type 1": ("C74569", "NCIt", "Fitzpatrick Skin Type I"),
    "type1": ("C74569", "NCIt", "Fitzpatrick Skin Type I"),
    "type 2": ("C74570", "NCIt", "Fitzpatrick Skin Type II"),
    "type2": ("C74570", "NCIt", "Fitzpatrick Skin Type II"),
    "type 3": ("C74571", "NCIt", "Fitzpatrick Skin Type III"),
    "type3": ("C74571", "NCIt", "Fitzpatrick Skin Type III"),
    "type 4": ("C74572", "NCIt", "Fitzpatrick Skin Type IV"),
    "type4": ("C74572", "NCIt", "Fitzpatrick Skin Type IV"),
    "type 5": ("C74573", "NCIt", "Fitzpatrick Skin Type V"),
    "type5": ("C74573", "NCIt", "Fitzpatrick Skin Type V"),
    "type 6": ("C74574", "NCIt", "Fitzpatrick Skin Type VI"),
    "type6": ("C74574", "NCIt", "Fitzpatrick Skin Type VI"),
}


ETHNIC_GROUP_CODES = {
    "white british": "WHITEBRITISH",
    "white irish": "WHITEIRISH",
    "white other": "WHITEOTHER",
    "mixed caribbean": "MIXEDCARIBBEAN",
    "mixed carribean": "MIXEDCARIBBEAN",
    "mixed african": "MIXEDAFRICAN",
    "mixed white asian": "MIXEDWHITEASIAN",
    "mixed (other mixed background)": "MIXEDOTHER",
    "mixed other": "MIXEDOTHER",
    "asian indian": "ASIANINDIAN",
    "asian pakistani": "ASIANPAKISTANI",
    "asian bangladeshi": "ASIANBANGLADESHI",
    "asian other": "ASIANOTHER",
    "black caribbean": "BLACKCARRIBBEAN",
    "black carribean": "BLACKCARRIBBEAN",
    "black african": "BLACKAFRICAN",
    "black other": "BLACKOTHER",
    "chinese": "CHINESE",
    "other (any other ethnic group)": "OTHERANY",
    "other (any ethnic group)": "OTHERANY",
}


ANATOMICAL_LOCATION_CODES = {
    "HEAD/NECK": ("69536005", "SCT", "Head"),
    "HEAD": ("69536005", "SCT", "Head"),
    "PALMS/SOLES": ("85562004", "SCT", "Hand"),
    "PALMS": ("85562004", "SCT", "Hand"),
    "ORAL/GENITAL": ("123851003", "SCT", "Mouth"),
    "ORAL": ("123851003", "SCT", "Mouth"),
    "TORSO": ("416775004", "SCT", "Chest, Abdomen and Pelvis"),
    "UPPER EXTREMITY": ("53120007", "SCT", "Upper Limb"),
    "LOWER EXTREMITY": ("61685007", "SCT", "Lower Limb"),
}


LATERALITY_CODES = {
    "RIGHT": "R",
    "R": "R",
    "LEFT": "L",
    "L": "L",
    "MIDLINE": "B",
    "MID": "B",
    "BILATERAL": "B",
    "B": "B",
    "": "U",
    "UNKNOWN": "U",
}


LESION_PALPATION_CODES = {
    "firm": ("130485", "DCM", "Firm skin lesion"),
    "raised": ("130486", "DCM", "Raised skin lesion"),
}


PREVIOUS_SKIN_PROCEDURE_CODES = {
    "biopsy": ("240977001", "SCT", "Biopsy of skin"),
    "cryotherapy": ("302396003", "SCT", "Cryotherapy to skin lesion"),
    "photodynamic": ("428604001", "SCT", "Photodynamic therapy of skin"),
    "photodynamic therapy": ("428604001", "SCT", "Photodynamic therapy of skin"),
}


DIAGNOSIS_ICD11_CODES = {
    # Source: WHO ICD-11 MMS 2026-01 Simple Tabulation.
    # Keys are normalized values from data/matedata.csv final_diagnosis.
    "benign keratotic (sk, lentigo)": (
        "2F21.0",
        "Seborrhoeic keratosis",
    ),
    "ak": (
        "EK90.0",
        "Actinic keratosis",
    ),
    "bcc": (
        "2C32",
        "Basal cell carcinoma of skin",
    ),
    "scc": (
        "2C31",
        "Squamous cell carcinoma of skin",
    ),
    "other benign": (
        "2F2Y",
        "Other specified benign cutaneous neoplasms",
    ),
    "benign naevus": (
        "2F20.Z",
        "Melanocytic naevus, unspecified",
    ),
    "dermatofibroma": (
        "2F23.0",
        "Dermatofibroma",
    ),
    "melanoma": (
        "2C30",
        "Melanoma of skin",
    ),
    "other malignant": (
        "2C3Y",
        "Other specified malignant neoplasms of skin",
    ),
    "vascular lesion": (
        "2E81.Z",
        "Benign vascular neoplasms, unspecified",
    ),
}


@dataclass
class ConversionStats:
    total: int = 0
    success: int = 0
    failed: int = 0
    skipped: int = 0


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(asctime)s - %(levelname)s - %(message)s")


def clean_text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def row_value(row: Dict[str, str], key: str) -> str:
    return clean_text(row.get(CSV_COLUMNS[key], ""))


def normalize_key(value: str) -> str:
    return " ".join(clean_text(value).lower().replace("\u2013", "-").split())


def yes_no_unknown_code(value: str) -> str:
    text = normalize_key(value)
    if text in {"yes", "y"}:
        return "Y"
    if text in {"no", "n", "none", "none of the above"}:
        return "N"
    if text in {"unknown", "don't know", "dont know", ""}:
        return "None"
    return clean_text(value) or "None"


def change_code(value: str) -> str:
    text = normalize_key(value)
    if text in {"yes", "y"}:
        return "Y"
    if text in {"no", "n", "none", "none of the above"}:
        return "N"
    return "U"


def total_cases_code(value: str, related_yes_no: str = "") -> str:
    text = normalize_key(value)
    if text in {"1", "2"}:
        return text
    if text in {">2", "greater than 2", "more than 2"}:
        return "3"
    if yes_no_unknown_code(related_yes_no) == "Y" and not text:
        return "0"
    return "0"


def first_matching_code(value: str, mapping: Dict[str, TypingSequence[str]]) -> Optional[TypingSequence[str]]:
    text = normalize_key(value)
    for key, code in mapping.items():
        if key in text:
            return code
    return None


def split_multi_value(value: str) -> List[str]:
    text = clean_text(value)
    if not text:
        return []
    return [part.strip() for part in text.replace(";", ",").split(",") if part.strip()]


def code_item(
    code_value: str,
    code_meaning: str,
    coding_scheme: str = "",
    standard_meaning: str = "",
) -> Dataset:
    """Create a sample-compatible code item.

    The HIC reference DICOMs flatten items to CodeValue/CodeMeaning. We also
    add CodingSchemeDesignator when known, because the DICOM Code Sequence
    Macro requires it for strict code semantics.
    """
    item = Dataset()
    item.CodeValue = clean_text(code_value) or "None"
    if coding_scheme:
        item.CodingSchemeDesignator = coding_scheme
    item.CodeMeaning = clean_text(code_meaning)
    if standard_meaning:
        item.MappingResource = "DCMR"
        item.ContextIdentifier = ""
    return item


def dicom_date_time(value: str = "") -> tuple[str, str]:
    text = clean_text(value)
    if not text:
        now = datetime.now()
        return now.strftime("%Y%m%d"), now.strftime("%H%M%S")

    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%d/%m/%Y %H:%M"):
        try:
            dt = datetime.strptime(text, fmt)
            return dt.strftime("%Y%m%d"), dt.strftime("%H%M%S")
        except ValueError:
            pass

    logger.warning("Could not parse date/time value %r; using current date/time", text)
    now = datetime.now()
    return now.strftime("%Y%m%d"), now.strftime("%H%M%S")


def patient_name(row: Dict[str, str], study_id: str) -> str:
    given = clean_text(row.get("Other Name"))
    surname = clean_text(row.get("Surname"))
    if given or surname:
        return f"{surname}^{given}".strip("^")
    return f"Patient_{study_id}"


def patient_sex(row: Dict[str, str]) -> str:
    sex = normalize_key(row.get("Sex", ""))
    if sex in {"male", "m"}:
        return "M"
    if sex in {"female", "f"}:
        return "F"
    return "O"


def format_patient_age(age_value: str) -> Optional[str]:
    text = clean_text(age_value)
    if not text:
        return None
    try:
        return f"{int(float(text)):03d}Y"
    except ValueError:
        return text[:4]


def ethnic_group_value(value: str) -> Optional[str]:
    text = normalize_key(value)
    if not text:
        return None
    return ETHNIC_GROUP_CODES.get(text, text.upper().replace(" ", ""))


def final_diagnosis_code(value: str) -> tuple[str, str]:
    text = normalize_key(value)
    if text in DIAGNOSIS_ICD11_CODES:
        return DIAGNOSIS_ICD11_CODES[text]
    logger.warning(
        "No ICD-11 mapping configured for final diagnosis %r; storing UNKNOWN CodeValue",
        value,
    )
    return "UNKNOWN", "Unknown final diagnosis"


class MetadataTable:
    def __init__(self, csv_path: Path) -> None:
        self.csv_path = csv_path
        self.rows: Dict[str, Dict[str, str]] = {}
        self._load()

    def _load(self) -> None:
        with self.csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                study_id = clean_text(row.get("study_id"))
                if study_id:
                    self.rows[study_id] = row
        logger.info("Loaded %d metadata rows from %s", len(self.rows), self.csv_path)

    def get(self, study_id: str) -> Optional[Dict[str, str]]:
        return self.rows.get(study_id)


class DermDICOMConverter:
    def __init__(
        self,
        output_dir: Path,
        temp_dir: Path,
        jpeg_quality: int = 95,
        use_png: bool = False,
        dermoscopic_sop_class: bool = False,
    ) -> None:
        self.output_dir = output_dir
        self.temp_dir = temp_dir
        self.jpeg_quality = jpeg_quality
        self.use_png = use_png
        self.sop_class_uid = (
            DERMOSCOPIC_PHOTOGRAPHY_STORAGE if dermoscopic_sop_class else SECONDARY_CAPTURE_STORAGE
        )
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def _create_file_meta(self) -> FileMetaDataset:
        file_meta = FileMetaDataset()
        file_meta.MediaStorageSOPClassUID = self.sop_class_uid
        file_meta.MediaStorageSOPInstanceUID = generate_uid()
        file_meta.TransferSyntaxUID = ExplicitVRLittleEndian if self.use_png else JPEGBaseline8Bit
        file_meta.ImplementationClassUID = "1.2.826.0.1.3680043.8.498.1"
        file_meta.ImplementationVersionName = "DERM_DICOM_1"
        return file_meta

    def _convert_to_intermediate(self, image_path: Path, study_id: str) -> Path:
        with Image.open(image_path) as img:
            if img.mode != "RGB":
                img = img.convert("RGB")

            if self.use_png:
                output_path = self.temp_dir / f"{study_id}.png"
                img.save(output_path, "PNG", compress_level=9)
            else:
                output_path = self.temp_dir / f"{study_id}.jpg"
                img.save(output_path, "JPEG", quality=self.jpeg_quality, subsampling="4:2:2")

        return output_path

    def _add_standard_metadata(self, ds: Dataset, row: Dict[str, str], study_id: str) -> None:
        study_date, study_time = dicom_date_time(row.get("Date of Image", ""))
        content_date, content_time = datetime.now().strftime("%Y%m%d"), datetime.now().strftime("%H%M%S.%f")

        ds.SpecificCharacterSet = "ISO_IR 192"
        ds.StudyDate = study_date
        ds.StudyTime = study_time
        ds.ContentDate = content_date
        ds.ContentTime = content_time
        ds.AccessionNumber = clean_text(row.get("Job Number")) or study_id

        ds.PatientID = clean_text(row.get("Patient ID")) or study_id
        ds.PatientName = patient_name(row, study_id)
        birth_date = clean_text(row.get("Date of Birth"))
        if birth_date:
            parsed_birth, _ = dicom_date_time(birth_date)
            ds.PatientBirthDate = parsed_birth
        age = format_patient_age(row_value(row, "age"))
        if age:
            ds.PatientAge = age
        ds.PatientSex = patient_sex(row)

        ethnic = ethnic_group_value(row_value(row, "ethnic_group"))
        if ethnic:
            ds.EthnicGroup = ethnic

        ds.StudyInstanceUID = generate_uid()
        ds.SeriesInstanceUID = generate_uid()
        ds.StudyID = study_id[:16]
        lesion_number = row_value(row, "lesion_number") or "1"
        ds.SeriesNumber = int(lesion_number) if lesion_number.isdigit() else 1
        ds.InstanceNumber = 1
        ds.SeriesDescription = f"Lesion {lesion_number} Dermoscopy"
        ds.StudyDescription = f"Dermoscopic image - {study_id}"
        ds.Modality = "DMS"
        ds.ConversionType = "WSD"
        ds.InstitutionName = clean_text(row.get("Site Location")) or "Dermatology Department"
        ds.ReferringPhysicianName = clean_text(row.get("Referring Physician")) or ""
        ds.PatientOrientation = ""

        laterality = LATERALITY_CODES.get(clean_text(row_value(row, "laterality")).upper(), "U")
        ds.Laterality = laterality

        location = clean_text(row_value(row, "body_location")).upper()
        location_code = ANATOMICAL_LOCATION_CODES.get(location)
        if location_code:
            ds.AnatomicRegionSequence = Sequence(
                [code_item(location_code[0], location_code[2], location_code[1])]
            )

        exact_location = row_value(row, "exact_location")
        if exact_location:
            ds.BodyPartExamined = exact_location[:16].upper().replace(" ", "_")

    def _build_acquisition_context(self, row: Dict[str, str]) -> Sequence:
        items: List[Dataset] = []

        skin_code = first_matching_code(row_value(row, "skin_type"), FITZPATRICK_CODES)
        if skin_code:
            items.append(code_item(skin_code[0], "FitzpatrickSkinType", skin_code[1], skin_code[2]))

        history_melanoma = row_value(row, "history_melanoma")
        items.append(
            code_item(
                "321000119108" if yes_no_unknown_code(history_melanoma) == "Y" else "None",
                "PreviousHistoryOfSkinMalignantMelanoma",
                "SCT" if yes_no_unknown_code(history_melanoma) == "Y" else "",
            )
        )
        items.append(
            code_item(
                total_cases_code(row_value(row, "melanoma_count"), history_melanoma),
                "PreviousHistoryOfSkinMalignantMelanomaTotalNoCases",
                "DCM",
            )
        )

        family_history = row_value(row, "family_history_melanoma")
        items.append(
            code_item(
                yes_no_unknown_code(family_history),
                "FamilyHistoryOfSkinMalignantMelanoma",
            )
        )
        items.append(
            code_item(
                total_cases_code(row_value(row, "family_melanoma_count"), family_history),
                "FamilyHistoryOfSkinMalignantMelanomaTotalNoCases",
                "DCM",
            )
        )

        history_non_melanoma = row_value(row, "history_non_melanoma")
        items.append(
            code_item(
                "428053000" if yes_no_unknown_code(history_non_melanoma) == "Y" else "None",
                "PreviousHistoryOfSkinNonMalignantMelanoma",
                "SCT" if yes_no_unknown_code(history_non_melanoma) == "Y" else "",
            )
        )
        items.append(
            code_item(
                total_cases_code(row_value(row, "non_melanoma_count"), history_non_melanoma),
                "PreviousHistoryOfSkinNonMalignantMelanomaTotalNoCases",
                "DCM",
            )
        )

        return Sequence(items)

    def _build_assessed_attribute_values(self, row: Dict[str, str]) -> Sequence:
        items: List[Dataset] = []

        symptoms = split_multi_value(row_value(row, "symptoms"))
        if not symptoms or any(normalize_key(v) == "none of the above" for v in symptoms):
            items.append(code_item("None", "SymptomOfLesion"))
        else:
            for symptom in symptoms:
                if normalize_key(symptom) in {"other", "unknown"}:
                    items.append(code_item(clean_text(symptom), "SymptomOfLesion"))
                else:
                    items.append(code_item(clean_text(symptom), "SymptomOfLesion"))

        items.append(code_item(change_code(row_value(row, "size_change")), "ChangeToLesionSize"))
        items.append(code_item(change_code(row_value(row, "shape_change")), "ChangeToLesionShape"))
        items.append(code_item(change_code(row_value(row, "colour_change")), "ChangeToLesionColour"))

        exam_values = split_multi_value(row_value(row, "lesion_exam"))
        matched_exam = False
        for exam in exam_values:
            code = LESION_PALPATION_CODES.get(normalize_key(exam))
            if code:
                items.append(code_item(code[0], "LesionPalpationFindings", code[1], code[2]))
                matched_exam = True
        if not matched_exam:
            items.append(code_item("None", "LesionPalpationFindings"))

        procedure_values = split_multi_value(row_value(row, "previous_procedures"))
        matched_procedure = False
        for procedure in procedure_values:
            code = PREVIOUS_SKIN_PROCEDURE_CODES.get(normalize_key(procedure))
            if code:
                items.append(code_item(code[0], "PreviousSkinProcedures", code[1], code[2]))
                matched_procedure = True
        if not matched_procedure:
            items.append(code_item("None", "PreviousSkinProcedures"))

        items.append(code_item(row_value(row, "diagnosis_stage") or "Final", "DiagnosisStage"))
        return Sequence(items)

    def _add_dermoscopy_metadata(self, ds: Dataset, row: Dict[str, str]) -> None:
        ds.AcquisitionContextSequence = self._build_acquisition_context(row)
        ds.AssessedAttributeValueSequence = self._build_assessed_attribute_values(row)

        final_diagnosis = row_value(row, "final_diagnosis")
        diagnosis_code, diagnosis_title = final_diagnosis_code(final_diagnosis)
        ds.ConceptNameCodeSequence = Sequence(
            [code_item(diagnosis_code, diagnosis_title, "ICD11")]
        )

    def _add_pixel_data(self, ds: Dataset, image_path: Path) -> None:
        with Image.open(image_path) as img:
            if img.mode != "RGB":
                img = img.convert("RGB")
            width, height = img.size

            ds.SamplesPerPixel = 3
            ds.PlanarConfiguration = 0
            ds.PhotometricInterpretation = "RGB" if self.use_png else "YBR_FULL_422"
            ds.NumberOfFrames = "1"
            ds.Rows = height
            ds.Columns = width
            ds.BitsAllocated = 8
            ds.BitsStored = 8
            ds.HighBit = 7
            ds.PixelRepresentation = 0
            ds.LossyImageCompression = "00" if self.use_png else "01"
            if not self.use_png:
                ds.LossyImageCompressionMethod = "ISO_10918_1"

            if self.use_png:
                pixels = np.array(img)
                if pixels.dtype != np.uint8:
                    pixels = pixels.astype(np.uint8)
                ds.PixelData = pixels.tobytes()
            else:
                ds.PixelData = encapsulate([image_path.read_bytes()])

    def create_dataset(self, intermediate_image: Path, row: Dict[str, str], study_id: str) -> Dataset:
        ds = Dataset()
        ds.file_meta = self._create_file_meta()
        ds.SOPClassUID = ds.file_meta.MediaStorageSOPClassUID
        ds.SOPInstanceUID = ds.file_meta.MediaStorageSOPInstanceUID

        self._add_standard_metadata(ds, row, study_id)
        self._add_dermoscopy_metadata(ds, row)
        self._add_pixel_data(ds, intermediate_image)

        ds.Manufacturer = "Dermatology Clinic"
        ds.ManufacturerModelName = "Dermatoscope"
        ds.SoftwareVersions = "Derm_DICOM_Converter 1.0"
        return ds

    def convert(self, image_path: Path, row: Dict[str, str], study_id: str) -> Path:
        intermediate = self._convert_to_intermediate(image_path, study_id)
        ds = self.create_dataset(intermediate, row, study_id)
        output_path = self.output_dir / f"{study_id}.dcm"
        ds.save_as(output_path, enforce_file_format=True)
        logger.info("Created %s", output_path)
        return output_path


def discover_images(input_dir: Path) -> List[Path]:
    extensions = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
    images: List[Path] = []
    for path in sorted(input_dir.iterdir()):
        if not path.is_file():
            continue
        if path.suffix.lower() not in extensions and path.suffix != "":
            continue
        try:
            with Image.open(path) as img:
                img.verify()
            images.append(path)
        except Exception:
            logger.warning("Skipping %s: not a readable image", path.name)
    return images


def run_batch(args: argparse.Namespace) -> ConversionStats:
    metadata = MetadataTable(args.metadata_csv)
    converter = DermDICOMConverter(
        output_dir=args.output_dir,
        temp_dir=args.temp_dir,
        jpeg_quality=args.jpeg_quality,
        use_png=args.use_png,
        dermoscopic_sop_class=args.dermoscopic_sop_class,
    )

    images = discover_images(args.input_dir)
    stats = ConversionStats(total=len(images))
    manifest: List[Dict[str, Any]] = []
    logger.info("Found %d image(s) in %s", len(images), args.input_dir)

    for image_path in images:
        study_id = image_path.stem if image_path.suffix else image_path.name
        row = metadata.get(study_id)
        if not row:
            logger.warning("No metadata row found for image %s", image_path.name)
            stats.skipped += 1
            manifest.append({"study_id": study_id, "source_file": str(image_path), "status": "missing_metadata"})
            continue

        try:
            output_path = converter.convert(image_path, row, study_id)
            stats.success += 1
            manifest.append(
                {
                    "study_id": study_id,
                    "source_file": str(image_path),
                    "output_file": str(output_path),
                    "status": "converted",
                }
            )
        except Exception as exc:
            logger.exception("Failed to convert %s: %s", image_path, exc)
            stats.failed += 1
            manifest.append(
                {"study_id": study_id, "source_file": str(image_path), "status": "failed", "error": str(exc)}
            )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output_dir / "derm_dicom_conversion_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    logger.info("Wrote manifest %s", manifest_path)
    return stats


def parse_args(argv: Optional[Iterable[str]] = None) -> argparse.Namespace:
    base_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Convert dermoscopy images to HIC/DICOM metadata layout.")
    parser.add_argument("--input-dir", type=Path, default=base_dir / "data" / "dermatoscopic")
    parser.add_argument("--metadata-csv", type=Path, default=base_dir / "data" / "matedata.csv")
    parser.add_argument("--output-dir", type=Path, default=base_dir / "output_derm_dicom")
    parser.add_argument("--temp-dir", type=Path, default=base_dir / "temp_derm_dicom_images")
    parser.add_argument("--jpeg-quality", type=int, default=95)
    parser.add_argument("--use-png", action="store_true", help="Write uncompressed RGB DICOM pixel data.")
    parser.add_argument(
        "--dermoscopic-sop-class",
        action="store_true",
        help="Use Dermoscopic Photography Image Storage SOP Class instead of sample-compatible Secondary Capture.",
    )
    parser.add_argument("--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv: Optional[Iterable[str]] = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)

    if not args.input_dir.exists():
        logger.error("Input directory not found: %s", args.input_dir)
        return 1
    if not args.metadata_csv.exists():
        logger.error("Metadata CSV not found: %s", args.metadata_csv)
        return 1

    stats = run_batch(args)
    logger.info(
        "Conversion complete: total=%d success=%d failed=%d skipped=%d",
        stats.total,
        stats.success,
        stats.failed,
        stats.skipped,
    )
    return 0 if stats.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
