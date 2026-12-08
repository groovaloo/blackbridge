#!/usr/bin/env python3
"""Real "ghost flare" -- the chain of round, semi-transparent circles that
appears when a bright light source reflects internally between the glass
elements of a zoom lens (camcorders, always zoom; almost never iPhone,
fixed lens + modern anti-reflective coating). Reference: David Lynch shot
Inland Empire on a Sony DSR-PD150 camcorder and gets exactly this -- not
the anamorphic horizontal streak, a chain of circular ghosts.

Generic "Lens Flare" presets (Resolve/Fusion built-in, most plugin packs)
don't follow the real optics, so they don't read as the same thing --
this tool places each ghost by the actual physics instead of eyeballing
it: each reflection lands on the straight line through the light source
and the frame center, on the FAR side of center from the light (that's
why the chain stretches across the whole frame, sun in one corner, ghosts
trailing to the opposite corner) -- not clustered near the light itself.

Usage:
    python3 lens_ghost_flare.py in.mov --out out.mov --light-x 0.15 --light-y 0.25
"""
from __future__ import annotations

import argparse
import colorsys
import random
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

GHOST_CACHE = Path(__file__).parent / "_lens_ghost_flare_cache"


def build_ghost_png(width: int, height: int, light_x: float, light_y: float,
                     count: int, strength: float, seed: int) -> Path:
    GHOST_CACHE.mkdir(exist_ok=True)
    key = f"{width}x{height}_{light_x:.3f}_{light_y:.3f}_{count}_{strength:.3f}_{seed}.png"
    path = GHOST_CACHE / key
    if path.exists():
        return path

    rng = random.Random(seed)
    lx, ly = light_x * width, light_y * height
    cx, cy = width / 2, height / 2
    # Direction from the light through center, continuing to the far side --
    # this is the real optical axis the reflections travel along.
    dx, dy = cx - lx, cy - ly

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    xs = np.arange(width, dtype=np.float32)
    ys = np.arange(height, dtype=np.float32)
    X, Y = np.meshgrid(xs, ys)
    rgba = np.zeros((height, width, 4), dtype=np.float64)

    # t=0 is the light itself, t=1 is the frame center, t>1 crosses to the
    # far side -- most visible ghosts sit past center (t in ~0.8-2.2), a
    # couple of small ones stay close to the light, matching real photos
    # of this effect (a sparse scatter, not evenly spaced beads).
    t_positions = sorted(rng.uniform(0.15, 2.3) for _ in range(count))
    for i, t in enumerate(t_positions):
        gx, gy = lx + dx * t, ly + dy * t
        # Ghosts shrink and dim the farther they sit from the light along
        # the axis, small random jitter on size/opacity for irregularity.
        falloff = max(0.15, 1.0 - abs(t - 1.0) / 2.3)
        radius = (0.015 + 0.05 * falloff) * width * rng.uniform(0.6, 1.3)
        alpha = strength * falloff * rng.uniform(0.5, 1.0)
        # Slight chromatic fringe (real internal-reflection ghosts show
        # this) -- pick a soft hue per ring, mostly warm/cool pastel, not
        # saturated cartoon colors.
        hue = rng.choice([0.11, 0.55, 0.08, 0.6, 0.15])  # amber/cyan-ish family
        r, g, b = colorsys.hsv_to_rgb(hue, rng.uniform(0.25, 0.5), 1.0)

        dist = np.sqrt((X - gx) ** 2 + (Y - gy) ** 2)
        ring = np.exp(-0.5 * ((dist - radius) / (radius * 0.35)) ** 2)  # thin ring
        core = np.exp(-0.5 * (dist / (radius * 0.5)) ** 2) * 0.4  # soft filled core
        mask = np.clip(ring + core, 0, 1) * alpha

        rgba[..., 0] += r * mask
        rgba[..., 1] += g * mask
        rgba[..., 2] += b * mask
        rgba[..., 3] = np.maximum(rgba[..., 3], mask)

    rgba[..., :3] = np.clip(rgba[..., :3], 0, 1) * 255
    rgba[..., 3] = np.clip(rgba[..., 3], 0, 1) * 255
    Image.fromarray(rgba.astype(np.uint8), "RGBA").save(path)
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--light-x", type=float, required=True, help="light source X, 0-1 fraction of width")
    ap.add_argument("--light-y", type=float, required=True, help="light source Y, 0-1 fraction of height")
    ap.add_argument("--count", type=int, default=7, help="number of ghost circles")
    ap.add_argument("--strength", type=float, default=0.55, help="overall opacity, 0-1")
    ap.add_argument("--seed", type=int, default=1, help="change for a different scatter pattern")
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

    ghost_png = build_ghost_png(width, height, args.light_x, args.light_y, args.count, args.strength, args.seed)

    filter_complex = (
        f"[1:v]format=rgba[ghost];"
        f"[0:v][ghost]overlay=0:0:format=auto,format=yuv420p[out]"
    )
    cmd = [
        "ffmpeg", "-y", "-i", str(args.src), "-i", str(ghost_png),
        "-filter_complex", filter_complex, "-map", "[out]", "-map", "0:a?",
        "-c:a", "copy", "-shortest", str(args.out),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:], file=sys.stderr)
        return 1

    print(f"lens ghost flare: {args.src} -> {args.out}")
    print(f"ghost plate cached at {ghost_png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
