"""
Configuration module for DICOM converter.
Cross-platform path handling and settings.
"""
import platform
import json
from pathlib import Path
from typing import Dict, Any, List

class Config:
    """Configuration class for DICOM conversion settings."""

    # DICOM Specific Identifiers
    manufacturer = "Dermatology Clinic"
    manufacturer_model = "Dermatoscope v1.0"
    software_versions = "1.0.0"
    institution_name = "Dermatology Department"
    institution_address = "UK"

    # DICOM transfer syntax options
    # Uncompressed: "1.2.840.10008.1.2.1" (Explicit VR Little Endian)
    # JPEG Lossy: "1.2.840.10008.1.2.4.50" (JPEG Baseline)
    # JPEG Lossless: "1.2.840.10008.1.2.4.70" (JPEG Lossless)
    transfer_syntax_uncompressed = "1.2.840.10008.1.2.1"
    transfer_syntax_jpeg_lossy = "1.2.840.10008.1.2.4.50"
    transfer_syntax_jpeg_lossless = "1.2.840.10008.1.2.4.70"

    # Default to JPEG lossy compression for better file size
    transfer_syntax = transfer_syntax_jpeg_lossy

    # DICOM SOP Class UID for Secondary Capture Image Storage
    sop_class_uid = "1.2.840.10008.5.1.4.1.1.7"

    # Private tag block for dermatoscopic data
    private_block = 0x0009

    def __init__(self, config_file: Path = None):
        """
        Initialize configuration.

        Args:
            config_file: Optional path to metadata configuration JSON file
        """
        self._metadata_config = None
        self._config_file = config_file

    @staticmethod
    def get_base_dir() -> Path:
        """Get the base directory of the project."""
        return Path(__file__).parent.absolute()

    @staticmethod
    def _first_existing_path(*paths: Path) -> Path:
        """Return the first existing path, or the first candidate as a default."""
        for path in paths:
            if path.exists():
                return path
        return paths[0]

    @staticmethod
    def get_data_dir() -> Path:
        """Get the data directory used by the sample project layout."""
        return Config.get_base_dir() / "data"

    @staticmethod
    def get_input_dir() -> Path:
        """Get the input directory containing source images."""
        base_dir = Config.get_base_dir()
        return Config._first_existing_path(
            base_dir / "data" / "dermatoscopic",
            base_dir / "dermatoscopic",
        )

    @staticmethod
    def get_output_dir() -> Path:
        """Get the output directory for DICOM files."""
        output_dir = Config.get_base_dir() / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir

    @staticmethod
    def get_metadata_file() -> Path:
        """Get the path to the metadata CSV file."""
        base_dir = Config.get_base_dir()
        return Config._first_existing_path(
            base_dir / "data" / "matedata.csv",
            base_dir / "matedata.csv",
        )

    @staticmethod
    def get_json_output() -> Path:
        """Get the path for the intermediate JSON file."""
        return Config.get_base_dir() / "output" / "extracted_metadata.json"

    @staticmethod
    def get_config_file() -> Path:
        """Get the path to the metadata configuration JSON file."""
        return Path(__file__).parent / "metadata_config.json"

    def load_metadata_config(self) -> Dict[str, Any]:
        """
        Load metadata field configuration from JSON file.

        Returns:
            Dictionary containing metadata field configuration
        """
        if self._metadata_config is None:
            config_file = self._config_file or self.get_config_file()
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    self._metadata_config = json.load(f)
                logging_info = f"Loaded metadata config from {config_file}"
            except Exception as e:
                # Use default hardcoded config if file not found
                self._metadata_config = self._get_default_config()
                logging_info = f"Using default metadata config: {e}"

        return self._metadata_config

    def get_required_fields(self) -> List[Dict[str, Any]]:
        """
        Get list of required metadata fields with auto-detection from CSV.

        This method defines which fields to extract. Only fields that exist
        in the CSV file will be used.

        Returns:
            List of field configuration dictionaries
        """
        return [
            # Standard DICOM fields
            {"csv_column": "study_id", "dicom_tag": "PatientID", "required": True},
            {"csv_column": "patient_age", "dicom_tag": "PatientAge", "required": True},
            {"csv_column": "patient_name", "dicom_tag": "PatientName", "required": False},
            {"csv_column": "patient_gender", "dicom_tag": "PatientSex", "required": False},
            {"csv_column": "patient_birth_date", "dicom_tag": "PatientBirthDate", "required": False},

            # Private fields for dermatoscopic data
            {"csv_column": "lesion_number", "dicom_tag": "private:lesion_number", "required": False},
            {"csv_column": "final_diagnosis", "dicom_tag": "private:final_diagnosis", "required": True},
            {"csv_column": "source_of_final_diagnosis", "dicom_tag": "private:diagnosis_source", "required": False},
            {"csv_column": "Where on your body is the lesion?", "dicom_tag": "private:lesion_body_location", "required": False},

            # Patient demographic and medical history
            {"csv_column": "Ethnic group", "dicom_tag": "private:ethnic_group", "required": False},
            {"csv_column": "Present occupation", "dicom_tag": "private:occupation", "required": False},
            {"csv_column": "Which of the following best describes your skin type?", "dicom_tag": "private:skin_type", "required": False},
            {"csv_column": "Have you ever had a malignant melanoma?", "dicom_tag": "private:history_melanoma", "required": False},
            {"csv_column": "What is the total number of cases of confirmed malignant melanoma?", "dicom_tag": "private:melanoma_count", "required": False},
            {"csv_column": "Has a member of family ever had a malignant melanoma?", "dicom_tag": "private:family_history_melanoma", "required": False},
            {"csv_column": "Have you ever had a non-melanoma skin cancer?", "dicom_tag": "private:history_non_melanoma", "required": False},
            {"csv_column": "What is the total number of cases of confirmed non-melanoma skin cancer?", "dicom_tag": "private:non_melanoma_count", "required": False},

            # Sun exposure and risk factors
            {"csv_column": "Do you have any hobbies that take place outside? (e.g: running, cycling, tennis, gardening)", "dicom_tag": "private:outdoor_hobbies", "required": False},
            {"csv_column": "Have you ever lived somewhere hot and sunny?", "dicom_tag": "private:hot_climate_residence", "required": False},
            {"csv_column": "Have you ever used sun beds?", "dicom_tag": "private:sun_bed_use", "required": False},
            {"csv_column": "Did you ever have severe or blistering sun burn as a child?", "dicom_tag": "private:childhood_sunburn", "required": False},
            {"csv_column": "Have you ever worked outside regularly?", "dicom_tag": "private:outdoor_work", "required": False},

            # Lesion characteristics
            {"csv_column": "Has the lesion changed in colour?", "dicom_tag": "private:lesion_color_change", "required": False},
            {"csv_column": "Has the lesion changed in shape?", "dicom_tag": "private:lesion_shape_change", "required": False},
            {"csv_column": "Has the lesion changed in size?", "dicom_tag": "private:lesion_size_change", "required": False},
            {"csv_column": "Has the lesion changed in the last 3 months?", "dicom_tag": "private:lesion_recent_change", "required": False},
            {"csv_column": "How long have you had this lesion?", "dicom_tag": "private:lesion_duration", "required": False},
            {"csv_column": "Examination of the lesion", "dicom_tag": "private:lesion_examination", "required": False},
            {"csv_column": "Has the lesion had any of the following symptoms?", "dicom_tag": "private:lesion_symptoms", "required": False},
            {"csv_column": "Has this area been treated previously with any of the following?", "dicom_tag": "private:previous_treatment", "required": False},

            # Location and laterality
            {"csv_column": "Exact Location", "dicom_tag": "private:exact_location", "required": False},
            {"csv_column": "Laterality", "dicom_tag": "private:laterality", "required": False},

            # Consent and referrals
            {"csv_column": "I consent to the production of clinical photographs for my medical record", "dicom_tag": "private:consent_clinical_photos", "required": False},
            {"csv_column": "I consent that these images can be used anonymously for teaching and research which may include training (including computer learning) to improve the diagnosis/management of skin conditions", "dicom_tag": "private:consent_research", "required": False},
            {"csv_column": "How many lesions have you been referred for by your GP?", "dicom_tag": "private:referral_lesion_count", "required": False},

            # Immunosuppression
            {"csv_column": "immunosuppressionDo you have a reduced immune system (immunosuppression) due to any of the following:  Organ transplant  Medication (e.g. ciclosporin, chemotherapy, long term steroids, methotrexate, azathioprine, biologics)  Cancer (any type)  Illness (e.g. HIV, Rheumatoid arthritis)", "dicom_tag": "private:immunosuppression", "required": False},

            # Optional additional fields (generic)
            {"csv_column": "lesion_location", "dicom_tag": "private:lesion_location", "required": False},
            {"csv_column": "clinical_notes", "dicom_tag": "private:clinical_notes", "required": False},
            {"csv_column": "image_quality", "dicom_tag": "private:image_quality", "required": False},
            {"csv_column": "comments", "dicom_tag": "private:comments", "required": False},
        ]

    def _get_default_config(self) -> Dict[str, Any]:
        """
        Get default metadata configuration if config file is not found.

        Returns:
            Default configuration dictionary
        """
        return {
            "metadata_fields": [
                {"csv_column": "study_id", "dicom_tag": "PatientID", "required": True},
                {"csv_column": "patient_age", "dicom_tag": "PatientAge", "required": True},
                {"csv_column": "lesion_number", "dicom_tag": "private:lesion_number", "required": True},
                {"csv_column": "final_diagnosis", "dicom_tag": "private:final_diagnosis", "required": True},
                {"csv_column": "source_of_final_diagnosis", "dicom_tag": "private:diagnosis_source", "required": True}
            ],
            "compression_settings": {
                "enabled": True,
                "transfer_syntax": self.transfer_syntax_jpeg_lossy
            }
        }

    def get_metadata_fields(self) -> List[Dict[str, Any]]:
        """
        Get list of metadata field configurations.

        Returns:
            List of field configuration dictionaries
        """
        config = self.load_metadata_config()
        return config.get("metadata_fields", [])

    def get_compression_settings(self) -> Dict[str, Any]:
        """
        Get compression settings.

        Returns:
            Dictionary with compression configuration
        """
        config = self.load_metadata_config()
        return config.get("compression_settings", {"enabled": True})

    def is_compression_enabled(self) -> bool:
        """Check if compression is enabled."""
        return self.get_compression_settings().get("enabled", True)

    def get_transfer_syntax(self) -> str:
        """
        Get the transfer syntax UID to use.

        Returns:
            Transfer syntax UID
        """
        if self.is_compression_enabled():
            compression_syntax = self.get_compression_settings().get("transfer_syntax")
            if compression_syntax:
                return compression_syntax
        return self.transfer_syntax_uncompressed

    @staticmethod
    def is_windows() -> bool:
        """Check if running on Windows."""
        return platform.system() == "Windows"

    @staticmethod
    def is_linux() -> bool:
        """Check if running on Linux."""
        return platform.system() == "Linux"

    @staticmethod
    def is_macos() -> bool:
        """Check if running on macOS."""
        return platform.system() == "Darwin"

    @staticmethod
    def get_system_info() -> Dict[str, Any]:
        """Get system information for logging."""
        return {
            "platform": platform.system(),
            "platform_release": platform.release(),
            "platform_version": platform.version(),
            "architecture": platform.machine(),
            "processor": platform.processor(),
            "python_version": platform.python_version()
        }

# Global config instance
_config_instance = None

def get_config() -> Config:
    """Get global configuration instance."""
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance
