#!/usr/bin/env python3
"""Heavy reverb + delay for a "this isn't real anymore" dream texture.

Not scriptable inside Resolve at all -- Fairlight has zero API surface on
this version (no EQ/preset/effect method works, confirmed in
DESCOBERTAS_16.2.8.md). This is the external fallback for that specific
confirmed hole, not a first choice.

Built from primitives this ffmpeg build actually has (no `afreeverb` here) --
a dense multi-tap `aecho` cloud stands in for reverb, chained into a second
long-tail `aecho` for the decay, then darkened with a lowpass so it reads as
"far away/underwater" instead of a clean slapback echo.

Usage:
    python3 dream_reverb.py in.wav --out out.wav
    python3 dream_reverb.py in.wav --out out.wav --intensity heavy
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

PRESETS = {
    "mild": {
        "cloud": "aecho=0.7:0.6:40|90|160:0.35|0.25|0.15",
        "tail": "aecho=0.8:0.7:280|520:0.35|0.2",
        "lowpass": 5000,
    },
    "heavy": {
        "cloud": "aecho=0.8:0.9:35|70|120|190|300:0.55|0.45|0.35|0.25|0.15",
        "tail": "aecho=0.9:0.85:450|800|1300:0.5|0.35|0.2",
        "lowpass": 3200,
    },
}


def build_filter_chain(preset: dict) -> str:
    return f"{preset['cloud']},{preset['tail']},lowpass=f={preset['lowpass']}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--intensity", choices=list(PRESETS), default="heavy")
    args = ap.parse_args()

    chain = build_filter_chain(PRESETS[args.intensity])
    cmd = ["ffmpeg", "-y", "-i", str(args.src), "-af", chain, str(args.out)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:], file=sys.stderr)
        return 1

    print(f"'{args.intensity}' aplicado: {args.src} -> {args.out}")
    print(f"chain: {chain}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
