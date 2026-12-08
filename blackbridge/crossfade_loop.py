#!/usr/bin/env python3
"""Turn [0, loop_point] of a clip into a single seamless loop unit, by
crossfading the end back into the start over a short overlap -- for
footage where the loop point is close but not pixel-identical (e.g.
handheld rotation, found with find_loop_point.py), so the seam
disappears instead of jump-cutting.

Generic: works on any video, any loop point, any crossfade length. Not
a Resolve operation (no scripted crossfade-into-self on this API
version), pure ffmpeg (xfade filter).

Usage:
    python3 crossfade_loop.py video.mp4 --loop-point 32.96 --out loop_unit.mp4
    python3 crossfade_loop.py video.mp4 --loop-point 32.96 --crossfade 1.0 --out loop_unit.mp4
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def probe_fps(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    )
    num, den = result.stdout.strip().split("/")
    return float(num) / float(den)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--loop-point", type=float, required=True, help="timestamp (s) whose frame is close to frame 0")
    ap.add_argument("--crossfade", type=float, default=0.8, help="seconds of overlap to blend")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    if not args.video.exists():
        print(f"error: {args.video} not found", file=sys.stderr)
        return 1
    if args.loop_point <= args.crossfade:
        print("error: --loop-point must be greater than --crossfade", file=sys.stderr)
        return 1

    fps = probe_fps(args.video)
    body_dur = args.loop_point - args.crossfade

    # [0, loop_point] trimmed, then its own tail crossfaded into its own head:
    # take main body [0, body_dur), then xfade the last --crossfade seconds of
    # [0, loop_point] against the first --crossfade seconds of the clip.
    filter_complex = (
        f"[0:v]trim=0:{args.loop_point},setpts=PTS-STARTPTS[full];"
        f"[full]trim=0:{body_dur},setpts=PTS-STARTPTS[body];"
        f"[full]trim={body_dur}:{args.loop_point},setpts=PTS-STARTPTS[tail];"
        f"[0:v]trim=0:{args.crossfade},setpts=PTS-STARTPTS[head];"
        f"[tail][head]xfade=transition=fade:duration={args.crossfade}:offset=0[blend];"
        f"[body][blend]concat=n=2:v=1:a=0[vout]"
    )

    cmd = [
        "ffmpeg", "-y", "-i", str(args.video),
        "-filter_complex", filter_complex,
        "-map", "[vout]", "-an",
        "-r", str(fps),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        str(args.out),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-2000:], file=sys.stderr)
        return 1

    print(f"done: {args.out} (loop unit ~{args.loop_point - args.crossfade/2:.2f}s, "
          f"seam blended over {args.crossfade}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
