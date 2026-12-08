#!/usr/bin/env python3
"""Apply an ASC CDL grade (the same slope/offset/power/saturation values
stored in presets.json) directly to a still image or batch of images.

This does NOT go through Resolve -- it's the same CDL math
(TimelineItem:SetCDL applies inside Resolve), just computed directly on
pixels with numpy. Useful for quickly generating a labeled comparison set
across many presets without rendering 23 times through the Resolve
pipeline (untested/slow for a batch like this -- see DESCOBERTAS_16.2.8.md).

ASC CDL formula per channel, in 0-1 float:
    out = clip(in * slope + offset, 0, 1) ** power
Then saturation, blending toward Rec.709 luma:
    out_c = luma + saturation * (out_c - luma)

Usage:
    python3 apply_cdl.py frame.jpg --preset sven_nykvist_the_sacrifice --out graded.jpg
    python3 apply_cdl.py frame.jpg --all --out-dir ./compare --label
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

PRESETS_FILE = Path(__file__).parent / "presets.json"


def load_presets() -> list[dict]:
    with open(PRESETS_FILE) as f:
        return json.load(f)


def apply_cdl(img: np.ndarray, slope: list[float], offset: list[float],
              power: list[float], saturation: float) -> np.ndarray:
    out = np.clip(img * slope + offset, 0.0, 1.0)
    out = np.power(out, power)
    luma = 0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]
    luma = luma[..., None]
    out = luma + saturation * (out - luma)
    return np.clip(out, 0.0, 1.0)


def parse_triplet(s: str) -> list[float]:
    return [float(x) for x in s.split()]


def grade_image(src_arr: np.ndarray, preset: dict) -> np.ndarray:
    cdl = preset["cdl"]
    return apply_cdl(
        src_arr,
        parse_triplet(cdl["slope"]),
        parse_triplet(cdl["offset"]),
        parse_triplet(cdl["power"]),
        float(cdl["saturation"]),
    )


def label_image(img: Image.Image, text: str) -> Image.Image:
    img = img.copy()
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    bar_h = 28
    draw.rectangle([0, img.height - bar_h, img.width, img.height], fill=(0, 0, 0))
    draw.text((8, img.height - bar_h + 7), text, fill=(255, 255, 0), font=font)
    return img


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", type=Path)
    ap.add_argument("--preset", type=str, default=None, help="single preset id")
    ap.add_argument("--all", action="store_true", help="apply every preset in presets.json")
    ap.add_argument("--out", type=Path, default=None, help="output path (single --preset mode)")
    ap.add_argument("--out-dir", type=Path, default=None, help="output dir (--all mode)")
    ap.add_argument("--label", action="store_true", help="burn the colorist/film name onto each image")
    args = ap.parse_args()

    if not args.image.exists():
        print(f"error: {args.image} not found", file=sys.stderr)
        return 1

    presets = load_presets()
    src = Image.open(args.image).convert("RGB")
    src_arr = np.asarray(src).astype(np.float64) / 255.0

    if args.all:
        if not args.out_dir:
            print("error: --all needs --out-dir", file=sys.stderr)
            return 1
        args.out_dir.mkdir(parents=True, exist_ok=True)
        for p in presets:
            out_arr = grade_image(src_arr, p)
            out_img = Image.fromarray((out_arr * 255).astype(np.uint8))
            if args.label:
                out_img = label_image(out_img, f"{p['colorist']} -- {p['film']} ({p['year']})")
            out_path = args.out_dir / f"{p['id']}.jpg"
            out_img.save(out_path, quality=92)
            print(f"  {p['id']} -> {out_path.name}")
        print(f"{len(presets)} image(s) written to {args.out_dir}")
        return 0

    if not args.preset or not args.out:
        print("error: give --preset ID --out PATH, or --all --out-dir DIR", file=sys.stderr)
        return 1

    preset = next((p for p in presets if p["id"] == args.preset), None)
    if not preset:
        print(f"error: unknown preset id '{args.preset}'", file=sys.stderr)
        return 1

    out_arr = grade_image(src_arr, preset)
    out_img = Image.fromarray((out_arr * 255).astype(np.uint8))
    if args.label:
        out_img = label_image(out_img, f"{preset['colorist']} -- {preset['film']} ({preset['year']})")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    out_img.save(args.out, quality=92)
    print(f"{args.preset} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
