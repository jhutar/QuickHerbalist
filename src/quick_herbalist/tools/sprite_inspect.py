"""Standalone CLI for inspecting sprite images: transparent margins per row/column.

Given an image (or frame regions inside it) this tool prints, for every
frame, the tight bounding box of visible pixels plus per-row and
per-column visible-pixel counts. AI agents use the numbers to pick
bounding boxes for sprites.atlas regions; see docs/sprite_bounding_box.md.

All coordinates are region-relative: row 0 / column 0 is the top-left
corner of the inspected region, so a reported box [x, y, w, h] plugs
directly into the region's origin.
"""

import argparse
import json
import sys
from pathlib import Path

from PIL import Image


def parse_dim(value: str) -> tuple[int, int]:
    """Parse a "WxH" argument into (width, height); reject garbage."""
    parts = value.lower().replace(" ", "").split("x")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError(f"expected WxH, got {value!r}")
    try:
        width, height = (int(part) for part in parts)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected integer WxH, got {value!r}") from None
    if width < 1 or height < 1:
        raise argparse.ArgumentTypeError("dimensions must be >= 1")
    return width, height


def parse_region(value: str) -> tuple[int, int, int, int]:
    """Parse a "X,Y,W,H" argument into a region tuple; reject garbage."""
    parts = value.replace(" ", "").split(",")
    if len(parts) != 4:
        raise argparse.ArgumentTypeError(f"expected X,Y,W,H, got {value!r}")
    try:
        x, y, w, h = (int(part) for part in parts)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected integers, got {value!r}") from None
    if w < 1 or h < 1:
        raise argparse.ArgumentTypeError("region width and height must be >= 1")
    return x, y, w, h


def load_alpha(path: str) -> tuple[tuple[int, int], bytes]:
    """Load the alpha channel of an image as row-major bytes.

    Converts any mode to RGBA first; returns (size, alpha_bytes).
    Raises OSError for missing/corrupt files.
    """
    with Image.open(path) as image:
        if image.mode != "RGBA":
            image = image.convert("RGBA")
        size = image.size
        alpha = image.getchannel("A").tobytes()
    return size, alpha


def build_frames(
    image_size: tuple[int, int],
    region: tuple[int, int, int, int] | None,
    frame_size: tuple[int, int] | None,
) -> list[dict]:
    """Return frame regions as {index, x, y, w, h} dicts.

    Without --region/--frame-size the whole image is one frame. With
    --frame-size the image must split evenly; --region must stay inside
    the image. Raises ValueError on invalid sizes.
    """
    img_w, img_h = image_size
    if region is not None:
        x, y, w, h = region
        if x + w > img_w or y + h > img_h:
            raise ValueError(f"region {region} outside image {image_size}")
        return [{"index": 0, "x": x, "y": y, "w": w, "h": h}]
    if frame_size is not None:
        fw, fh = frame_size
        if img_w % fw != 0 or img_h % fh != 0:
            raise ValueError(f"image {image_size} not divisible by frame size {frame_size}")
        return [
            {"index": row * (img_w // fw) + col, "x": col * fw, "y": row * fh, "w": fw, "h": fh}
            for row in range(img_h // fh)
            for col in range(img_w // fw)
        ]
    return [{"index": 0, "x": 0, "y": 0, "w": img_w, "h": img_h}]


def analyze_frames(
    alpha: bytes, image_size: tuple[int, int], threshold: int, frames: list[dict]
) -> list[dict]:
    """Compute per-frame visible-pixel statistics from a row-major alpha channel.

    A pixel counts as visible when its alpha value is greater than
    `threshold`. Returns one dict per frame with region, visible_pixels,
    tight_box (or None when fully transparent), row_counts and col_counts
    (all offsets relative to the frame region).
    """
    img_w, _img_h = image_size
    results = []
    for frame in frames:
        row_counts = [0] * frame["h"]
        col_counts = [0] * frame["w"]
        min_r = min_c = None
        max_r = max_c = -1
        visible = 0
        for r in range(frame["h"]):
            row_offset = (frame["y"] + r) * img_w + frame["x"]
            for c in range(frame["w"]):
                if alpha[row_offset + c] <= threshold:
                    continue
                visible += 1
                row_counts[r] += 1
                col_counts[c] += 1
                if min_r is None:
                    min_r = r
                    min_c = c
                if c < min_c:
                    min_c = c
                if c > max_c:
                    max_c = c
                max_r = r
        tight_box = (
            [min_c, min_r, max_c - min_c + 1, max_r - min_r + 1] if min_r is not None else None
        )
        results.append(
            {
                "index": frame["index"],
                "region": [frame["x"], frame["y"], frame["w"], frame["h"]],
                "visible_pixels": visible,
                "tight_box": tight_box,
                "row_counts": row_counts,
                "col_counts": col_counts,
            }
        )
    return results


def analyze(
    path: str,
    threshold: int = 0,
    region: tuple[int, int, int, int] | None = None,
    frame_size: tuple[int, int] | None = None,
) -> dict:
    """Analyze an image file and return the full human/JSON result dict."""
    image_size, alpha = load_alpha(path)
    frames = build_frames(image_size, region, frame_size)
    return {
        "image": str(Path(path)),
        "image_size": list(image_size),
        "alpha_threshold": threshold,
        "frames": analyze_frames(alpha, image_size, threshold, frames),
    }


def _counts_line(prefix: str, counts: list[int], nonzero_only: bool) -> str:
    """Format a row/column counts list as a single readable line."""
    if nonzero_only:
        pairs = [f"{i}:{n}" for i, n in enumerate(counts) if n > 0]
        return f"{prefix}: {' '.join(pairs) or 'none'}"
    return f"{prefix}: {' '.join(str(n) for n in counts)}"


def format_text(result: dict, nonzero_only: bool = False) -> list[str]:
    """Render an analyze() result as human-readable lines."""
    size = result["image_size"]
    lines = [f"{result['image']}: {size[0]}x{size[1]}, alpha threshold {result['alpha_threshold']}"]
    for frame in result["frames"]:
        region = frame["region"]
        lines.append(
            f"frame {frame['index']}: region [{region[0]},{region[1]} {region[2]}x{region[3]}] "
            f"visible {frame['visible_pixels']} px tight_box {frame['tight_box']}"
        )
        lines.append(_counts_line("  rows", frame["row_counts"], nonzero_only))
        lines.append(_counts_line("  cols", frame["col_counts"], nonzero_only))
    return lines


def main(argv: list[str] | None = None) -> int:
    """Run the CLI; returns a process exit code."""
    parser = argparse.ArgumentParser(
        prog="inspect-sprites",
        description=(
            "Inspect a sprite image and report per-row/per-column visible-pixel "
            "counts plus the tight bounding box of each frame, to pick "
            "sprites.atlas bounding boxes. See docs/sprite_bounding_box.md."
        ),
    )
    parser.add_argument("image", help="path to the image file (PNG, JPEG, ...)")
    target = parser.add_mutually_exclusive_group()
    target.add_argument(
        "--frame-size",
        metavar="WxH",
        type=parse_dim,
        help="split the image into a grid of WxH frames, row-major",
    )
    target.add_argument(
        "--region",
        metavar="X,Y,W,H",
        type=parse_region,
        help="inspect one sub-rectangle instead of the whole image",
    )
    parser.add_argument(
        "--alpha-threshold",
        metavar="N",
        type=int,
        default=0,
        help="alpha values <= N count as transparent (default: 0)",
    )
    parser.add_argument(
        "--nonzero-only",
        action="store_true",
        help="text output: show only rows/columns that contain visible pixels",
    )
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args(argv)

    try:
        result = analyze(args.image, args.alpha_threshold, args.region, args.frame_size)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("\n".join(format_text(result, args.nonzero_only)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
