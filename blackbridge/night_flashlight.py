#!/usr/bin/env python3
"""Turn a day clip into a POV night shot with a warm flashlight beam.

Fusion route tried first (build/darken/mask/track via node graph) and hit
repeated dead ends this session -- see DESCOBERTAS_16.2.8.md, "Fusion:
flashlight POV attempt abandoned for ffmpeg". Per the Nuno: the tool has to
work simply and reliably more than it has to be a Fusion expert -- this is
the same pattern already used for reverb/delay (dream_reverb.py) and CDL
grading (apply_cdl_video.py) whenever the native path is unreliable.

Two-stage look, per shot:
1. Darken (heavily -- night, not dusk) with ffmpeg `eq` (brightness+gamma,
   not contrast -- contrast fights the darkening back up on a bright
   overcast sky) plus a cool `colorbalance` and a `vignette`.
2. Generate a soft warm "old torch" beam mask (PIL/numpy, cached PNGs next
   to this script) shaped like a rounded cone from the POV (apex, near the
   bottom of frame) to a hotspot a few meters ahead (top_y) -- no crisp
   triangle edges, no floating color wash. `maskedmerge` blends between the
   dark base and a brighter/warmer re-exposure of the SAME footage using
   that mask, so the lit area is genuinely brighter, not tinted.

One set of beam parameters does NOT fit a whole edited sequence: a real
torch's beam changes shape with what's actually in front of it -- wide and
dim against an open field it can't reach, small and bright against foliage
a few centimeters from the lens (confirmed by the Nuno watching the first
full-timeline pass: same cone size looked wrong both in a big open field
and jammed against close reeds). Use --segments for a cut-by-cut render:
a JSON list of shots, each with its own beam geometry, concatenated after.

Usage:
    python3 night_flashlight.py in.mov --out out.mov
    python3 night_flashlight.py in.mov --out out.mov --half-width 0.5 --top-y 0.8
    python3 night_flashlight.py in.mov --out out.mov --segments shots.json

shots.json:
    [
      {"start": 0, "end": 4.46, "half_width": 0.5, "top_y": 0.82, "darkness": 0.75},
      {"start": 4.46, "end": 6.92, "half_width": 0.11, "top_y": 0.62},
      {"start": 6.92, "end": 33.54, "half_width": 0.05, "top_y": 0.92, "darkness": 0.9}
    ]
    Any field omitted falls back to the tool's default for that parameter.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

GRADIENT_CACHE = Path(__file__).parent / "_night_flashlight_gradient_cache"

DEFAULTS = dict(apex_x=0.5, apex_y=1.05, top_y=0.62, half_width=0.11, darkness=0.85)


def build_gradient_png(width: int, height: int, apex_x: float, apex_y: float,
                        top_y: float, half_width: float) -> Path:
    """Warm flashlight beam, old-torch style -- no crisp triangle edges at
    all. Built as smooth Gaussian falloffs (longitudinal + lateral) instead
    of a polygon, so it's inherently soft/rounded ("boleado"), like a weak
    incandescent beam rather than a modern sharp-edged LED cone: narrow and
    dim right at the POV (apex), widening and brightening toward a hotspot
    where it lands on the ground (near top_y), then dissolving into the
    dark beyond that."""
    GRADIENT_CACHE.mkdir(exist_ok=True)
    key = f"cone2_{width}x{height}_{apex_x:.3f}_{apex_y:.3f}_{top_y:.3f}_{half_width:.3f}.png"
    path = GRADIENT_CACHE / key
    if path.exists():
        return path

    xs = np.arange(width, dtype=np.float32)
    ys = np.arange(height, dtype=np.float32)
    X, Y = np.meshgrid(xs, ys)

    apex_px, apex_py = apex_x * width, apex_y * height
    top_py = top_y * height

    # t: 0 at the POV (apex), 1 at the far hotspot (top_y), >1 beyond it.
    t = (apex_py - Y) / (apex_py - top_py)
    t = np.clip(t, -0.3, 1.6)

    # Beam half-width grows smoothly (sine ease) from 0 at the apex to
    # half_width at the hotspot -- rounded flare, not a straight taper.
    local_half_width = half_width * width * np.sin(np.clip(t, 0, 1) * np.pi / 2)
    local_half_width = np.maximum(local_half_width, width * 0.01)

    u = (X - apex_px) / local_half_width
    lateral = np.exp(-0.5 * (u ** 2))  # soft Gaussian bell, no hard sides

    # Longitudinal envelope: fades in near the source, peaks just before
    # the hotspot, dissolves into darkness past it.
    fade_in = np.clip(t / 0.12, 0, 1)
    t_peak, spread_far = 0.85, 0.22
    fade_out = np.exp(-0.5 * (np.clip(t - t_peak, 0, None) / spread_far) ** 2)
    longitudinal = fade_in * fade_out

    mask = np.clip(lateral * longitudinal, 0, 1)
    mask = mask ** 1.5  # steeper falloff -- concentrated hotspot, near-black just past its edge
    mask = (mask * 255 * 0.9).astype(np.uint8)

    # Grayscale only -- this is a blend-weight matte (how much of the
    # brighter exposure shows through), not a color layer. The warmth comes
    # from grading the lifted exposure itself in ffmpeg, not from tinting
    # this mask.
    img = Image.fromarray(mask, "L")
    img.save(path)
    return path


def probe_resolution(src: Path) -> tuple[int, int]:
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "csv=p=0", str(src)],
        capture_output=True, text=True,
    )
    width, height = (int(v) for v in probe.stdout.strip().split(","))
    return width, height


def process_clip(src: Path, out: Path, width: int, height: int, *, apex_x: float,
                  apex_y: float, top_y: float, half_width: float, darkness: float,
                  start: float | None = None, end: float | None = None) -> None:
    gradient_png = build_gradient_png(width, height, apex_x, apex_y, top_y, half_width)

    brightness = -0.4 * darkness
    saturation = max(0.15, 1 - 0.6 * darkness)
    gamma = max(0.25, 1 - 0.65 * darkness)  # eq's gamma<1 darkens (gamma>1 lightens -- backwards
                                             # from what the name suggests); multiplicative, so a
                                             # bright overcast sky actually gets pulled down too

    # "dark": the night base, everywhere outside the beam.
    # "lifted": the same footage re-exposed brighter + warmer -- this is
    # what actually shows through inside the mask, not a color layer on top.
    filter_complex = (
        f"[0:v]eq=brightness={brightness}:gamma={gamma}:saturation={saturation},"
        f"colorbalance=rs=-0.05:gs=0.0:bs=0.08:rm=-0.05:bm=0.06,"
        f"vignette=PI/3.2[dark];"
        f"[0:v]eq=brightness=0.32:contrast=1.15:saturation=0.9,"
        f"colorbalance=rs=0.14:gs=0.05:bs=-0.18:rm=0.16:bm=-0.14[lifted];"
        f"[1:v]format=gray[mask];"
        f"[dark][lifted][mask]maskedmerge,format=yuv420p[out]"
    )

    cmd = ["ffmpeg", "-y"]
    if start is not None:
        cmd += ["-ss", str(start)]
    if end is not None:
        cmd += ["-t", str(end - (start or 0))]
    cmd += ["-i", str(src)]  # -ss/-t must both precede THIS -i to bind to the source,
                              # not the next input (the gradient PNG) or the output
    cmd += ["-i", str(gradient_png), "-filter_complex", filter_complex,
            "-map", "[out]", "-map", "0:a?", "-c:a", "aac", str(out)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr[-3000:])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--apex-x", type=float, default=DEFAULTS["apex_x"], help="beam source X (POV), 0-1 fraction of width")
    ap.add_argument("--apex-y", type=float, default=DEFAULTS["apex_y"], help="beam source Y, 0-1 fraction of height (>1 = below frame, as if held at hip/chest height)")
    ap.add_argument("--top-y", type=float, default=DEFAULTS["top_y"], help="how far up the beam reaches, 0-1 fraction of height (smaller = farther away, bigger = the light barely leaves the lens)")
    ap.add_argument("--half-width", type=float, default=DEFAULTS["half_width"], help="half-width of the beam at its far/top edge, fraction of frame width -- small for an open path a torch can't fill, big when foliage is right against the lens")
    ap.add_argument("--darkness", type=float, default=DEFAULTS["darkness"], help="0=no darkening, 1=near black")
    ap.add_argument("--segments", type=Path, help="JSON file: list of {start,end,apex_x,apex_y,top_y,half_width,darkness} -- one beam per shot instead of one for the whole clip, see module docstring")
    args = ap.parse_args()

    width, height = probe_resolution(args.src)

    if args.segments:
        shots = json.loads(args.segments.read_text())
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            parts = []
            for i, shot in enumerate(shots):
                params = {**DEFAULTS, **{k: v for k, v in shot.items() if k not in ("start", "end") and not k.startswith("_")}}
                part = tmp_path / f"part_{i:03d}.mov"
                process_clip(args.src, part, width, height, start=shot["start"], end=shot["end"], **params)
                parts.append(part)
                print(f"shot {i}: {shot['start']}-{shot['end']}s -> {part.name}")

            concat_list = tmp_path / "concat.txt"
            concat_list.write_text("\n".join(f"file '{p}'" for p in parts))
            cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
                   "-c", "copy", str(args.out)]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                print(result.stderr[-3000:], file=sys.stderr)
                return 1
        print(f"night+flashlight ({len(shots)} shots): {args.src} -> {args.out}")
        return 0

    try:
        process_clip(args.src, args.out, width, height, apex_x=args.apex_x, apex_y=args.apex_y,
                     top_y=args.top_y, half_width=args.half_width, darkness=args.darkness)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1

    print(f"night+flashlight: {args.src} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
