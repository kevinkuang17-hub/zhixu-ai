"""Compare OurTeacher reference screenshots with Zhixu AI at identical viewport sizes.

This utility never fetches websites or modifies source screenshots. It produces a
side-by-side review image and machine-readable pixel-difference metrics.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance, ImageStat


def compare_images(reference_path: Path, target_path: Path, output_path: Path,
                   threshold: int = 24) -> dict:
    if not 0 <= threshold <= 255:
        raise ValueError("threshold must be between 0 and 255")

    with Image.open(reference_path) as source:
        reference = source.convert("RGB")
    with Image.open(target_path) as source:
        target = source.convert("RGB")

    if reference.size != target.size:
        raise ValueError(
            f"viewport mismatch: reference={reference.size}, target={target.size}; "
            "capture both pages at the same viewport and device scale"
        )

    diff = ImageChops.difference(reference, target)
    stats = ImageStat.Stat(diff)
    mean_absolute_error = sum(stats.mean) / 3

    diff_pixels = 0
    total_pixels = reference.width * reference.height
    diff_gray = diff.convert("L")
    histogram = diff_gray.histogram()
    diff_pixels = sum(histogram[threshold + 1:])

    # Boost the raw difference for human review; metrics use unmodified pixels.
    visible_diff = ImageEnhance.Contrast(diff).enhance(3.0)
    canvas = Image.new("RGB", (reference.width * 3, reference.height), "white")
    canvas.paste(reference, (0, 0))
    canvas.paste(target, (reference.width, 0))
    canvas.paste(visible_diff, (reference.width * 2, 0))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")

    return {
        "reference": str(reference_path),
        "target": str(target_path),
        "output": str(output_path),
        "viewport": {"width": reference.width, "height": reference.height},
        "threshold": threshold,
        "mean_absolute_error_rgb": round(mean_absolute_error, 4),
        "changed_pixel_ratio": round(diff_pixels / total_pixels, 6),
        "changed_pixel_count": diff_pixels,
        "total_pixel_count": total_pixels,
        "review_order": ["OurTeacher reference", "Zhixu AI target", "3x amplified absolute difference"],
        "note": (
            "Pixel metrics are screening signals, not an automatic visual acceptance score. "
            "Review layout, typography, content, and interaction states manually."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--threshold", type=int, default=24)
    args = parser.parse_args()
    result = compare_images(args.reference, args.target, args.output, args.threshold)
    metrics_path = args.output.with_suffix(".json")
    metrics_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"Metrics: {metrics_path}")


if __name__ == "__main__":
    main()
