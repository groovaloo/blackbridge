#!/usr/bin/env python3
"""Named audio-cleanup presets, applied via cinematic_audio_cleanup.py's
filter chain -- same architecture as color_presets.py/presets.json (a named
starting point you react to and refine, not a black box).

Data lives in audio_presets.json -- one entry per scenario/style (not per
clip), so it stays generic and reusable, same rule as
cinematic_audio_cleanup.py itself.

Usage:
    python3 audio_presets.py --list
    python3 audio_presets.py natural_body in.wav --out out.wav
    python3 audio_presets.py foley_punch in.wav --out out.wav --body-db 5.5
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from cinematic_audio_cleanup import build_filter_chain

PRESETS_FILE = Path(__file__).parent / "audio_presets.json"


def load_presets() -> list[dict]:
    with open(PRESETS_FILE) as f:
        return json.load(f)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("preset_id", nargs="?", help="preset id to apply")
    ap.add_argument("src", nargs="?", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--list", action="store_true")
    # Optional per-call overrides, same names as cinematic_audio_cleanup.py.
    ap.add_argument("--highpass", type=float, default=None)
    ap.add_argument("--denoise", type=float, default=None)
    ap.add_argument("--body-hz", type=float, default=None)
    ap.add_argument("--body-db", type=float, default=None)
    ap.add_argument("--presence-db", type=float, default=None)
    ap.add_argument("--comp-ratio", type=float, default=None)
    ap.add_argument("--target-db", type=float, default=None)
    args = ap.parse_args()

    presets = load_presets()

    if args.list or not args.preset_id:
        print(f"{len(presets)} preset(s):")
        for p in presets:
            print(f"  {p['id']}")
            print(f"      {p['description']}")
        return 0

    preset = next((p for p in presets if p["id"] == args.preset_id), None)
    if not preset:
        print(f"error: unknown preset id '{args.preset_id}'. Use --list to see options.", file=sys.stderr)
        return 1

    if not args.src or not args.out:
        print("error: src and --out are required when applying a preset.", file=sys.stderr)
        return 1

    params = dict(preset["params"])
    for key in ("highpass", "denoise", "presence_db", "comp_ratio", "target_db"):
        cli_val = getattr(args, key)
        if cli_val is not None:
            params[key] = cli_val
    if args.body_hz is not None:
        params["body_hz"] = args.body_hz
    if args.body_db is not None:
        params["body_db"] = args.body_db

    chain = build_filter_chain(
        params["highpass"], params["denoise"],
        params["body_hz"], params["body_db"], params["body_q"],
        params["presence_hz"], params["presence_db"], params["presence_q"],
        params["comp_threshold"], params["comp_ratio"], params["target_db"],
    )

    cmd = ["ffmpeg", "-y", "-i", str(args.src), "-af", chain, str(args.out)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:], file=sys.stderr)
        return 1

    print(f"applied '{preset['id']}' to {args.src} -> {args.out}")
    print(f"chain: {chain}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
