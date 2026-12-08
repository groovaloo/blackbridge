#!/usr/bin/env python3
"""Make a restrained, organic digital push-in from a real handheld shot.

This is deliberately not a "find the answer" zoom.  It retains the motion
already present in the camera footage and adds a small, asymmetric drift while
slowly increasing scale.  It is for a suggestion of attention or unease, not a
perfectly locked move onto a precise object.

The generated H.264 clip keeps the HLG/Rec.2020 colour tags of an iPhone HDR
source, so Resolve Color Management can still transform it to the project's
Rec.709 SDR output.

Example:
  python3 organic_zoom.py material_em_uso/28_hotel_fachada_lateral.MOV \
      --out material_em_uso/hotel_organic_push_v1.mp4
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def probe(path: Path) -> tuple[int, int, float]:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate:format=duration",
         "-of", "json", str(path)], capture_output=True, text=True, check=True,
    )
    data = json.loads(result.stdout)
    stream = data["streams"][0]
    num, den = stream["r_frame_rate"].split("/")
    return int(stream["width"]), int(stream["height"]), float(data["format"]["duration"])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--zoom", type=float, default=1.32,
                    help="final scale; keep below 1.4 for this 1080p source (default: 1.32)")
    ap.add_argument("--target-x", type=float, default=0.67,
                    help="suggested horizontal area of interest, 0=left, 1=right (default: 0.67)")
    ap.add_argument("--target-y", type=float, default=0.50,
                    help="suggested vertical area of interest, 0=top, 1=bottom (default: 0.50)")
    ap.add_argument("--fps", type=int, default=24)
    args = ap.parse_args()
    if not args.video.is_file():
        ap.error(f"input not found: {args.video}")
    if not 1.0 < args.zoom <= 1.5:
        ap.error("--zoom must be greater than 1.0 and no more than 1.5")
    if not 0 <= args.target_x <= 1 or not 0 <= args.target_y <= 1:
        ap.error("--target-x and --target-y must be between 0 and 1")

    width, height, duration = probe(args.video)
    frames = max(2, round(duration * args.fps))
    # Ease in/out scale. X begins drifting earlier; Y catches up later. The
    # low-amplitude sine terms avoid a mechanical diagonal without pretending
    # to be a large handheld shake (the source already supplies that motion).
    progress = f"(on/{frames - 1})"
    ease = f"({progress}*{progress}*(3-2*{progress}))"
    zoom = f"(1+{args.zoom - 1:.6f}*{ease})"
    x_center = f"({args.target_x:.6f}+0.012*sin(2*PI*{progress})-0.008*sin(5*PI*{progress}))"
    y_center = f"({args.target_y:.6f}-0.010*sin(PI*{progress})+0.006*sin(4*PI*{progress}))"
    x = f"min(max({x_center}*iw-iw/{zoom}/2,0),iw-iw/{zoom})"
    y = f"min(max({y_center}*ih-ih/{zoom}/2,0),ih-ih/{zoom})"
    vf = f"fps={args.fps},zoompan=z='{zoom}':x='{x}':y='{y}':d=1:s={width}x{height}:fps={args.fps}"

    args.out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-i", str(args.video), "-vf", vf, "-an",
        "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
        # x264 writes these HLG tags reliably; generic ffmpeg output options
        # are ignored by some x264 builds.
        "-x264-params", "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc",
        "-movflags", "+faststart", str(args.out),
    ]
    print("building restrained organic push-in")
    print(f"  source: {width}x{height}, {duration:.2f}s")
    print(f"  scale: 1.00 -> {args.zoom:.2f}; suggested area: ({args.target_x:.2f}, {args.target_y:.2f})")
    subprocess.run(cmd, check=True)
    print(f"done: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
