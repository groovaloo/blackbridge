#!/usr/bin/env python3
"""Turn thin/noisy phone-mic audio into something more cinematic, without
Fairlight -- generic, not tied to any one clip's problem.

Why this exists: DaVinci Resolve's Fairlight page (EQ, dynamics,
FairlightFX, presets) has NO scripting API at all, confirmed 14/08/2026 by
cross-checking against the newer Resolve Studio docs too (docs_original/
reference/api-limitations.md -- "There is no API to set clip or track
volume, pan, EQ, audio automation, or to add/configure FairlightFX"). If
even the paid Studio version doesn't expose this, our 16.2.8 Free
definitely doesn't either -- it's not a version gap, the whole page is
UI-only. So instead of trying to drive Fairlight presets by script (which
would mean computer-use, ruled out for this project -- see CLAUDE.md), this
rebuilds the useful part of a "quick cinematic cleanup" preset chain with
ffmpeg, entirely outside Resolve.

Chain (in order), each stage independently toggleable:
1. highpass  -- remove sub-bass rumble/handling noise below --highpass Hz.
   Off by default (0) -- most phone-mic recordings without wind don't need
   this, and it can thin out low-end punch on things like footstep thuds.
2. afftdn    -- FFT noise reduction, removes steady mic hiss/room tone.
3. equalizer (body) -- low-mid warmth/fullness boost (default off; try
   +3 to +5dB around 200Hz). Phone mics are physically tiny and roll off
   the low-mids, which is what reads as "thin"/"tinny" even after
   denoising -- this is the fix for that, distinct from the presence
   stage below (which is about clarity/detail, not warmth/fullness).
4. equalizer (presence) -- gentle presence boost (default +3dB around
   3.5kHz) for clarity on breath/voice/foley detail without harshness.
5. acompressor -- evens out dynamic range (quiet breathing vs. a loud
   transient like a footstep or kick) while keeping the transient's punch
   (moderate attack, not fast enough to squash it flat).
6. peak normalize to --target-db (same tool/logic as audio_normalize.py,
   folded in here so this is a single pass instead of two).

Usage:
    python3 cinematic_audio_cleanup.py in.wav --out out.wav
    python3 cinematic_audio_cleanup.py in.wav --out out.wav --highpass 80
    python3 cinematic_audio_cleanup.py in.wav --out out.wav --denoise 18 --presence-db 4.5

Tune per clip -- there's no universal preset, same as Fairlight's own
presets are starting points, not final answers. Requires ffmpeg on PATH.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def build_filter_chain(
    highpass_hz: float,
    denoise_db: float,
    body_hz: float,
    body_db: float,
    body_q: float,
    presence_hz: float,
    presence_db: float,
    presence_q: float,
    comp_threshold_db: float,
    comp_ratio: float,
    target_db: float,
) -> str:
    stages = []
    if highpass_hz > 0:
        stages.append(f"highpass=f={highpass_hz}")
    if denoise_db > 0:
        stages.append(f"afftdn=nr={denoise_db}")
    if body_db != 0:
        stages.append(f"equalizer=f={body_hz}:width_type=q:w={body_q}:g={body_db}")
    if presence_db != 0:
        stages.append(f"equalizer=f={presence_hz}:width_type=q:w={presence_q}:g={presence_db}")
    if comp_ratio > 1:
        stages.append(
            f"acompressor=threshold={comp_threshold_db}dB:ratio={comp_ratio}:attack=15:release=200:makeup=1"
        )
    # Peak normalize last, folded in (same approach as audio_normalize.py).
    stages.append(f"volume={target_db}dB")
    stages.append(f"alimiter=limit={target_db}dB:level=disabled")
    return ",".join(stages)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--highpass", type=float, default=0.0, help="highpass cutoff Hz, 0 = off (default 0)")
    ap.add_argument("--denoise", type=float, default=12.0, help="afftdn noise reduction in dB, 0 = off (default 12)")
    ap.add_argument("--body-hz", type=float, default=200.0, help="body/warmth EQ center freq (default 200)")
    ap.add_argument("--body-db", type=float, default=0.0, help="body/warmth EQ gain dB, 0 = off/default (try +3 to +5)")
    ap.add_argument("--body-q", type=float, default=1.0, help="body/warmth EQ Q/width (default 1.0)")
    ap.add_argument("--presence-hz", type=float, default=3500.0, help="presence EQ center freq (default 3500)")
    ap.add_argument("--presence-db", type=float, default=3.0, help="presence EQ gain dB, 0 = off (default 3.0)")
    ap.add_argument("--presence-q", type=float, default=1.0, help="presence EQ Q/width (default 1.0)")
    ap.add_argument("--comp-threshold", type=float, default=-20.0, help="compressor threshold dBFS (default -20)")
    ap.add_argument("--comp-ratio", type=float, default=2.5, help="compressor ratio, 1 = off (default 2.5)")
    ap.add_argument("--target-db", type=float, default=-1.0, help="final peak level dBFS (default -1.0)")
    args = ap.parse_args()

    chain = build_filter_chain(
        args.highpass, args.denoise, args.body_hz, args.body_db, args.body_q,
        args.presence_hz, args.presence_db, args.presence_q,
        args.comp_threshold, args.comp_ratio, args.target_db,
    )

    cmd = ["ffmpeg", "-y", "-i", str(args.src), "-af", chain, str(args.out)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:], file=sys.stderr)
        return 1

    print(f"wrote {args.out}")
    print(f"chain: {chain}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
