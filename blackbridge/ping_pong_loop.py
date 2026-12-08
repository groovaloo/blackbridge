#!/usr/bin/env python3
"""Turn a clip that doesn't close into a true 360 (e.g. handheld footage
where start and end frames don't match) into a seamless loop by playing
it forward then immediately backward -- forward-end frame and
backward-start frame are identical by construction, so there is no seam
to hide, no crossfade needed, no ghosting.

Not a Resolve operation: the Resolve 16.2.8 scripting API has no exposed
way to reverse a clip or change its speed (checked resolve_scripting_api.txt,
including the deprecated-functions list -- nothing there either). This is
a genuine gap, not a shortcut -- see DESCOBERTAS_16.2.8.md.

Usage:
    python3 ping_pong_loop.py IMG_0255.MOV --out loop.mp4
    python3 ping_pong_loop.py IMG_0255.MOV --out loop.mp4 --no-audio
    python3 ping_pong_loop.py IMG_0255.MOV --out loop.mp4 --repeats 2
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


def run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(cmd)}\n{result.stderr[-2000:]}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--no-audio", action="store_true", help="drop audio (handheld wind/water noise usually isn't wanted)")
    ap.add_argument("--repeats", type=int, default=1, help="how many forward+backward cycles to concatenate")
    args = ap.parse_args()

    if not args.video.exists():
        print(f"error: {args.video} not found", file=sys.stderr)
        return 1

    tmpdir = Path(tempfile.mkdtemp(prefix="ping_pong_"))
    try:
        reversed_path = tmpdir / "reversed.mp4"
        vf = "reverse"
        af = [] if args.no_audio else ["-af", "areverse"]
        print("1/3 building reversed pass...")
        run(["ffmpeg", "-y", "-i", str(args.video), "-vf", vf, *af,
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(reversed_path)])

        forward_path = tmpdir / "forward.mp4"
        print("2/3 building forward pass (re-encoded to match)...")
        v_only = [] if not args.no_audio else ["-an"]
        run(["ffmpeg", "-y", "-i", str(args.video), *v_only,
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(forward_path)])

        concat_file = tmpdir / "concat.txt"
        with open(concat_file, "w") as f:
            for _ in range(args.repeats):
                f.write(f"file '{forward_path}'\n")
                f.write(f"file '{reversed_path}'\n")

        print("3/3 concatenating forward + backward...")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
             "-c", "copy", str(args.out)])

        print(f"done: {args.out}")
        return 0
    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
