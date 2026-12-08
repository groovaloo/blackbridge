#!/usr/bin/env python3
"""Build a contact-sheet grid image from a folder of frames (e.g. from
frame_sampler.py), so many frames can be reviewed as a single image instead
of one-by-one -- see DESCOBERTAS_16.2.8.md for why this matters (an LLM's
context budget per image, not disk/RAM, is the real constraint on how many
frames of a video it can look at).

Frames are placed left-to-right, top-to-bottom in filename-sort order, which
matches frame_sampler.py's chronological naming (t0000.00s, t0003.26s, ...).

Usage:
    python3 contact_sheet.py ./frames --out sheet.jpg --cols 4

Requires Pillow (pip install Pillow). No ffmpeg needed here.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("frames_dir", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--thumb-width", type=int, default=480, help="width of each cell, px")
    ap.add_argument("--label", action="store_true", help="burn the filename (timestamp) onto each cell")
    ap.add_argument("--pattern", type=str, default="*.jpg")
    args = ap.parse_args()

    frames = sorted(args.frames_dir.glob(args.pattern))
    if not frames:
        print(f"error: no frames matching {args.pattern} in {args.frames_dir}", file=sys.stderr)
        return 1

    cols = args.cols
    rows = math.ceil(len(frames) / cols)

    first = Image.open(frames[0])
    aspect = first.height / first.width
    cell_w = args.thumb_width
    cell_h = int(cell_w * aspect)

    sheet = Image.new("RGB", (cell_w * cols, cell_h * rows), (20, 20, 20))
    draw = ImageDraw.Draw(sheet) if args.label else None
    try:
        font = ImageFont.load_default() if args.label else None
    except Exception:
        font = None

    for i, path in enumerate(frames):
        img = Image.open(path).convert("RGB").resize((cell_w, cell_h))
        x, y = (i % cols) * cell_w, (i // cols) * cell_h
        sheet.paste(img, (x, y))
        if draw:
            label = path.stem.split("_t")[-1] if "_t" in path.stem else str(i + 1)
            draw.rectangle([x, y, x + 6 + 7 * len(label), y + 14], fill=(0, 0, 0))
            draw.text((x + 3, y + 1), label, fill=(255, 255, 0), font=font)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out, quality=90)
    print(f"{len(frames)} frame(s), {cols}x{rows} grid -> {args.out} ({sheet.width}x{sheet.height})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
