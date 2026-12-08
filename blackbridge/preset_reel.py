#!/usr/bin/env python3
"""Build a short slideshow video from a set of CDL-graded stills, one per
preset, each with a burned-in caption explaining the reference (colorist,
director, film, year, and *why* the grade looks the way it does).

Purpose: a fullscreen-watchable way to compare presets side by side in time
(cuts, not transitions -- see DESCOBERTAS_16.2.8.md / feedback on hard cuts),
instead of squinting at a small contact-sheet grid.

Standalone tool (ffmpeg + PIL), not a Resolve op -- Resolve's API on 16.2.8
does not expose Fusion text generators, so captions can't be built inside
Resolve itself. The output MP4 is then imported into Resolve via the bridge
so it can be placed on a timeline and viewed fullscreen there.

Usage:
    python3 preset_reel.py /tmp/grading_frames/frame16_0048.92s.jpg \
        --out /tmp/preset_reel.mp4 --duration 4
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from apply_cdl import apply_cdl, load_presets, parse_triplet  # noqa: E402

CAPTION_H = 220
FONT_CANDIDATES = [
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
]


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def build_frame(src_arr: np.ndarray, preset: dict, source_note: str = "") -> Image.Image:
    cdl = preset["cdl"]
    graded = apply_cdl(
        src_arr,
        parse_triplet(cdl["slope"]),
        parse_triplet(cdl["offset"]),
        parse_triplet(cdl["power"]),
        float(cdl["saturation"]),
    )
    img = Image.fromarray((graded * 255).astype(np.uint8))

    w, h = img.size
    canvas = Image.new("RGB", (w, h + CAPTION_H), (0, 0, 0))
    canvas.paste(img, (0, 0))
    draw = ImageDraw.Draw(canvas)

    title_font = load_font(30)
    body_font = load_font(20)

    title = f"{preset['colorist']} — {preset['film']} ({preset['year']})"
    subtitle = f"dir. {preset['director']}"
    body = textwrap.fill(preset["description"], width=100)

    y = h + 18
    draw.text((30, y), title, fill=(255, 220, 60), font=title_font)
    y += 42
    draw.text((30, y), subtitle, fill=(180, 180, 180), font=body_font)
    y += 32
    draw.multiline_text((30, y), body, fill=(230, 230, 230), font=body_font, spacing=6)

    if source_note:
        note_font = load_font(16)
        note_w = draw.textlength(source_note, font=note_font)
        draw.text((w - note_w - 20, h + CAPTION_H - 26), source_note, fill=(130, 130, 130), font=note_font)

    return canvas


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", type=Path, help="reference still frame")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--duration", type=float, default=4.0, help="seconds per preset")
    ap.add_argument("--presets-file", type=Path, default=Path(__file__).parent / "presets.json")
    ap.add_argument("--source-note", type=str, default="",
                     help='e.g. "Filmado em iPhone 12 mini -- 1920x1080, 29.97fps"')
    args = ap.parse_args()

    if not args.image.exists():
        print(f"error: {args.image} not found", file=sys.stderr)
        return 1

    with open(args.presets_file) as f:
        presets = json.load(f)

    src = Image.open(args.image).convert("RGB")
    src_arr = np.asarray(src).astype(np.float64) / 255.0

    tmpdir = Path(tempfile.mkdtemp(prefix="preset_reel_"))
    try:
        frame_paths = []
        for i, p in enumerate(presets):
            frame = build_frame(src_arr, p, source_note=args.source_note)
            fp = tmpdir / f"{i:03d}.jpg"
            frame.save(fp, quality=95)
            frame_paths.append(fp)
            print(f"  [{i+1}/{len(presets)}] {p['id']}")

        concat_file = tmpdir / "concat.txt"
        with open(concat_file, "w") as f:
            for fp in frame_paths:
                f.write(f"file '{fp}'\nduration {args.duration}\n")
            f.write(f"file '{frame_paths[-1]}'\n")

        args.out.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-vsync", "vfr", "-pix_fmt", "yuv420p",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
            str(args.out),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(result.stderr, file=sys.stderr)
            return 1

        total = args.duration * len(presets)
        print(f"{args.out} ({len(presets)} presets x {args.duration}s = {total:.0f}s)")
        return 0
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
