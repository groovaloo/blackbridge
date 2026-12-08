#!/usr/bin/env python3
"""Animate a transparent logo PNG with the same zoom-from-zero /
perspective-flatten entrance as `lost_highway_credits.py`'s text cards,
so a designed logo (e.g. made in an image generator) can open the
credits sequence looking consistent with the rest.

No italic shear here (that's a text-only convention) -- just the
growth-from-zero and the perspective flatten as it "arrives".

Usage:
    python3 lost_highway_logo_card.py logo.png --out ~/Downloads/credits/00_logo.mov \
        --duration 3.5 --fps 24
"""
from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from lost_highway_credits import perspective_warp, MAX_SCALE


def render_logo_frames(logo: Image.Image, n_frames: int, width: int, height: int) -> list[Image.Image]:
    # fit the logo, at full (t=1 baseline) size, inside a safe margin
    target_w = int(width * 0.55)
    scale0 = target_w / logo.width
    base = logo.resize((target_w, int(logo.height * scale0)), Image.LANCZOS)

    ow, oh = int(width * 3.5), int(height * 3.5)
    frames = []
    for i in range(n_frames):
        t = i / max(n_frames - 1, 1)
        depth = 1.0 - 0.95 * t
        scale = 0.02 + (MAX_SCALE - 0.02) * t

        w = max(2, int(base.width * scale))
        h = max(2, int(base.height * scale))
        resized = base.resize((w, h), Image.LANCZOS)

        canvas = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
        canvas.paste(resized, ((ow - w) // 2, (oh - h) // 2), resized)
        cropped = canvas.crop(((ow - width) // 2, (oh - height) // 2, (ow - width) // 2 + width, (oh - height) // 2 + height))

        warped = perspective_warp(cropped, width, height, depth)
        frames.append(warped)
    return frames


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("logo_png", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--duration", type=float, default=3.5)
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    args = ap.parse_args()

    logo = Image.open(args.logo_png).convert("RGBA")
    n_frames = max(int(round(args.duration * args.fps)), 1)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for i, frame in enumerate(render_logo_frames(logo, n_frames, args.width, args.height)):
            frame.save(tmp_path / f"f{i:06d}.png")

        subprocess.run(
            [
                "ffmpeg", "-y", "-framerate", str(args.fps),
                "-i", str(tmp_path / "f%06d.png"),
                "-c:v", "prores_ks", "-profile:v", "4444",
                "-pix_fmt", "yuva444p10le",
                str(args.out),
            ],
            check=True,
        )
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
