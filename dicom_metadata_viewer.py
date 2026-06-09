"""
Generic DICOM metadata viewer.
Prints all metadata tags (including nested sequence tags) with robust handling
for non-conformant values.
"""

import argparse
import base64
import io
import json
import logging
import sys
import warnings
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List

try:
    import pydicom
    from pydicom.dataset import Dataset
    from pydicom.multival import MultiValue
except ImportError:
    print("Error: pydicom not installed. Run: pip install pydicom")
    sys.exit(1)

try:
    import matplotlib.pyplot as plt
    import numpy as np
    from PIL import Image
    IMAGE_LIBS_AVAILABLE = True
except ImportError:
    IMAGE_LIBS_AVAILABLE = False


logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


@contextmanager
def suppress_sh_length_warnings():
    """Suppress noisy SH max-length warnings while still allowing reads."""

    class _SHLengthFilter(logging.Filter):
        def filter(self, record):
            return "maximum length of 16 allowed for VR SH" not in record.getMessage()

    pydicom_logger = logging.getLogger("pydicom")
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


def read_dicom_relaxed(dicom_path: Path) -> Dataset:
    """Read DICOM with relaxed validation for better interoperability."""
    original_mode = pydicom.config.settings.reading_validation_mode
    pydicom.config.settings.reading_validation_mode = pydicom.config.IGNORE
    try:
        with suppress_sh_length_warnings():
            return pydicom.dcmread(dicom_path)
    finally:
        pydicom.config.settings.reading_validation_mode = original_mode


def _safe_text(value: Any, max_len: int, include_binary: bool) -> str:
    """Convert metadata value to safe printable text."""
    if isinstance(value, (bytes, bytearray)):
        if not include_binary:
            return f"<binary {len(value)} bytes>"
        preview = bytes(value[:32]).hex()
        suffix = "..." if len(value) > 32 else ""
        return f"0x{preview}{suffix} ({len(value)} bytes)"

    if isinstance(value, MultiValue):
        text = "\\\\".join(str(v) for v in value)
    else:
        text = str(value)

    if len(text) > max_len:
        return text[:max_len] + "..."
    return text


def collect_all_tags(
    dataset: Dataset,
    max_value_len: int,
    include_binary: bool,
    include_pixel_data: bool,
    only_private: bool,
    path_prefix: str = "",
) -> List[Dict[str, Any]]:
    """Recursively collect all tags from dataset, including sequence items."""
    rows: List[Dict[str, Any]] = []

    with suppress_sh_length_warnings():
        for elem in dataset:
            if not include_pixel_data and elem.tag == (0x7FE0, 0x0010):
                continue

            if only_private and not elem.tag.is_private:
                continue

            current_path = f"{path_prefix}{elem.tag}"
            group = _group_key(str(elem.tag))
            row: Dict[str, Any] = {
                "path": current_path,
                "tag": str(elem.tag),
                "group": group,
                "keyword": elem.keyword,
                "name": elem.name,
                "vr": elem.VR,
                "vm": elem.VM,
                "is_private": bool(elem.tag.is_private),
                "depth": current_path.count("/"),
            }

            if elem.VR == "SQ":
                item_count = len(elem.value) if elem.value is not None else 0
                row["value"] = f"<Sequence with {item_count} item(s)>"
                rows.append(row)

                for idx, item in enumerate(elem.value):
                    child_prefix = f"{current_path}[{idx}]/"
                    rows.extend(
                        collect_all_tags(
                            item,
                            max_value_len=max_value_len,
                            include_binary=include_binary,
                            include_pixel_data=include_pixel_data,
                            only_private=only_private,
                            path_prefix=child_prefix,
                        )
                    )
            else:
                row["value"] = _safe_text(elem.value, max_value_len, include_binary)
                rows.append(row)

    return rows


def _decode_pixel_array(dataset: Dataset) -> Any:
    """Decode pixel data, applying the PlanarConfiguration fallback used by the CLI."""
    with suppress_sh_length_warnings():
        try:
            return dataset.pixel_array
        except Exception as e:
            needs_planar_fix = (
                not hasattr(dataset, "PlanarConfiguration")
                and getattr(dataset, "SamplesPerPixel", 1) > 1
            )
            if needs_planar_fix and "Planar Configuration" in str(e):
                dataset.PlanarConfiguration = 0
                return dataset.pixel_array
            raise e


def dataset_to_png_data_url(dataset: Dataset) -> Dict[str, str]:
    """Return DICOM pixel data as a PNG data URL for browser display."""
    if not IMAGE_LIBS_AVAILABLE:
        raise RuntimeError("Image libraries are not installed. Install matplotlib, pillow, numpy.")

    pixel_array = _decode_pixel_array(dataset)
    if len(pixel_array.shape) == 2:
        img = Image.fromarray(pixel_array, mode="L")
    else:
        img = Image.fromarray(pixel_array, mode="RGB")

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return {
        "mime_type": "image/png",
        "data_url": f"data:image/png;base64,{encoded}",
    }


def _sequence_code_item(dataset: Dataset, sequence_name: str) -> Dict[str, str]:
    if not hasattr(dataset, sequence_name):
        return {}
    sequence = getattr(dataset, sequence_name)
    if not sequence:
        return {}
    item = sequence[0]
    return {
        "code_value": str(getattr(item, "CodeValue", "")),
        "coding_scheme": str(getattr(item, "CodingSchemeDesignator", "")),
        "code_meaning": str(getattr(item, "CodeMeaning", "")),
    }


def build_summary(dataset: Dataset) -> Dict[str, Any]:
    """Build clinical summary fields for the React viewer."""
    anatomic_region = _sequence_code_item(dataset, "AnatomicRegionSequence")
    final_diagnosis = _sequence_code_item(dataset, "ConceptNameCodeSequence")

    return {
        "patient_id": str(getattr(dataset, "PatientID", "")),
        "patient_name": str(getattr(dataset, "PatientName", "")),
        "modality": str(getattr(dataset, "Modality", "")),
        "laterality": str(getattr(dataset, "Laterality", "")),
        "study_date": str(getattr(dataset, "StudyDate", "")),
        "study_time": str(getattr(dataset, "StudyTime", "")),
        "anatomic_region_code": anatomic_region.get("code_value", ""),
        "anatomic_region_scheme": anatomic_region.get("coding_scheme", ""),
        "anatomic_region": anatomic_region.get("code_meaning", ""),
        "final_diagnosis_code": final_diagnosis.get("code_value", ""),
        "final_diagnosis_scheme": final_diagnosis.get("coding_scheme", ""),
        "final_diagnosis": final_diagnosis.get("code_meaning", ""),
        "rows": int(getattr(dataset, "Rows", 0) or 0),
        "columns": int(getattr(dataset, "Columns", 0) or 0),
        "photometric_interpretation": str(getattr(dataset, "PhotometricInterpretation", "")),
        "sop_class_uid": str(getattr(dataset, "SOPClassUID", "")),
    }


def inspect_dicom_dataset(
    dataset: Dataset,
    file_name: str,
    max_value_len: int = 200,
    include_binary: bool = False,
    include_pixel_data: bool = False,
    only_private: bool = False,
) -> Dict[str, Any]:
    """Return API-ready metadata, summary, and PNG preview for a DICOM dataset."""
    rows = collect_all_tags(
        dataset,
        max_value_len=max_value_len,
        include_binary=include_binary,
        include_pixel_data=include_pixel_data,
        only_private=only_private,
    )
    return {
        "file_name": file_name,
        "summary": build_summary(dataset),
        "image": dataset_to_png_data_url(dataset),
        "metadata": rows,
    }


def inspect_dicom_file(
    dicom_path: Path,
    max_value_len: int = 200,
    include_binary: bool = False,
    include_pixel_data: bool = False,
    only_private: bool = False,
) -> Dict[str, Any]:
    """Read and inspect a DICOM file for API/frontend use."""
    dataset = read_dicom_relaxed(dicom_path)
    return inspect_dicom_dataset(
        dataset,
        file_name=dicom_path.name,
        max_value_len=max_value_len,
        include_binary=include_binary,
        include_pixel_data=include_pixel_data,
        only_private=only_private,
    )


def _group_key(tag_text: str) -> str:
    """Extract group key from tag text '(gggg,eeee)' for display grouping."""
    if tag_text.startswith("(") and "," in tag_text:
        return tag_text[1:5].upper()
    return "UNKNOWN"


def print_rows(rows: List[Dict[str, Any]], dicom_path: Path) -> None:
    """Pretty-print collected metadata rows."""
    print("\n" + "=" * 120)
    print("DICOM ALL-TAG METADATA VIEWER")
    print("=" * 120)
    print(f"File: {dicom_path}")
    print(f"Total tags shown: {len(rows)}")

    private_count = sum(1 for r in rows if r["is_private"])
    print(f"Private tags shown: {private_count}")
    print(f"Standard tags shown: {len(rows) - private_count}")

    print("\n[TAGS]")
    print("-" * 120)
    print(f"{'#':>4}  {'Tag':<12}  {'VR':<4}  {'VM':<3}  {'Type':<8}  {'Keyword':<28}  Name")
    print("-" * 120)

    current_group = None
    for i, row in enumerate(rows, start=1):
        group = _group_key(row["tag"])
        if group != current_group:
            current_group = group
            print(f"\n[Group {current_group}]")

        row_type = "PRIVATE" if row["is_private"] else "STD"
        keyword = row["keyword"] if row["keyword"] else "-"
        depth = row["path"].count("/")
        indent = "  " * depth
        display_name = f"{indent}{row['name']}"

        print(
            f"{i:04d}  {row['tag']:<12}  {row['vr']:<4}  {row['vm']!s:<3}  "
            f"{row_type:<8}  {keyword:<28}  {display_name}"
        )
        print(f"      path : {row['path']}")
        print(f"      value: {row['value']}")

    print("=" * 120)


def show_image(dataset: Dataset, title: str) -> None:
    """Display DICOM image from pixel data."""
    if not IMAGE_LIBS_AVAILABLE:
        logger.error("Image display libraries not installed. Install matplotlib, pillow, numpy.")
        return

    try:
        pixel_array = _decode_pixel_array(dataset)
    except Exception as e:
        logger.error("Could not decode pixel data: %s", e)
        return

    plt.figure(figsize=(12, 8))
    if len(pixel_array.shape) == 2:
        plt.imshow(pixel_array, cmap="gray")
    else:
        plt.imshow(pixel_array)
    plt.title(title)
    plt.axis("off")
    plt.tight_layout()
    plt.show()


def save_image(dataset: Dataset, output_path: Path) -> None:
    """Save DICOM image to PNG/JPEG based on output suffix."""
    if not IMAGE_LIBS_AVAILABLE:
        logger.error("Image save libraries not installed. Install matplotlib, pillow, numpy.")
        return

    try:
        pixel_array = _decode_pixel_array(dataset)
    except Exception as e:
        logger.error("Could not decode pixel data: %s", e)
        return

    if isinstance(pixel_array, np.ndarray):
        if len(pixel_array.shape) == 2:
            img = Image.fromarray(pixel_array, mode="L")
        else:
            img = Image.fromarray(pixel_array, mode="RGB")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(output_path)
        logger.info("Saved image to %s", output_path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read and print all DICOM metadata tags (including nested sequence tags)."
    )
    parser.add_argument("file", type=Path, help="Path to DICOM file")
    parser.add_argument(
        "--max-value-len",
        type=int,
        default=200,
        help="Maximum characters to show per tag value (default: 200)",
    )
    parser.add_argument(
        "--include-binary",
        action="store_true",
        help="Include hex preview for binary values instead of placeholder",
    )
    parser.add_argument(
        "--include-pixel-data",
        action="store_true",
        help="Include Pixel Data tag (7FE0,0010) in output",
    )
    parser.add_argument(
        "--only-private",
        action="store_true",
        help="Show only private tags",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Write all collected tags to JSON file",
    )
    parser.add_argument(
        "--show-image",
        action="store_true",
        help="Display image using pixel data",
    )
    parser.add_argument(
        "--save-image",
        type=Path,
        help="Save image to output path (e.g., extracted.png)",
    )

    args = parser.parse_args()

    if not args.file.exists():
        parser.error(f"File not found: {args.file}")

    ds = read_dicom_relaxed(args.file)
    rows = collect_all_tags(
        ds,
        max_value_len=args.max_value_len,
        include_binary=args.include_binary,
        include_pixel_data=args.include_pixel_data,
        only_private=args.only_private,
    )

    print_rows(rows, args.file)

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(rows, indent=2, ensure_ascii=True), encoding="utf-8")
        logger.info("Wrote JSON metadata to %s", args.json_out)

    if args.show_image:
        show_image(ds, title=args.file.name)

    if args.save_image:
        save_image(ds, args.save_image)


if __name__ == "__main__":
    main()
