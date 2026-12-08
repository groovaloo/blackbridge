#!/usr/bin/env python3
"""Fit a raw OBS narration recording to an exact scene duration.

Detects silence in the raw recording, cuts each sentence at the MIDDLE of
the silence gap around it (never at the edge -- that's what keeps this safe
even when the sentence-boundary guess is imperfect: a mid-silence cut can
never clip a word, it just shifts how long the neighbouring pause is),
rebuilds the file with deliberate gaps between sentences, and pads the tail
so the total duration matches the scene exactly.

Built after doing this by hand with ffmpeg for the "tensiometro" narration
line in the resolve-lua-bridge project (see DESCOBERTAS_16.2.8.md) -- this
is that process turned into a reusable tool instead of ad-hoc commands.

Usage:
    python3 narration_fit.py RAW_RECORDING.mov \\
        --scene-frames 1120 --fps 24 \\
        --lead-in 2.0 --gap 0.5 \\
        --out narracao_fit.wav

    # Or give the target duration directly in seconds instead of frames+fps:
    python3 narration_fit.py RAW_RECORDING.mov --scene-seconds 46.667 --out out.wav

Requires ffmpeg/ffprobe on PATH. Stdlib only otherwise.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from _silence_utils import detect_silences, probe_duration, speech_bounds


def pick_sentence_boundaries(silences: list[tuple[float, float]], n_sentences: int,
                              speech_start: float, speech_end: float) -> list[float]:
    """Pick the n_sentences-1 longest internal silences as cut points (midpoints),
    in chronological order. Internal = strictly between speech_start and speech_end."""
    internal = [(s, e) for s, e in silences if s > speech_start + 0.01 and e < speech_end - 0.01]
    need = n_sentences - 1
    if len(internal) < need:
        raise ValueError(f"only found {len(internal)} internal pauses, need {need} for {n_sentences} sentences. "
                          f"Lower --noise-db (more negative) or --min-silence to catch more gaps.")
    ranked = sorted(internal, key=lambda p: (p[1] - p[0]), reverse=True)[:need]
    ranked.sort(key=lambda p: p[0])
    return [(s + e) / 2 for s, e in ranked]


def build_segmented(src: Path, out: Path, speech_start: float, speech_end: float,
                     cut_points: list[float], lead_in: float, gap: float, target_dur: float) -> None:
    bounds = [speech_start] + cut_points + [speech_end]
    segments = list(zip(bounds[:-1], bounds[1:]))

    filters = []
    labels = []
    for i, (a, b) in enumerate(segments):
        filters.append(f"[0:a]atrim={a:.6f}:{b:.6f},asetpts=PTS-STARTPTS[s{i}]")
        labels.append(f"[s{i}]")
    filters.append(f"anullsrc=r=48000:cl=stereo:d={lead_in}[lead]")
    concat_inputs = ["[lead]"]
    for i in range(len(segments)):
        concat_inputs.append(labels[i])
        if i < len(segments) - 1:
            filters.append(f"anullsrc=r=48000:cl=stereo:d={gap}[g{i}]")
            concat_inputs.append(f"[g{i}]")
    n = len(concat_inputs)
    filters.append("".join(concat_inputs) + f"concat=n={n}:v=0:a=1[out]")

    filter_complex = ";\n".join(filters)
    tmp = out.with_suffix(".tmp.wav")
    cmd = ["ffmpeg", "-y", "-i", str(src), "-filter_complex", filter_complex,
           "-map", "[out]", "-ar", "48000", "-ac", "2", "-acodec", "pcm_s16le", str(tmp)]
    subprocess.run(cmd, capture_output=True, text=True, check=True)

    cmd2 = ["ffmpeg", "-y", "-i", str(tmp), "-af", f"apad=whole_dur={target_dur:.6f}",
            "-ar", "48000", "-ac", "2", "-acodec", "pcm_s16le", str(out)]
    subprocess.run(cmd2, capture_output=True, text=True, check=True)
    tmp.unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("recording", type=Path, help="raw OBS recording (.mov/.wav/...)")
    ap.add_argument("--out", type=Path, required=True, help="output WAV path")
    ap.add_argument("--sentences", type=int, default=None,
                     help="number of sentences to split into (default: don't split, just trim+pad)")
    ap.add_argument("--scene-frames", type=int, default=None)
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--scene-seconds", type=float, default=None,
                     help="target total duration in seconds (overrides --scene-frames/--fps)")
    ap.add_argument("--lead-in", type=float, default=2.0, help="silence before first word, seconds")
    ap.add_argument("--gap", type=float, default=0.5, help="silence between sentences, seconds")
    ap.add_argument("--noise-db", type=float, default=-35.0, help="silencedetect noise floor, dB")
    ap.add_argument("--min-silence", type=float, default=0.25, help="minimum gap duration to detect, seconds")
    args = ap.parse_args()

    if args.scene_seconds is not None:
        target_dur = args.scene_seconds
    elif args.scene_frames is not None:
        target_dur = args.scene_frames / args.fps
    else:
        print("error: give either --scene-seconds or --scene-frames/--fps", file=sys.stderr)
        return 1

    silences = detect_silences(args.recording, args.noise_db, args.min_silence)
    if not silences:
        print("error: no silence detected at all -- check --noise-db", file=sys.stderr)
        return 1

    total_dur = probe_duration(args.recording)
    speech_start, speech_end = speech_bounds(args.recording, silences)

    print(f"raw duration:   {total_dur:.3f}s")
    print(f"speech region:  {speech_start:.3f}s -> {speech_end:.3f}s ({speech_end - speech_start:.3f}s)")
    print(f"target duration:{target_dur:.3f}s")

    if args.sentences and args.sentences > 1:
        cut_points = pick_sentence_boundaries(silences, args.sentences, speech_start, speech_end)
        print(f"cut points ({len(cut_points)}): {[round(c, 3) for c in cut_points]}")
    else:
        cut_points = []

    build_segmented(args.recording, args.out, speech_start, speech_end, cut_points,
                     args.lead_in, args.gap, target_dur)

    out_dur = probe_duration(args.out)
    print(f"wrote {args.out} ({out_dur:.3f}s)")
    if abs(out_dur - target_dur) > 0.05:
        print(f"WARNING: output duration off target by {out_dur - target_dur:+.3f}s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
