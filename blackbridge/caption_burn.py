#!/usr/bin/env python3
"""Burn per-segment text captions onto an already-rendered video via ffmpeg
-- for use AFTER a real Resolve render (render_graded_reel.py), so the
color grade stays 100% Resolve's own engine and only the text layer is
added externally. Resolve's API has no scriptable way to create subtitle
text (see DESCOBERTAS_16.2.8.md, "Legendas: Burn into video existe..."),
so this is the deliberate, documented workaround -- not a shortcut taken
out of laziness.

Adds a black caption bar under the picture (matches preset_reel.py's
look: colorist/film/year in yellow, director in grey, description
wrapped below), timed to each preset's slot. Renders each caption bar as
a PNG with PIL and composites with ffmpeg's `overlay ... enable=
'between(t,start,end)'` -- NOT ffmpeg's drawtext filter, because this
machine's ffmpeg build has no fontconfig/freetype support (`No such
filter: 'drawtext'`, confirmed). overlay has no such dependency.

Usage:
    python3 caption_burn.py /tmp/resolve_render_test/top6_DEFINITIVO.mov \
        --presets emmanuel_lubezki_the_revenant sven_nykvist_the_sacrifice ... \
        --duration 5 --out /tmp/top6_FINAL_with_captions.mp4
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

from PIL import Image, ImageDraw, ImageFont

PRESETS_FILE = Path(__file__).parent / "presets.json"
CAPTION_H = 220
FONT_CANDIDATES = [
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
]


def load_presets() -> dict[str, dict]:
    with open(PRESETS_FILE) as f:
        return {p["id"]: p for p in json.load(f)}


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def build_caption_png(width: int, preset: dict, out_path: Path) -> None:
    img = Image.new("RGBA", (width, CAPTION_H), (0, 0, 0, 255))
    draw = ImageDraw.Draw(img)
    title_font = load_font(30)
    body_font = load_font(20)

    title = f"{preset['colorist']} -- {preset['film']} ({preset['year']})"
    subtitle = f"dir. {preset['director']}"
    body = textwrap.fill(preset["description"], width=100)

    y = 18
    draw.text((30, y), title, fill=(255, 220, 60), font=title_font)
    y += 42
    draw.text((30, y), subtitle, fill=(180, 180, 180), font=body_font)
    y += 32
    draw.multiline_text((30, y), body, fill=(230, 230, 230), font=body_font, spacing=6)

    img.save(out_path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--presets", nargs="+", required=True, help="preset ids, in the same order used on the timeline")
    ap.add_argument("--duration", type=float, default=5.0, help="seconds per preset (must match the render)")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    if not args.video.exists():
        print(f"error: {args.video} not found", file=sys.stderr)
        return 1

    presets_by_id = load_presets()
    missing = [p for p in args.presets if p not in presets_by_id]
    if missing:
        print(f"error: unknown preset id(s): {missing}", file=sys.stderr)
        return 1

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "csv=p=0", str(args.video)],
        capture_output=True, text=True,
    )
    if probe.returncode != 0:
        print(f"ffprobe failed: {probe.stderr}", file=sys.stderr)
        return 1
    width, height = (int(x) for x in probe.stdout.strip().split(","))

    tmpdir = Path(tempfile.mkdtemp(prefix="caption_burn_"))
    try:
        png_paths = []
        for i, pid in enumerate(args.presets):
            p = presets_by_id[pid]
            png_path = tmpdir / f"caption_{i}.png"
            build_caption_png(width, p, png_path)
            png_paths.append(png_path)

        cmd = ["ffmpeg", "-y", "-i", str(args.video)]
        for png in png_paths:
            cmd += ["-i", str(png)]

        filter_parts = [f"[0:v]pad={width}:{height + CAPTION_H}:0:0:black[base0]"]
        for i in range(len(png_paths)):
            start = i * args.duration
            end = start + args.duration
            src = f"[base{i}]"
            dst = f"[base{i + 1}]" if i < len(png_paths) - 1 else "[vout]"
            filter_parts.append(
                f"{src}[{i + 1}:v]overlay=0:{height}:enable='between(t,{start},{end})'{dst}"
            )
        filter_complex = ";".join(filter_parts)

        cmd += [
            "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", "0:a?",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            "-c:a", "copy",
            str(args.out),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(result.stderr[-2000:], file=sys.stderr)
            return 1

        print(f"done: {args.out}")
        return 0
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
