#!/usr/bin/env python3
"""Split a raw narration recording into one clean WAV per phrase, by silence.

Deliberately does NOT guess sentence count, gap length, or final timing --
that's the editor's call (pacing is a creative decision, not something to
automate). This tool only does the mechanical part: cut at every pause you
actually made, at the MIDDLE of the silence (never the edge, so a word never
gets clipped even if the pause was shorter/longer than expected), with a
short fade at each cut to avoid clicks. You get back a numbered pile of
clips; you place them on the timeline by ear.

Usage:
    python3 narration_split.py RAW_RECORDING.mov --out-dir ./segments

    # Fewer, coarser splits (ignore short breath-pauses, only cut on real
    # sentence-length silences):
    python3 narration_split.py RAW_RECORDING.mov --out-dir ./segments --min-silence 0.4

Requires ffmpeg/ffprobe on PATH. Stdlib only otherwise.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from _silence_utils import detect_silences, speech_bounds


def cut_segment(src: Path, out: Path, start: float, end: float, fade: float) -> None:
    # Do the trim INSIDE the filtergraph (atrim + asetpts), not via -ss/-to on the
    # command line. Mixing -ss/-to with -af afade silently desyncs timestamps: afade's
    # st= is relative to the filtergraph's own PTS, but without asetpts resetting it to
    # zero after the -ss/-to trim, afade's "start fading out" point lands somewhere in
    # the ORIGINAL file's timeline instead of the trimmed clip's -- for a clip trimmed
    # to start well into the source (as every one of these is), that point is already
    # behind the trimmed audio, so the "fade out" silences the entire segment. Found by
    # ffmpeg volumedetect showing -91dB (silence) on every split output despite the raw
    # recording measuring normal speech levels (-27.9dB mean, -10.2dB max).
    dur = end - start
    af = (f"atrim={start:.6f}:{end:.6f},asetpts=PTS-STARTPTS,"
          f"afade=t=in:st=0:d={fade},afade=t=out:st={max(0, dur - fade):.6f}:d={fade}")
    cmd = ["ffmpeg", "-y", "-i", str(src), "-af", af,
           "-ar", "48000", "-ac", "2", "-acodec", "pcm_s16le", str(out)]
    subprocess.run(cmd, capture_output=True, text=True, check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("recording", type=Path, help="raw OBS recording (.mov/.wav/...)")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--prefix", type=str, default=None, help="default: recording's filename stem")
    ap.add_argument("--noise-db", type=float, default=-35.0, help="silencedetect noise floor, dB")
    ap.add_argument("--min-silence", type=float, default=0.25,
                     help="minimum gap duration to count as a cut point, seconds. "
                          "Raise this (e.g. 0.4-0.6) to ignore short breath-pauses "
                          "within a sentence and only split on real sentence breaks.")
    ap.add_argument("--fade", type=float, default=0.02, help="fade in/out per segment, seconds (avoids clicks)")
    args = ap.parse_args()

    if not args.recording.exists():
        print(f"error: {args.recording} not found", file=sys.stderr)
        return 1
    args.out_dir.mkdir(parents=True, exist_ok=True)
    prefix = args.prefix or args.recording.stem

    silences = detect_silences(args.recording, args.noise_db, args.min_silence)
    speech_start, speech_end = speech_bounds(args.recording, silences)
    print(f"speech region: {speech_start:.3f}s -> {speech_end:.3f}s")

    internal = [(s, e) for s, e in silences if s > speech_start + 0.01 and e < speech_end - 0.01]
    internal.sort(key=lambda p: p[0])
    cut_points = [(s + e) / 2 for s, e in internal]

    bounds = [speech_start] + cut_points + [speech_end]
    segments = list(zip(bounds[:-1], bounds[1:]))

    print(f"{len(segments)} segment(s):")
    for i, (a, b) in enumerate(segments, start=1):
        out = args.out_dir / f"{prefix}_seg{i:02d}.wav"
        cut_segment(args.recording, out, a, b, args.fade)
        print(f"  {i:02d}  {a:7.3f}s -> {b:7.3f}s  ({b - a:5.3f}s)  {out.name}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
