#!/usr/bin/env python3
"""Apply a continuous, linear speed ramp to a clip: playback speed increases
smoothly from --start-speed at the first frame to --end-speed at the last
frame (e.g. 0.5x -> 2.0x = starts twice as slow as normal, ends twice as
fast, ramping the whole way, not in steps).

Not a Resolve operation: the 16.2.8 scripting API has no exposed way to
set clip speed or retime at all (checked resolve_scripting_api.txt,
nothing under Speed/Retime/TimeRemap) -- genuine gap, same class as
reverse (see DESCOBERTAS_16.2.8.md). Runs on an already-Resolve-graded
file, so the color stays 100% real, only timing changes here.

Math: if speed(t) ramps linearly in SOURCE time from a=start_speed to
b=end_speed over the clip's duration T, the output timestamp for a frame
at source time t is the integral of 1/speed from 0 to t. With
k=(b-a)/T, that integral has a closed form:
    output_time(t) = (1/k) * ln(1 + (k/a)*t)
This is fed straight to ffmpeg's setpts filter, then conformed to a
constant output frame rate with fps= (which naturally holds frames
during the slow part and drops frames during the fast part -- there is
no optical-flow interpolation here, see --interpolate).

Usage:
    python3 speed_ramp.py graded.mov --out ramped.mp4
    python3 speed_ramp.py graded.mov --out ramped.mp4 --start-speed 0.5 --end-speed 2.0
    python3 speed_ramp.py graded.mov --out ramped.mp4 --interpolate   # smoother but much slower to encode
"""
from __future__ import annotations

import argparse
import math
import subprocess
import sys
from pathlib import Path


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {result.stderr}")
    return float(result.stdout.strip())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--start-speed", type=float, default=0.5)
    ap.add_argument("--end-speed", type=float, default=2.0)
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--no-audio", action="store_true", default=True,
                     help="drop audio (default: on -- variable speed needs separate audio handling, not done here)")
    ap.add_argument("--interpolate", action="store_true",
                     help="use minterpolate for smoother motion (much slower to encode on this hardware)")
    args = ap.parse_args()

    if not args.video.exists():
        print(f"error: {args.video} not found", file=sys.stderr)
        return 1
    if args.start_speed <= 0 or args.end_speed <= 0:
        print("error: speeds must be > 0", file=sys.stderr)
        return 1

    T = probe_duration(args.video)
    a = args.start_speed
    b = args.end_speed
    k = (b - a) / T

    if abs(k) < 1e-9:
        setpts_expr = f"(T/{a})/TB"
    else:
        setpts_expr = f"((1/{k})*log(1+({k}/{a})*T))/TB"

    out_duration = (1 / k) * math.log(1 + (k / a) * T) if abs(k) > 1e-9 else T / a
    print(f"source duration: {T:.2f}s -> ramped duration: {out_duration:.2f}s "
          f"({a}x at start, {b}x at end)")

    vf_parts = [f"setpts={setpts_expr}"]
    if args.interpolate:
        vf_parts.append(f"minterpolate=fps={args.fps}:mi_mode=mci:mc_mode=aobmc:vsbmc=1")
    else:
        vf_parts.append(f"fps={args.fps}")
    vf = ",".join(vf_parts)

    cmd = ["ffmpeg", "-y", "-i", str(args.video), "-vf", vf]
    if args.no_audio:
        cmd += ["-an"]
    else:
        print("warning: --no-audio is off but audio speed isn't ramped -- it will be out of sync", file=sys.stderr)
        cmd += ["-c:a", "copy"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(args.out)]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-2000:], file=sys.stderr)
        return 1

    print(f"done: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
