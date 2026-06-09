#!/usr/bin/env python3
"""
Color verification script for DICOM files.

The converter can create either uncompressed RGB DICOMs or compressed
JPEG/YBR DICOMs. This verifier accepts both and confirms that the decoded
pixel data has three color channels.
"""

import sys
from pathlib import Path

try:
    import numpy as np
    import pydicom
except ImportError as e:
    print(f"Error: Required package not found: {e}")
    print("Please install: pip install pydicom pillow numpy")
    sys.exit(1)


SUPPORTED_COLOR_MODES = {"RGB", "YBR_FULL", "YBR_FULL_422", "YBR_PARTIAL_422"}


def _get_pixel_array(ds):
    """Decode pixel data, applying a safe PlanarConfiguration default if needed."""
    try:
        return ds.pixel_array
    except Exception as error:
        needs_planar_fix = (
            not hasattr(ds, "PlanarConfiguration")
            and getattr(ds, "SamplesPerPixel", 1) > 1
            and "Planar Configuration" in str(error)
        )
        if not needs_planar_fix:
            raise

        ds.PlanarConfiguration = 0
        return ds.pixel_array


def verify_dicom_color(dicom_path: Path) -> bool:
    """
    Verify that a DICOM file contains valid color image data.

    Args:
        dicom_path: Path to the DICOM file.

    Returns:
        True when the file has valid three-channel color data.
    """
    print(f"\nVerifying: {dicom_path.name}")
    print("=" * 60)

    try:
        ds = pydicom.dcmread(dicom_path)
        photometric = getattr(ds, "PhotometricInterpretation", "")
        samples_per_pixel = getattr(ds, "SamplesPerPixel", None)
        planar_configuration = getattr(ds, "PlanarConfiguration", "not present")

        print("DICOM Metadata:")
        print(f"  PhotometricInterpretation: {photometric}")
        print(f"  SamplesPerPixel: {samples_per_pixel}")
        print(f"  PlanarConfiguration: {planar_configuration}")
        print(f"  Image Dimensions: {ds.Rows}x{ds.Columns}")

        pixel_data = _get_pixel_array(ds)
        print("\nPixel Data:")
        print(f"  Shape: {pixel_data.shape}")
        print(f"  Data type: {pixel_data.dtype}")

        is_valid = True

        if photometric not in SUPPORTED_COLOR_MODES:
            print(f"  [FAIL] Unsupported PhotometricInterpretation: {photometric}")
            is_valid = False
        else:
            print("  [OK] PhotometricInterpretation is a supported color mode")

        if samples_per_pixel != 3:
            print(f"  [FAIL] SamplesPerPixel should be 3, got {samples_per_pixel}")
            is_valid = False
        else:
            print("  [OK] SamplesPerPixel is 3")

        if len(pixel_data.shape) != 3 or pixel_data.shape[2] != 3:
            print(f"  [FAIL] Pixel array shape should be (height, width, 3), got {pixel_data.shape}")
            is_valid = False
        else:
            print("  [OK] Pixel array has 3 color channels")

        if len(pixel_data.shape) == 3 and pixel_data.shape[2] == 3:
            r_channel = pixel_data[:, :, 0]
            g_channel = pixel_data[:, :, 1]
            b_channel = pixel_data[:, :, 2]

            print("\nColor Channel Ranges:")
            print(f"  Red:   {r_channel.min():3d} - {r_channel.max():3d}")
            print(f"  Green: {g_channel.min():3d} - {g_channel.max():3d}")
            print(f"  Blue:  {b_channel.min():3d} - {b_channel.max():3d}")

            if np.array_equal(r_channel, g_channel) and np.array_equal(g_channel, b_channel):
                print("  [WARN] All color channels are identical; this may be a grayscale image")
            else:
                print("  [OK] Image contains color variation")

        if planar_configuration not in (0, "not present"):
            print(f"  [WARN] PlanarConfiguration is {planar_configuration}; expected 0 for interleaved color")

        return is_valid

    except Exception as e:
        print(f"[FAIL] Error reading DICOM file: {e}")
        return False


def main() -> int:
    """Run verification for every file passed on the command line."""
    if len(sys.argv) < 2:
        print("Usage: python verify_rgb.py <dicom_file.dcm> [...]")
        print("\nExample:")
        print("  python verify_rgb.py output_derm_dicom/AA0337.dcm")
        print("  python verify_rgb.py output_derm_dicom/*.dcm")
        return 1

    results = []
    for file_path in sys.argv[1:]:
        path = Path(file_path)
        if path.exists() and path.suffix.lower() == ".dcm":
            result = verify_dicom_color(path)
            results.append((path.name, result))
        else:
            print(f"\nSkipping: {file_path} (not a .dcm file)")

    print("\n" + "=" * 60)
    print("Summary:")
    print("=" * 60)

    valid_count = sum(1 for _, result in results if result)
    total_count = len(results)

    for name, result in results:
        status = "[OK] VALID" if result else "[FAIL] INVALID"
        print(f"  {status}: {name}")

    print(f"\nTotal: {valid_count}/{total_count} files have valid color image data")

    if valid_count == total_count:
        print("\n[OK] All DICOM files have valid color image data.")
        return 0

    print(f"\n[FAIL] {total_count - valid_count} file(s) may have color issues")
    return 1


if __name__ == "__main__":
    sys.exit(main())
