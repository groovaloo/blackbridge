#!/usr/bin/env python3
"""Extract frames from a video at a fixed interval, so an LLM can "see" it.

Resolve's own GetCurrentClipThumbnailImage() only returns whatever frame the
playhead is already on, and SetCurrentTimecode() doesn't exist on this
version (confirmed in DESCOBERTAS_16.2.8.md) -- there is no way to script a
sweep across a clip through the Resolve API on 16.2.8. This works directly
on the file instead, bypassing Resolve entirely, which is also just more
reliable in general (doesn't need the bridge running, doesn't care which
project/timeline is open).

Usage:
    python3 frame_sampler.py CLIP.MOV --out-dir ./frames --every 2.0
    python3 frame_sampler.py CLIP.MOV --out-dir ./frames --count 6   # evenly spaced
    python3 frame_sampler.py CLIP.MOV --out-dir ./frames            # auto: scaled to duration

With neither --every nor --count, frame count scales with clip duration
(roughly 1/sec, clamped 6-24) instead of a fixed number for every clip --
16 frames of a 3s clip is mostly near-duplicates, and 16 of a 5-minute
clip misses almost everything (see DESCOBERTAS_16.2.8.md, "amostragem
adaptada ao movimento" -- this is the simple duration-based half of that,
not full motion-adaptive sampling).

Requires ffmpeg/ffprobe on PATH. Stdlib only otherwise.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from _silence_utils import probe_duration


def extract_frame(src: Path, t: float, out: Path) -> None:
    cmd = ["ffmpeg", "-y", "-ss", f"{t:.3f}", "-i", str(src),
           "-frames:v", "1", "-q:v", "3", str(out)]
    subprocess.run(cmd, capture_output=True, text=True, check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--prefix", type=str, default=None)
    ap.add_argument("--every", type=float, default=None, help="seconds between frames")
    ap.add_argument("--count", type=int, default=None, help="evenly-spaced frame count (alternative to --every)")
    ap.add_argument("--skip-ends", type=float, default=0.0,
                     help="seconds to stay away from the very start/end (avoids black frames, fades)")
    args = ap.parse_args()

    if not args.video.exists():
        print(f"error: {args.video} not found", file=sys.stderr)
        return 1

    args.out_dir.mkdir(parents=True, exist_ok=True)
    prefix = args.prefix or args.video.stem

    dur = probe_duration(args.video)

    if not args.every and not args.count:
        args.count = max(6, min(24, round(dur)))
        print(f"auto: {dur:.1f}s -> {args.count} frame(s)")
    # Seeking to the exact EOF timestamp fails (no frame there to grab) --
    # found the hard way testing on the lagoon clips. Stay a hair before it.
    eof_margin = 0.15
    lo, hi = args.skip_ends, dur - max(args.skip_ends, eof_margin)
    if hi <= lo:
        lo, hi = 0.0, max(dur - eof_margin, 0.0)

    if args.count:
        n = args.count
        step = (hi - lo) / (n - 1) if n > 1 else 0
        timestamps = [lo + i * step for i in range(n)]
    else:
        timestamps = []
        t = lo
        while t <= hi:
            timestamps.append(t)
            t += args.every

    print(f"duration: {dur:.2f}s, extracting {len(timestamps)} frame(s)")
    for i, t in enumerate(timestamps, start=1):
        out = args.out_dir / f"{prefix}_t{t:07.2f}s.jpg"
        extract_frame(args.video, t, out)
        print(f"  {i:02d}  t={t:7.2f}s  {out.name}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
