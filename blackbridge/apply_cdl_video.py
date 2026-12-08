#!/usr/bin/env python3
"""Apply a named CDL preset (presets.json, same as color_presets.py /
apply_cdl.py) to a whole video file, entirely outside Resolve.

Why this exists: Resolve's render queue on this machine had accumulated
stale jobs from other sessions that couldn't be cleared by script
(`DeleteRenderJob` doesn't exist in this version either -- see
DESCOBERTAS_16.2.8.md), blocking new renders from actually running.
Rather than fight the queue, this reuses apply_cdl.py's exact CDL math
(the same numbers TimelineItem:SetCDL would use) baked into a 3D LUT
cube, applied via ffmpeg's lut3d filter -- same technique as
hlg_to_sdr_normalize.py, proven to work on this machine's ffmpeg build.

Usage:
    python3 apply_cdl_video.py video.mov --preset georgy_rerberg_mirror --out video_graded.mov
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from apply_cdl import apply_cdl, load_presets, parse_triplet

LUT_SIZE = 33


def build_lut_cube(preset: dict, out_path: Path) -> None:
    cdl = preset["cdl"]
    slope = parse_triplet(cdl["slope"])
    offset = parse_triplet(cdl["offset"])
    power = parse_triplet(cdl["power"])
    saturation = float(cdl["saturation"])

    n = LUT_SIZE
    ramp = np.linspace(0.0, 1.0, n)
    b, g, r = np.meshgrid(ramp, ramp, ramp, indexing="ij")  # loop order matches .cube spec: R fastest
    grid = np.stack([r, g, b], axis=-1).reshape(-1, 3)
    graded = apply_cdl(grid, slope, offset, power, saturation)

    with open(out_path, "w") as f:
        f.write(f"LUT_3D_SIZE {n}\n")
        for row in graded:
            f.write(f"{row[0]:.6f} {row[1]:.6f} {row[2]:.6f}\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--preset", required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    presets = {p["id"]: p for p in load_presets()}
    if args.preset not in presets:
        print(f"error: unknown preset '{args.preset}'", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        lut_path = Path(tmp) / "grade.cube"
        build_lut_cube(presets[args.preset], lut_path)

        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(args.video),
                "-vf", f"lut3d={lut_path}",
                # sem isto o ffmpeg escolhe yuv444p / High 4:4:4 Predictive,
                # que o Resolve 16.2.8 NAO descodifica (o clip entra offline /
                # AppendToTimeline nao pega). yuv420p + faststart = legivel.
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16",
                "-preset", "medium", "-movflags", "+faststart",
                "-c:a", "copy",
                str(args.out),
            ],
            check=True, capture_output=True,
        )

    print(f"applied '{args.preset}' -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
