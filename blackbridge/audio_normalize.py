#!/usr/bin/env python3
"""Normalize an audio file's peak level, generic to any WAV -- one
processing step every sound in sound_library/ (and any rendered mix)
can go through, instead of each generator hand-tuning its own gain.

Peak normalization only (bring the loudest sample to --target-db,
default -1.0 dBFS) -- NOT loudness/LUFS normalization. Peak is what
matters right now (consistent headroom across assets, no clipping);
perceived-loudness matching across the whole mix is a mastering-stage
decision (see Nuno's note, 12/08/2026: normalize everything now for
consistency, decide the rest at final mastering) -- do that later with
ffmpeg's loudnorm filter, once the full mix exists to judge against,
not per-asset here.

Requires SoX on PATH (`brew install sox`).

Usage:
    python3 audio_normalize.py in.wav --out out.wav
    python3 audio_normalize.py in.wav --out out.wav --target-db -3.0
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def normalize(src: Path, dst: Path, target_db: float = -1.0) -> None:
    subprocess.run(
        ["sox", str(src), str(dst), "norm", str(target_db)],
        check=True,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--target-db", type=float, default=-1.0, help="target peak level in dBFS (default -1.0)")
    args = ap.parse_args()

    normalize(args.src, args.out, args.target_db)
    print(f"normalized {args.src} -> {args.out} (peak {args.target_db} dBFS)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
