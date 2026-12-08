#!/usr/bin/env python3
"""Cut a short preview clip around a timestamp, so a human can scrub/watch it
and pick the exact frame -- for when a single still isn't enough to judge
framing (e.g. picking the exact moment in a pan or reflection).

Usage:
    python3 preview_clip.py SOURCE.MOV --at 29.35 --before 10 --after 10 --out preview.mp4
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from _silence_utils import probe_duration


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", type=Path)
    ap.add_argument("--at", type=float, required=True, help="center timestamp, seconds")
    ap.add_argument("--before", type=float, default=10.0)
    ap.add_argument("--after", type=float, default=10.0)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    if not args.source.exists():
        print(f"error: {args.source} not found", file=sys.stderr)
        return 1

    dur = probe_duration(args.source)
    start = max(0.0, args.at - args.before)
    end = min(dur, args.at + args.after)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    # Re-encode (not stream-copy) so the cut starts exactly at `start` -- copy
    # mode snaps to the nearest keyframe, which can be seconds off on phone
    # footage with sparse keyframes.
    cmd = ["ffmpeg", "-y", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(args.source),
           "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-c:a", "aac", str(args.out)]
    subprocess.run(cmd, capture_output=True, text=True, check=True)

    print(f"source duration: {dur:.2f}s")
    print(f"preview: {start:.2f}s -> {end:.2f}s ({end - start:.2f}s), centered on {args.at:.2f}s -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
