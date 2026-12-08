#!/usr/bin/env python3
"""Add real-feeling film grain to a clip -- luminance noise, animated every
frame, blended in Overlay mode (not a flat transparent layer on top).

Why this design, not just ffmpeg's plain `noise` filter on the picture
directly:
- Grain must be luminance-only (same value across R/G/B), not per-channel
  color noise -- colored grain reads instantly as "digital filter" instead
  of film. Built here as a single noisy gray plate, not three independent
  channels.
- It has to animate frame to frame (temporal noise), or it reads as a
  static texture laid over the image rather than the image's own negative
  breathing.
- Blended with `overlay`, not plain opacity -- Overlay lets grain show up
  strongly in mids/shadows and fade out in the brightest highlights, which
  is how real halide grain actually behaves; flat alpha blending grain
  equally into a bright sky looks wrong.

Presets are named after real film stocks (same "real reference, not an
arbitrary number" rule as color_presets.py/presets.json), in
grain_presets.json -- separate file, does not touch the color CDL presets.

Usage:
    python3 grain.py in.mov --out out.mov
    python3 grain.py in.mov --out out.mov --preset kodak_5219_500t
    python3 grain.py --list
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

PRESETS_FILE = Path(__file__).parent / "grain_presets.json"


def load_presets() -> list[dict]:
    with open(PRESETS_FILE) as f:
        return json.load(f)


def build_filter_complex(width: int, height: int, size: float, strength: float, contrast: float) -> str:
    # Real film grain is fine and sub-pixel, no visible block structure --
    # the earlier "shrink then nearest-neighbor upscale" trick (good for
    # big soft fog blobs) produces hard-edged squares here instead, which
    # reads as a cheap digital "effect" rather than film (confirmed against
    # a real 8K grain scan reference, see DESCOBERTAS_16.2.8.md). Fixed by
    # generating noise at FULL resolution and using a tiny gaussian blur to
    # control grain size instead of a resolution trick -- 0 blur = finest/
    # sharpest grain, more blur = slightly bigger, softer clumps, but never
    # blocky.
    blur_expr = f",gblur=sigma={size}" if size > 0 else ""
    return (
        f"color=gray:size={width}x{height}:rate=24,"
        f"noise=alls={int(50 * contrast)}:allf=t,"
        f"format=gray{blur_expr},"
        f"format=yuv420p[grain];"
        f"[0:v][grain]blend=all_mode=overlay:all_opacity={strength},format=yuv420p[out]"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path, nargs="?")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--preset", default=None, help="grain preset id, see --list")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--size", type=float, default=None, help="grain size override (higher = bigger/coarser grain)")
    ap.add_argument("--strength", type=float, default=None, help="overlay opacity override, 0-1")
    ap.add_argument("--contrast", type=float, default=None, help="grain contrast override")
    args = ap.parse_args()

    presets = load_presets()
    if args.list or not args.src:
        print(f"{len(presets)} preset(s):")
        for p in presets:
            print(f"  {p['id']}  ({p['stock']})")
            print(f"      {p['description']}")
        return 0

    params = {"size": 0.4, "strength": 0.22, "contrast": 1.0}
    if args.preset:
        preset = next((p for p in presets if p["id"] == args.preset), None)
        if not preset:
            print(f"error: unknown preset '{args.preset}'. Use --list.", file=sys.stderr)
            return 1
        params.update(preset["params"])
    for key in ("size", "strength", "contrast"):
        cli_val = getattr(args, key)
        if cli_val is not None:
            params[key] = cli_val

    if not args.out:
        print("error: --out is required", file=sys.stderr)
        return 1

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "csv=p=0", str(args.src)],
        capture_output=True, text=True,
    )
    try:
        width, height = (int(v) for v in probe.stdout.strip().split(","))
    except ValueError:
        print(f"error: could not probe resolution of {args.src}: {probe.stderr}", file=sys.stderr)
        return 1

    filter_complex = build_filter_complex(width, height, params["size"], params["strength"], params["contrast"])
    cmd = [
        "ffmpeg", "-y", "-i", str(args.src),
        "-filter_complex", filter_complex, "-map", "[out]", "-map", "0:a?",
        "-c:a", "copy", "-shortest", str(args.out),
        # -shortest is required: the `color=gray` noise plate is an infinite
        # generator with no natural end, so without it ffmpeg never stops.
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:], file=sys.stderr)
        return 1

    label = args.preset or "custom"
    print(f"grain ({label}): {args.src} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
