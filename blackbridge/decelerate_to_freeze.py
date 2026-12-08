#!/usr/bin/env python3
"""Take a clip, keep it at normal speed up to --cut-at (seconds from the
start), then decelerate smoothly from there to the end of the source,
optionally holding the very last frame as a freeze for --hold seconds.

Built for the "let the audience actually look at it" opposite of
organic_zoom.py's push-in and speed_ramp.py's whip-fast glance: instead
of rushing past a subject, this eases to a stop on it, then holds.

Uses the same closed-form speed-ramp math as speed_ramp.py (see that
file's docstring), applied only to the tail segment after --cut-at;
the head stays byte-identical/full quality (stream copy, no re-encode).

Usage:
    python3 decelerate_to_freeze.py source.mov --cut-at 47.0 --out out.mp4
    python3 decelerate_to_freeze.py source.mov --cut-at 47.0 --out out.mp4 \
        --end-speed 0.15 --hold 1.0
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from speed_ramp import probe_duration  # noqa: E402


def run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-2000:], file=sys.stderr)
        raise SystemExit(1)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--cut-at", type=float, required=True,
                     help="seconds from the start where normal speed ends and deceleration begins")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--end-speed", type=float, default=0.15,
                     help="speed at the very end of the ramp (default 0.15 -- near-stop, not literal 0)")
    ap.add_argument("--hold", type=float, default=1.0,
                     help="seconds to freeze the last frame after the ramp, for the audience to look (default 1.0)")
    ap.add_argument("--fps", type=int, default=24)
    args = ap.parse_args()

    if not args.video.is_file():
        ap.error(f"input not found: {args.video}")

    total = probe_duration(args.video)
    if args.cut_at <= 0 or args.cut_at >= total:
        ap.error(f"--cut-at must be between 0 and the source duration ({total:.2f}s)")

    tmp = args.out.parent / f".{args.out.stem}_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    head = tmp / "head.mov"
    tail_src = tmp / "tail_src.mov"
    tail_ramped = tmp / "tail_ramped.mp4"
    freeze = tmp / "freeze.mp4"

    print(f"source: {total:.2f}s, cutting at {args.cut_at:.2f}s "
          f"(head normal, tail 1.0x -> {args.end_speed}x, then {args.hold:.2f}s freeze)")

    # head: untouched, full quality
    run(["ffmpeg", "-y", "-i", str(args.video), "-t", f"{args.cut_at:.4f}", "-c", "copy", str(head)])

    # tail: cut then speed-ramp down (reuses speed_ramp.py's math via its own process,
    # so this file doesn't duplicate the setpts/log formula)
    run(["ffmpeg", "-y", "-ss", f"{args.cut_at:.4f}", "-i", str(args.video), "-c", "copy", str(tail_src)])
    run([sys.executable, str(Path(__file__).parent / "speed_ramp.py"), str(tail_src),
         "--out", str(tail_ramped), "--start-speed", "1.0", "--end-speed", str(args.end_speed),
         "--fps", str(args.fps), "--interpolate"])

    # freeze: hold the last frame of the ramped tail
    if args.hold > 0:
        run(["ffmpeg", "-y", "-sseof", "-0.05", "-i", str(tail_ramped), "-frames:v", "1", str(tmp / "lastframe.jpg")])
        run(["ffmpeg", "-y", "-loop", "1", "-i", str(tmp / "lastframe.jpg"), "-t", f"{args.hold:.2f}",
             "-vf", f"fps={args.fps},format=yuv420p", "-c:v", "libx264", "-crf", "17", str(freeze)])

    # concat: head + ramped tail (+ freeze)
    parts = [head, tail_ramped] + ([freeze] if args.hold > 0 else [])
    filter_inputs = "".join(f"[{i}:v]fps={args.fps},format=yuv420p[v{i}];" for i in range(len(parts)))
    concat_labels = "".join(f"[v{i}]" for i in range(len(parts)))
    filter_complex = f"{filter_inputs}{concat_labels}concat=n={len(parts)}:v=1:a=0[outv]"

    cmd = ["ffmpeg", "-y"]
    for p in parts:
        cmd += ["-i", str(p)]
    cmd += ["-filter_complex", filter_complex, "-map", "[outv]",
            "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(args.out)]
    run(cmd)

    for f in [head, tail_src, tail_ramped, freeze, tmp / "lastframe.jpg"]:
        f.unlink(missing_ok=True)
    tmp.rmdir()

    print(f"done: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
