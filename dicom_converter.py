"""
Main DICOM converter module.
Handles the conversion of dermatoscopic images to DICOM format.
Supports flexible metadata configuration and JPEG compression.
"""
import json
import csv
import io
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
import logging

import numpy as np
from PIL import Image
import pydicom
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import generate_uid

from config import Config
from private_dicom_dict import register_private_dictionary, FIELD_TO_TAG


# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def _to_sh_compliant(value: Any, field_name: str = 'StudyID') -> str:
    """Return a DICOM SH-compliant string (max 16 chars)."""
    text = str(value).strip() if value is not None else ''
    if len(text) > 16:
        truncated = text[:16]
        logger.warning(
            "%s exceeds SH max length (16): '%s' (len=%d). Truncating to '%s'.",
            field_name,
            text,
            len(text),
            truncated,
        )
        return truncated
    return text

# Register private tag dictionary (execute once when module loads)
register_private_dictionary()


class MetadataExtractor:
    """Extracts metadata from CSV and maps it to image files based on configuration."""

    def __init__(self, csv_path: Path, config: Config = None):
        """
        Initialize the metadata extractor.

        Args:
            csv_path: Path to the metadata CSV file
            config: Configuration object for field mapping
        """
        self.csv_path = csv_path
        self.config = config or Config()
        self.metadata_dict: Dict[str, Dict[str, Any]] = {}
        self._load_metadata()

    def _load_metadata(self) -> None:
        """Load metadata from CSV file into a dictionary based on configuration."""
        logger.info(f"Loading metadata from {self.csv_path}")
        try:
            # First, read CSV headers to detect available columns
            with open(self.csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                csv_headers = set(reader.fieldnames or [])
                logger.info(f"Found CSV columns: {sorted(csv_headers)}")

            # Get required fields from config
            all_field_configs = self.config.get_required_fields()

            # Filter to only include fields that exist in CSV
            field_configs = []
            for field_config in all_field_configs:
                csv_column = field_config['csv_column']
                if csv_column in csv_headers:
                    field_configs.append(field_config)
                elif not field_config.get('required', False):
                    # Optional field not found - skip silently
                    pass
                else:
                    logger.warning(f"Required field '{csv_column}' not found in CSV")

            logger.info(f"Using {len(field_configs)} fields from config")

            # Now load metadata with filtered fields
            with open(self.csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    study_id = row.get('study_id', '').strip()
                    if study_id:
                        # Extract fields based on configuration
                        metadata = {}
                        for field_config in field_configs:
                            csv_column = field_config['csv_column']
                            dicom_tag = field_config['dicom_tag']
                            required = field_config.get('required', False)

                            value = row.get(csv_column, '').strip()
                            if required and not value:
                                logger.warning(f"Required field '{csv_column}' is empty for study {study_id}")

                            metadata[dicom_tag] = value

                        self.metadata_dict[study_id] = metadata

            logger.info(f"Loaded {len(self.metadata_dict)} metadata entries with {len(field_configs)} fields each")
        except Exception as e:
            logger.error(f"Error loading metadata: {e}")
            raise

    def get_metadata_for_study(self, study_id: str) -> Optional[Dict[str, Any]]:
        """
        Get metadata for a specific study ID.

        Args:
            study_id: The study ID to look up

        Returns:
            Dictionary containing metadata or None if not found
        """
        return self.metadata_dict.get(study_id)

    def get_all_metadata(self) -> Dict[str, Dict[str, Any]]:
        """Get all loaded metadata."""
        return self.metadata_dict


class DICOMConverter:
    """Converts dermatoscopic images to DICOM format with high-quality JPEG."""

    def __init__(self, output_dir: Path, temp_dir: Path = None, config: Config = None):
        """
        Initialize the DICOM converter.

        Args:
            output_dir: Directory to save DICOM files
            temp_dir: Temporary directory for intermediate files
            config: Configuration object for compression settings
        """
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.config = config or Config()

        # Create temp directory for intermediate files
        if temp_dir is None:
            temp_dir = output_dir.parent / "temp_images"
        self.temp_dir = temp_dir
        self.temp_dir.mkdir(parents=True, exist_ok=True)

        # Check compression settings
        compression_config = self.config.get_compression_settings()
        self.use_png = compression_config.get('use_intermediate_png', False)
        self.jpeg_quality = compression_config.get('jpeg_quality', 98)

        if self.use_png:
            self.png_compression = compression_config.get('png_compression', 9)
            logger.info(f"Using PNG format (compression level: {self.png_compression})")
            logger.info("Color mode: Lossless RGB")
        else:
            logger.info(f"Using JPEG format (quality: {self.jpeg_quality})")
            logger.info("Color mode: High-quality JPEG (minimal loss)")

    def _get_vr_for_field(self, field_name: str, value: Any = None) -> str:
        """
        Get appropriate DICOM VR (Value Representation) based on field name and value.

        Args:
            field_name: Private field name
            value: Field value (for validation)

        Returns:
            DICOM VR code
        """
        # Integer fields use IS (Integer String) - but if value is not a pure integer, use LO
        integer_fields = {
            'lesion_number',
            'melanoma_count',
            'non_melanoma_count',
            'referral_lesion_count',
        }

        if field_name in integer_fields and value is not None:
            # Check if value is a valid integer
            str_value = str(value).strip()
            # Try to convert to integer
            try:
                int(str_value)
                return 'IS'
            except ValueError:
                # Not a valid integer, use LO
                logger.warning(f"Field '{field_name}' has non-integer value '{value}', using LO VR instead of IS")
                return 'LO'
        elif field_name in integer_fields:
            return 'IS'
        else:
            return 'LO'  # Long String (default)

    def convert_to_intermediate(self, image_path: Path, study_id: str) -> Path:
        """
        Convert an image to intermediate format (PNG or high-quality JPEG).

        Args:
            image_path: Path to the source image
            study_id: Study ID for naming the output file

        Returns:
            Path to the created intermediate file
        """
        try:
            # Open and convert to RGB
            img = Image.open(image_path)

            # Convert to RGB if not already
            if img.mode != 'RGB':
                img = img.convert('RGB')
                logger.info("Converted %s to RGB", study_id)

            if self.use_png:
                # Save as PNG (lossless)
                output_path = self.temp_dir / f"{study_id}.png"
                img.save(output_path, 'PNG', compress_level=self.png_compression)
                logger.info(f"Created RGB PNG: {output_path}")
            else:
                # Save as JPEG with 4:2:2 subsampling for YBR_FULL_422
                output_path = self.temp_dir / f"{study_id}.jpg"
                img.save(output_path, 'JPEG', quality=self.jpeg_quality, subsampling='4:2:2')
                logger.info(f"Created YBR_FULL_422 JPEG (quality={self.jpeg_quality}, subsampling=4:2:2): {output_path}")

            return output_path

        except Exception as e:
            logger.error(f"Error converting {image_path}: {e}")
            raise

    def _create_file_meta(self) -> FileMetaDataset:
        """
        Create DICOM file meta information with appropriate transfer syntax.

        Returns:
            FileMetaDataset with standard DICOM metadata
        """
        file_meta = FileMetaDataset()
        file_meta.MediaStorageSOPClassUID = self.config.sop_class_uid
        file_meta.MediaStorageSOPInstanceUID = generate_uid()

        # Choose transfer syntax based on intermediate format
        if self.use_png:
            # PNG: Use uncompressed to preserve quality
            file_meta.TransferSyntaxUID = self.config.transfer_syntax_uncompressed
        else:
            # JPEG: Use JPEG transfer syntax
            file_meta.TransferSyntaxUID = self.config.transfer_syntax_jpeg_lossy

        return file_meta

    def _create_dicom_dataset(
        self,
        image_path: Path,
        metadata: Dict[str, Any]
    ) -> Dataset:
        """
        Create a DICOM dataset from an intermediate image and metadata.

        Args:
            image_path: Path to the intermediate image (PNG or JPEG)
            metadata: Dictionary containing metadata fields (dicom_tag -> value)

        Returns:
            Complete DICOM Dataset
        """
        # Load image to get dimensions
        img = Image.open(image_path)

        # Ensure we're in RGB mode
        if img.mode != 'RGB':
            logger.warning(f"Image {image_path} is not in RGB mode, converting...")
            img = img.convert('RGB')

        # Get image dimensions
        width, height = img.size

        # Create DICOM dataset
        ds = Dataset()
        ds.file_meta = self._create_file_meta()
        ds.SpecificCharacterSet = "ISO_IR 192"

        # Private block configuration
        private_block = self.config.private_block  # 0x0009
        private_creator = 'DERM1'  # Private creator identifier

        # Add Private Creator
        ds.add_new((private_block, 0x0010), 'LO', private_creator)

        # Process all metadata entries
        for dicom_tag, value in metadata.items():
            if not value:  # Skip empty values
                continue

            # Handle different DICOM tag types
            if dicom_tag == 'PatientID':
                ds.PatientID = value
                ds.PatientName = f"Patient_{value}"

            elif dicom_tag == 'PatientAge':
                # Format age for DICOM (3-digit format: e.g., 080Y for 80 years)
                age_str = str(value).strip()
                try:
                    age_int = int(age_str)
                    ds.PatientAge = f"{age_int:03d}Y"
                except ValueError:
                    ds.PatientAge = age_str

            elif dicom_tag == 'PatientSex':
                ds.PatientSex = value

            elif dicom_tag.startswith('private:'):
                # Extract the private tag name (remove 'private:' prefix)
                private_tag_name = dicom_tag.split(':', 1)[1]

                # Find tag number mapping
                if private_tag_name in FIELD_TO_TAG:
                    element_number = FIELD_TO_TAG[private_tag_name]

                    # Calculate actual tag: Private Creator at 0x0010, data at 0x1000+
                    # Tag format: (group, 0x1000 | element_number)
                    actual_element = 0x1000 | element_number

                    # Determine VR based on field type and value
                    vr = self._get_vr_for_field(private_tag_name, value)

                    # Add private tag
                    str_value = str(value)
                    ds.add_new((private_block, actual_element), vr, str_value)
                    logger.debug(f"Added private tag ({private_block:04X},{actual_element:04X}) [{private_creator}] {private_tag_name}: {str_value}")
                else:
                    logger.warning(f"No tag mapping for private field: {private_tag_name}")

        # Set patient sex if not in metadata
        if not hasattr(ds, 'PatientSex'):
            ds.PatientSex = "O"

        # Get study_id for description
        study_id = metadata.get('PatientID', metadata.get('private:study_id', ''))

        # Get diagnosis and lesion number for description
        diagnosis = metadata.get('private:final_diagnosis', 'N/A')
        lesion_number = metadata.get('private:lesion_number', '1')

        # Study Information
        ds.StudyID = _to_sh_compliant(study_id, 'StudyID')
        ds.StudyDate = datetime.now().strftime("%Y%m%d")
        ds.StudyTime = datetime.now().strftime("%H%M%S")
        ds.StudyDescription = f"Lesion {lesion_number} - {diagnosis}"
        ds.StudyInstanceUID = generate_uid()

        # Series Information
        ds.SeriesNumber = 1
        ds.SeriesDescription = "Dermatoscopic Image"
        ds.Modality = "XC"  # External-camera Photography
        ds.SeriesInstanceUID = generate_uid()
        ds.InstanceNumber = 1

        # SOP Instance UID (Required: Unique instance identifier)
        ds.SOPInstanceUID = ds.file_meta.MediaStorageSOPInstanceUID
        ds.SOPClassUID = self.config.sop_class_uid

        # Image Information
        ds.SamplesPerPixel = 3
        ds.PlanarConfiguration = 0
        # Set PhotometricInterpretation based on format
        if self.use_png:
            ds.PhotometricInterpretation = "RGB"  # PNG uses RGB
        else:
            ds.PhotometricInterpretation = "YBR_FULL_422"  # JPEG uses YCbCr
        ds.Rows = height
        ds.Columns = width
        ds.BitsAllocated = 8
        ds.BitsStored = 8
        ds.HighBit = 7
        ds.PixelRepresentation = 0

        # Add pixel data based on format
        if self.use_png:
            # PNG: Uncompressed RGB pixels
            img_array = np.array(img)
            if img_array.dtype != np.uint8:
                img_array = img_array.astype(np.uint8)
            ds.PixelData = img_array.tobytes()
        else:
            # JPEG: Encapsulate JPEG bytes
            with open(image_path, 'rb') as f:
                jpeg_bytes = f.read()
            from pydicom.encaps import encapsulate
            ds.PixelData = encapsulate([jpeg_bytes])

        # Equipment Information
        ds.Manufacturer = self.config.manufacturer
        ds.ManufacturerModelName = self.config.manufacturer_model
        ds.SoftwareVersions = self.config.software_versions
        ds.InstitutionName = self.config.institution_name
        ds.InstitutionalDepartmentName = "Dermatology"

        return ds

    def convert_to_dicom(
        self,
        image_path: Path,
        metadata: Dict[str, Any]
    ) -> Path:
        """
        Convert an image to DICOM format.

        Args:
            image_path: Path to the source image
            metadata: Dictionary containing metadata fields (dicom_tag -> value)

        Returns:
            Path to the created DICOM file
        """
        try:
            # Get study_id from metadata
            study_id = metadata.get('PatientID', 'unknown')

            # Step 1: Convert to intermediate format
            format_name = "PNG" if self.use_png else f"JPEG (quality={self.jpeg_quality})"
            logger.info(f"Step 1: Converting {study_id} to {format_name}...")
            intermediate_path = self.convert_to_intermediate(image_path, study_id)

            # Step 2: Create DICOM from intermediate
            logger.info(f"Step 2: Converting {study_id} to DICOM...")
            ds = self._create_dicom_dataset(intermediate_path, metadata)

            # Generate output filename
            output_filename = f"{study_id}.dcm"
            output_path = self.output_dir / output_filename

            # Save DICOM file
            ds.save_as(output_path, enforce_file_format=True)

            # Get file size for logging
            file_size_mb = output_path.stat().st_size / (1024 * 1024)
            logger.info(f"Created DICOM file: {output_path} ({file_size_mb:.2f} MB)")

            return output_path

        except Exception as e:
            logger.error(f"Error converting {image_path} to DICOM: {e}")
            raise


class BatchProcessor:
    """Batch processes images to DICOM format with flexible configuration."""

    def __init__(
        self,
        input_dir: Path,
        output_dir: Path,
        metadata_csv: Path,
        json_output: Path,
        config: Config = None
    ):
        """
        Initialize the batch processor.

        Args:
            input_dir: Directory containing source images
            output_dir: Directory for DICOM output
            metadata_csv: Path to metadata CSV file
            json_output: Path for intermediate JSON file
            config: Configuration object
        """
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.metadata_csv = metadata_csv
        self.json_output = json_output
        self.config = config or Config()
        self.extractor = MetadataExtractor(metadata_csv, self.config)
        self.converter = DICOMConverter(output_dir, config=self.config)

    def discover_images(self) -> List[Path]:
        """
        Discover all images in the input directory.

        Returns:
            List of image file paths
        """
        logger.info(f"Scanning {self.input_dir} for images...")
        image_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.tif', '.tiff'}

        # Get all files (even without extension)
        all_files = []
        for item in self.input_dir.iterdir():
            if item.is_file():
                # Check if it has a valid extension or no extension
                if item.suffix.lower() in image_extensions or item.suffix == '':
                    # Try to open as image to verify
                    try:
                        with Image.open(item) as img:
                            img.verify()
                            all_files.append(item)
                    except Exception:
                        logger.warning(f"Skipping {item.name}: not a valid image")

        logger.info(f"Found {len(all_files)} valid images")
        return sorted(all_files)

    def extract_metadata_batch(
        self,
        image_files: List[Path]
    ) -> List[Dict[str, Any]]:
        """
        Extract metadata for all images and save to JSON.

        Args:
            image_files: List of image file paths

        Returns:
            List of dictionaries containing file path and metadata
        """
        logger.info("Extracting metadata for all images...")
        results = []

        for image_path in image_files:
            study_id = image_path.name
            metadata = self.extractor.get_metadata_for_study(study_id)

            if metadata:
                result = {
                    'source_file': str(image_path),
                    'study_id': study_id,
                    'metadata': metadata,
                    'status': 'ready'
                }
                results.append(result)
                logger.info("Found metadata for %s", study_id)
            else:
                result = {
                    'source_file': str(image_path),
                    'study_id': study_id,
                    'status': 'missing_metadata'
                }
                results.append(result)
                logger.warning("Missing metadata for %s", study_id)

        # Save to JSON
        self.json_output.parent.mkdir(parents=True, exist_ok=True)
        with open(self.json_output, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)

        logger.info(f"Saved extracted metadata to {self.json_output}")
        return results

    def convert_batch(
        self,
        metadata_list: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Convert all images to DICOM format.

        Args:
            metadata_list: List of dictionaries with file and metadata info

        Returns:
            Dictionary with conversion statistics
        """
        stats = {
            'total': len(metadata_list),
            'success': 0,
            'failed': 0,
            'skipped': 0
        }

        logger.info("Starting batch DICOM conversion...")

        for item in metadata_list:
            if item['status'] == 'missing_metadata':
                stats['skipped'] += 1
                continue

            try:
                image_path = Path(item['source_file'])
                # Use metadata dictionary directly from the extracted data
                metadata = item['metadata']

                self.converter.convert_to_dicom(image_path, metadata)
                stats['success'] += 1

            except Exception as e:
                logger.error(f"Failed to convert {item['study_id']}: {e}")
                stats['failed'] += 1

        logger.info(f"Conversion complete: {stats['success']} success, "
                   f"{stats['failed']} failed, {stats['skipped']} skipped")
        return stats


def main():
    """Main execution function."""
    logger.info("=" * 60)
    logger.info("DICOM Converter - Dermatoscopic Images")
    logger.info("=" * 60)

    # Initialize configuration
    config = Config()

    # Log format settings
    compression_config = config.get_compression_settings()
    use_png = compression_config.get('use_intermediate_png', False)

    if use_png:
        png_level = compression_config.get('png_compression', 9)
        logger.info(f"Using PNG intermediate format (compression level: {png_level})")
        logger.info("Color mode: Lossless RGB")
    else:
        jpeg_quality = compression_config.get('jpeg_quality', 98)
        logger.info(f"Using JPEG intermediate format (quality: {jpeg_quality})")
        logger.info("Color mode: High-quality JPEG (minimal color loss)")

    # Log system information
    system_info = Config.get_system_info()
    logger.info(f"Platform: {system_info['platform']} {system_info['platform_release']}")
    logger.info(f"Python: {system_info['python_version']}")

    # Initialize paths
    input_dir = Config.get_input_dir()
    output_dir = Config.get_output_dir()
    metadata_csv = Config.get_metadata_file()
    json_output = Config.get_json_output()

    # Validate inputs
    if not input_dir.exists():
        logger.error(f"Input directory not found: {input_dir}")
        return

    if not metadata_csv.exists():
        logger.error(f"Metadata CSV not found: {metadata_csv}")
        return

    # Create processor with config
    processor = BatchProcessor(input_dir, output_dir, metadata_csv, json_output, config)

    # Step 1: Discover images
    image_files = processor.discover_images()

    if not image_files:
        logger.warning("No images found in input directory")
        return

    # Step 2: Extract metadata
    metadata_list = processor.extract_metadata_batch(image_files)

    # Step 3: Convert to DICOM
    stats = processor.convert_batch(metadata_list)

    # Final summary
    logger.info("=" * 60)
    logger.info("Conversion Summary:")
    logger.info(f"  Total images: {stats['total']}")
    logger.info(f"  Successfully converted: {stats['success']}")
    logger.info(f"  Failed: {stats['failed']}")
    logger.info(f"  Skipped: {stats['skipped']}")
    logger.info(f"  Output directory: {output_dir}")
    logger.info(f"  Metadata JSON: {json_output}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
