#!/usr/bin/env python3
"""Apply a named audio-cleanup preset (audio_presets.py) to any clip's
audio -- video or audio file -- in one command.

Why this exists: there's no way to apply Fairlight's own EQ/compression
presets to a clip by script in this Resolve version (same class of gap
as titles/keyframes -- see DESCOBERTAS_16.2.8.md). Rather than depend on
that API ever existing, this does the equivalent entirely outside
Resolve: extract audio if the source is video, run it through
audio_presets.py's ffmpeg chain, and hand back a ready-to-import WAV.
Nuno then imports it and swaps it in himself (see
feedback_never_touch_timeline_without_permission) -- this tool never
touches the timeline.

Usage:
    python3 preset_clip_audio.py natural_body clip.mov --out clip_processed.wav
    python3 preset_clip_audio.py windy_exterior clip.wav --out clip_processed.wav
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
VIDEO_EXTS = {".mov", ".mp4", ".m4v", ".avi", ".mkv"}


def extract_audio(src: Path, out: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(src), "-vn", "-acodec", "pcm_s16le", str(out)],
        check=True, capture_output=True,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("preset_id")
    ap.add_argument("src", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        if args.src.suffix.lower() in VIDEO_EXTS:
            audio_src = Path(tmp) / "extracted.wav"
            extract_audio(args.src, audio_src)
        else:
            audio_src = args.src

        result = subprocess.run(
            [sys.executable, str(SCRIPT_DIR / "audio_presets.py"), args.preset_id, str(audio_src), "--out", str(args.out)],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            print(result.stderr, file=sys.stderr)
            return 1
        print(result.stdout.strip())

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
