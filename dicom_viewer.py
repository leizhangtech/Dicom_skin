"""
DICOM Viewer - View DICOM images and metadata.
Supports both GUI and text-based viewing.
"""
import sys
import argparse
from pathlib import Path
from typing import Optional, List
import logging
import warnings
from contextlib import contextmanager

try:
    import pydicom
    from pydicom.dataset import Dataset
except ImportError:
    print("Error: pydicom not installed. Run: pip install pydicom")
    sys.exit(1)

try:
    import numpy as np
    from PIL import Image
    import matplotlib.pyplot as plt
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    print("Warning: matplotlib/PIL not installed. GUI viewing disabled.")

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@contextmanager
def suppress_sh_length_warnings():
    """Suppress pydicom SH max-length warnings while reading metadata values."""
    class _SHLengthFilter(logging.Filter):
        def filter(self, record):
            return "maximum length of 16 allowed for VR SH" not in record.getMessage()

    pydicom_logger = logging.getLogger('pydicom')
    log_filter = _SHLengthFilter()
    pydicom_logger.addFilter(log_filter)

    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=r".*maximum length of 16 allowed for VR SH.*",
            category=UserWarning,
        )
        try:
            yield
        finally:
            pydicom_logger.removeFilter(log_filter)


class DICOMViewer:
    """Viewer for DICOM files with image display and metadata inspection."""

    def __init__(self, dicom_path: Path):
        """
        Initialize the DICOM viewer.

        Args:
            dicom_path: Path to DICOM file
        """
        self.dicom_path = Path(dicom_path)
        self.dataset: Optional[Dataset] = None
        self.pixel_array = None
        self.load_dicom()

    def load_dicom(self) -> None:
        """Load DICOM file and extract pixel data."""
        try:
            logger.info(f"Loading DICOM file: {self.dicom_path}")
            # Read with relaxed validation so non-conformant legacy values
            # (e.g., overlong SH fields) don't block inspection workflows.
            original_mode = pydicom.config.settings.reading_validation_mode
            pydicom.config.settings.reading_validation_mode = pydicom.config.IGNORE
            try:
                self.dataset = pydicom.dcmread(self.dicom_path)
            finally:
                pydicom.config.settings.reading_validation_mode = original_mode

            # Try to get pixel data
            try:
                self.pixel_array = self.dataset.pixel_array
                logger.info(f"Pixel data shape: {self.pixel_array.shape}")
            except Exception as e:
                # Some files omit Planar Configuration for color images; default to 0 and retry.
                needs_planar_fix = (
                    not hasattr(self.dataset, 'PlanarConfiguration')
                    and getattr(self.dataset, 'SamplesPerPixel', 1) > 1
                )
                if needs_planar_fix and "Planar Configuration" in str(e):
                    logger.info("Planar Configuration missing; defaulting to 0 and retrying pixel decode.")
                    self.dataset.PlanarConfiguration = 0
                    try:
                        self.pixel_array = self.dataset.pixel_array
                        logger.info(f"Pixel data shape: {self.pixel_array.shape}")
                    except Exception as retry_error:
                        logger.warning(f"Could not extract pixel data after PlanarConfiguration fix: {retry_error}")
                        self.pixel_array = None
                else:
                    logger.warning(f"Could not extract pixel data: {e}")
                    self.pixel_array = None

        except Exception as e:
            logger.error(f"Error loading DICOM file: {e}")
            raise

    def get_file_info(self) -> dict:
        """Get basic file information."""
        file_size_mb = self.dicom_path.stat().st_size / (1024 * 1024)
        return {
            'filename': self.dicom_path.name,
            'file_size_mb': f"{file_size_mb:.2f} MB",
            'transfer_syntax': self.dataset.file_meta.TransferSyntaxUID.name if hasattr(self.dataset, 'file_meta') else 'N/A',
        }

    def get_patient_info(self) -> dict:
        """Extract patient information."""
        info = {}

        # Standard DICOM tags
        if hasattr(self.dataset, 'PatientID'):
            info['Patient ID'] = str(self.dataset.PatientID)
        if hasattr(self.dataset, 'PatientName'):
            info['Patient Name'] = str(self.dataset.PatientName)
        if hasattr(self.dataset, 'PatientAge'):
            info['Patient Age'] = str(self.dataset.PatientAge)
        if hasattr(self.dataset, 'PatientSex'):
            info['Patient Sex'] = str(self.dataset.PatientSex)
        if hasattr(self.dataset, 'PatientBirthDate'):
            info['Birth Date'] = str(self.dataset.PatientBirthDate)

        return info

    def get_study_info(self) -> dict:
        """Extract study information."""
        info = {}

        if hasattr(self.dataset, 'StudyID'):
            info['Study ID'] = str(self.dataset.StudyID)
        if hasattr(self.dataset, 'StudyDate'):
            info['Study Date'] = str(self.dataset.StudyDate)
        if hasattr(self.dataset, 'StudyDescription'):
            info['Study Description'] = str(self.dataset.StudyDescription)
        if hasattr(self.dataset, 'StudyInstanceUID'):
            info['Study Instance UID'] = str(self.dataset.StudyInstanceUID)

        return info

    def get_series_info(self) -> dict:
        """Extract series information."""
        info = {}

        if hasattr(self.dataset, 'SeriesNumber'):
            info['Series Number'] = str(self.dataset.SeriesNumber)
        if hasattr(self.dataset, 'SeriesDescription'):
            info['Series Description'] = str(self.dataset.SeriesDescription)
        if hasattr(self.dataset, 'SeriesInstanceUID'):
            info['Series Instance UID'] = str(self.dataset.SeriesInstanceUID)
        if hasattr(self.dataset, 'Modality'):
            info['Modality'] = str(self.dataset.Modality)

        return info

    def get_image_info(self) -> dict:
        """Extract image information."""
        info = {}

        if hasattr(self.dataset, 'Rows'):
            info['Rows'] = str(self.dataset.Rows)
        if hasattr(self.dataset, 'Columns'):
            info['Columns'] = str(self.dataset.Columns)
        if hasattr(self.dataset, 'SamplesPerPixel'):
            info['Samples Per Pixel'] = str(self.dataset.SamplesPerPixel)
        if hasattr(self.dataset, 'PhotometricInterpretation'):
            info['Photometric Interpretation'] = str(self.dataset.PhotometricInterpretation)
        if hasattr(self.dataset, 'BitsAllocated'):
            info['Bits Allocated'] = str(self.dataset.BitsAllocated)
        if hasattr(self.dataset, 'BitsStored'):
            info['Bits Stored'] = str(self.dataset.BitsStored)

        if self.pixel_array is not None:
            info['Pixel Array Shape'] = str(self.pixel_array.shape)
            info['Data Type'] = str(self.pixel_array.dtype)

            # Calculate min/max for each channel if color image
            if len(self.pixel_array.shape) == 3:
                for i, channel in enumerate(['R', 'G', 'B']):
                    channel_data = self.pixel_array[:, :, i]
                    info[f'{channel} Channel Range'] = f"[{channel_data.min()}, {channel_data.max()}]"
            else:
                info['Pixel Range'] = f"[{self.pixel_array.min()}, {self.pixel_array.max()}]"

        return info

    def get_private_tags(self) -> dict:
        """Extract private tag information."""
        private_data = {}

        with suppress_sh_length_warnings():
            for elem in self.dataset:
                # Check if this is a private tag
                if elem.tag.is_private:
                    tag_name = elem.name
                    try:
                        value = str(elem.value)
                    except Exception:
                        value = "<binary data>"

                    # Clean up tag name
                    if 'private' in tag_name.lower() or elem.tag.group >= 0x0009:
                        key = f"{tag_name} ({elem.tag})"
                        if len(value) > 100:
                            value = value[:100] + "..."
                        private_data[key] = value

        return private_data

    def print_metadata(self, show_private: bool = True) -> None:
        """Print all metadata in an organized format."""
        print("\n" + "=" * 70)
        print("DICOM METADATA VIEWER")
        print("=" * 70)

        # File Info
        print("\n[FILE INFORMATION]")
        file_info = self.get_file_info()
        for key, value in file_info.items():
            print(f"  {key:.<40} {value}")

        # Patient Info
        print("\n[PATIENT INFORMATION]")
        patient_info = self.get_patient_info()
        if patient_info:
            for key, value in patient_info.items():
                print(f"  {key:.<40} {value}")
        else:
            print("  No patient information available")

        # Study Info
        print("\n[STUDY INFORMATION]")
        study_info = self.get_study_info()
        if study_info:
            for key, value in study_info.items():
                print(f"  {key:.<40} {value}")
        else:
            print("  No study information available")

        # Series Info
        print("\n[SERIES INFORMATION]")
        series_info = self.get_series_info()
        if series_info:
            for key, value in series_info.items():
                print(f"  {key:.<40} {value}")
        else:
            print("  No series information available")

        # Image Info
        print("\n[IMAGE INFORMATION]")
        image_info = self.get_image_info()
        if image_info:
            for key, value in image_info.items():
                print(f"  {key:.<40} {value}")
        else:
            print("  No image information available")

        # Private Tags
        if show_private:
            print("\n[PRIVATE TAGS / CUSTOM METADATA]")
            private_tags = self.get_private_tags()
            if private_tags:
                for key, value in private_tags.items():
                    print(f"  {key:.<40} {value}")
            else:
                print("  No private tags found")

        print("\n" + "=" * 70)

    def show_image(self) -> None:
        """Display the DICOM image using matplotlib."""
        if not MATPLOTLIB_AVAILABLE:
            print("\nError: matplotlib not available for image display.")
            print("Install with: pip install matplotlib pillow")
            return

        if self.pixel_array is None:
            print("\nNo pixel data available to display.")
            return

        try:
            # Handle different image formats
            if len(self.pixel_array.shape) == 3:
                # Color image (RGB or YBR)
                img_data = self.pixel_array
                title = f"{self.dicom_path.name}\n{self.pixel_array.shape[1]}x{self.pixel_array.shape[0]} | "
                if hasattr(self.dataset, 'PhotometricInterpretation'):
                    title += self.dataset.PhotometricInterpretation
            else:
                # Grayscale image
                img_data = self.pixel_array
                title = f"{self.dicom_path.name}\n{self.pixel_array.shape[1]}x{self.pixel_array.shape[0]} | Grayscale"

            # Display image
            plt.figure(figsize=(12, 8))
            plt.imshow(img_data, cmap='gray' if len(img_data.shape) == 2 else None)
            plt.title(title, fontsize=12)
            plt.axis('off')
            plt.tight_layout()
            plt.show()

            logger.info("Image displayed successfully")

        except Exception as e:
            logger.error(f"Error displaying image: {e}")

    def save_image(self, output_path: Path = None) -> None:
        """Save the DICOM image as PNG/JPEG."""
        if self.pixel_array is None:
            print("No pixel data available to save.")
            return

        if output_path is None:
            output_path = self.dicom_path.with_suffix('.png')

        try:
            # Convert to PIL Image
            if len(self.pixel_array.shape) == 3:
                img = Image.fromarray(self.pixel_array, mode='RGB')
            else:
                img = Image.fromarray(self.pixel_array, mode='L')

            img.save(output_path)
            logger.info(f"Image saved to: {output_path}")
            print(f"Image saved to: {output_path}")

        except Exception as e:
            logger.error(f"Error saving image: {e}")


def view_dicom_file(dicom_path: Path, show_image: bool = False, save_image: bool = False,
                    output_path: Optional[Path] = None) -> None:
    """
    View a single DICOM file.

    Args:
        dicom_path: Path to DICOM file
        show_image: Whether to display image GUI
        save_image: Whether to save image as PNG
        output_path: Path to save image
    """
    try:
        viewer = DICOMViewer(dicom_path)

        # Print metadata
        viewer.print_metadata()

        # Show image if requested
        if show_image:
            viewer.show_image()

        # Save image if requested
        if save_image:
            viewer.save_image(output_path)

    except Exception as e:
        logger.error(f"Error viewing {dicom_path}: {e}")


def batch_view_dicom_files(dicom_dir: Path, show_image: bool = False,
                           save_images: bool = False, output_dir: Optional[Path] = None) -> None:
    """
    View all DICOM files in a directory.

    Args:
        dicom_dir: Directory containing DICOM files
        show_image: Whether to display images (only shows first image)
        save_images: Whether to save all images
        output_dir: Directory to save images
    """
    dicom_files = sorted(dicom_dir.glob('*.dcm'))

    if not dicom_files:
        logger.warning(f"No DICOM files found in {dicom_dir}")
        return

    logger.info(f"Found {len(dicom_files)} DICOM files")

    for i, dicom_file in enumerate(dicom_files):
        print(f"\n{'='*70}")
        print(f"File {i+1}/{len(dicom_files)}: {dicom_file.name}")
        print('='*70)

        save_path = None
        if save_images and output_dir:
            output_dir.mkdir(parents=True, exist_ok=True)
            save_path = output_dir / dicom_file.with_suffix('.png').name

        # Only show image for the first file to avoid opening many windows
        show_this_image = show_image and (i == 0)

        view_dicom_file(dicom_file, show_image=show_this_image, save_image=save_images, output_path=save_path)


def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(
        description='DICOM Viewer - View DICOM images and metadata',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # View single DICOM file (text only)
  python dicom_viewer.py ../output/AA0337.dcm

  # View single DICOM file with image display
  python dicom_viewer.py ../output/AA0337.dcm --show-image

  # View and save as PNG
  python dicom_viewer.py ../output/AA0337.dcm --save-image --output extracted_image.png

  # View all DICOM files in directory
  python dicom_viewer.py --dir ../output

  # View all and save as PNG files
  python dicom_viewer.py --dir ../output --save-images --output-dir ./extracted_images
        """
    )

    parser.add_argument(
        'file',
        nargs='?',
        type=Path,
        help='Path to DICOM file'
    )
    parser.add_argument(
        '--dir',
        type=Path,
        help='Directory containing DICOM files'
    )
    parser.add_argument(
        '--show-image',
        action='store_true',
        help='Display image using matplotlib'
    )
    parser.add_argument(
        '--save-image',
        action='store_true',
        help='Save image as PNG'
    )
    parser.add_argument(
        '--save-images',
        action='store_true',
        help='Save all images as PNG (for --dir mode)'
    )
    parser.add_argument(
        '--output', '-o',
        type=Path,
        help='Output path for saved image'
    )
    parser.add_argument(
        '--output-dir',
        type=Path,
        help='Output directory for saved images (for --dir mode)'
    )
    parser.add_argument(
        '--no-private',
        action='store_true',
        help='Hide private tags from output'
    )

    args = parser.parse_args()

    # Validate arguments
    if not args.file and not args.dir:
        parser.error("Either FILE or --dir must be specified")

    if args.file and args.dir:
        parser.error("Cannot specify both FILE and --dir")

    # Process
    if args.file:
        if not args.file.exists():
            parser.error(f"File not found: {args.file}")

        view_dicom_file(
            args.file,
            show_image=args.show_image,
            save_image=args.save_image,
            output_path=args.output
        )
    else:
        if not args.dir.exists():
            parser.error(f"Directory not found: {args.dir}")

        batch_view_dicom_files(
            args.dir,
            show_image=args.show_image,
            save_images=args.save_images,
            output_dir=args.output_dir
        )


if __name__ == "__main__":
    main()
