#!/usr/bin/env python3
"""Add soft ground fog/mist to a clip -- thickest near the bottom of frame,
fading to nothing by mid-height. Not a color-grade job (CDL can't paint a
texture), so this is ffmpeg, same reliable-fallback pattern as
night_flashlight.py/dream_reverb.py whenever the effect needs actual pixel
compositing rather than a per-channel curve.

Built entirely from ffmpeg's own filters (no external image needed):
1. `noise` on a mid-gray source -> soft-blurred (large `gblur`) into
   cloud-like blobs, drifting frame to frame (temporal noise) instead of a
   static texture.
2. A vertical gradient (via `geq`) masks it to the ground band only.
3. `blend=screen` lays it over the original at a chosen strength -- screen
   mode brightens without crushing the blacks the way an alpha wash would.

Usage:
    python3 ground_fog.py in.mov --out out.mov
    python3 ground_fog.py in.mov --out out.mov --height 0.4 --strength 0.35
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--height", type=float, default=0.35, help="how far up the fog band reaches, fraction of frame height (0-1)")
    ap.add_argument("--strength", type=float, default=0.4, help="0=invisible, 1=thick fog")
    ap.add_argument("--drift", type=float, default=8.0, help="noise grain size in the blur -- bigger = larger, slower-looking fog blobs")
    args = ap.parse_args()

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

    fog_top = 1 - args.height  # fraction of height where the fog band starts (0=top, 1=bottom)
    strength = max(0.0, min(1.0, args.strength))

    filter_complex = (
        f"color=gray:size={width}x{height}:rate=24,"
        f"noise=alls=30:allf=t+u,"
        f"gblur=sigma={args.drift}[cloud];"
        f"[cloud]geq=lum='if(gte(Y,{fog_top}*H),"
        f"255*({strength})*((Y-{fog_top}*H)/((1-{fog_top})*H)),0)':a=255[fogmask];"
        f"[0:v][fogmask]blend=all_mode=screen:all_opacity=1,format=yuv420p[out]"
    )

    cmd = [
        "ffmpeg", "-y", "-i", str(args.src),
        "-filter_complex", filter_complex, "-map", "[out]", "-map", "0:a?",
        "-c:a", "copy", str(args.out),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:], file=sys.stderr)
        return 1

    print(f"ground fog: {args.src} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
