#!/usr/bin/env python3
"""Synthesize a heartbeat ("lub-dub") audio track.

Three sound sources, tried in this order (see `make_beat_unit()`):
1. `real_heartbeat.wav` -- a real recording from Freesound.org (CC-BY
   4.0, see ATTRIBUTIONS.md in this folder -- credit required if used
   in the final film). Two Csound synthesis attempts at a hand-rolled
   thump (see git history for `heartbeat_thump.csd`/`dub_thump.csd`)
   both came back sounding metallic even after fixing the documented
   cause (narrow bandpass ringing on the noise layer) -- Nuno's call
   was to stop tuning synthesis by hand and just use a real recorded
   sample instead, which is exactly what Freesound is for.
2. Csound-rendered `lub.wav`/`dub.wav`, if present and (1) is missing.
3. A hand-rolled numpy sine thump, if neither (1) nor (2) is present --
   see thump_fallback(). Always available, no dependencies beyond numpy.

Two modes:
- Constant tempo (default): beats tiled evenly at --bpm.
- Ramped (--start-speed/--end-speed given): beats speed up smoothly,
  in sync with a video ramped the same way by speed_ramp.py.

IMPORTANT: ramped mode does NOT time-stretch a recorded waveform (that's
what audio_speed_ramp.py does, generic to any audio) -- it RE-TRIGGERS a
fresh, always-identical-pitch thump at each new beat time. Time-
stretching a waveform to go faster necessarily raises its pitch (the
"chipmunk effect", confirmed the hard way: audio_speed_ramp.py applied
to a constant-tempo heartbeat made the beats sound higher-pitched as
they sped up, which is wrong for a heart accelerating -- a racing heart
doesn't change timbre, just rate). Retriggering a fixed-pitch sound at
shrinking intervals is the correct way to speed up a *rhythmic* event
without touching its pitch. Use audio_speed_ramp.py instead for sounds
that don't have discrete beats (drones, sustained tones, room noise).

Usage:
    python3 synth_heartbeat.py --duration 49.04 --bpm 55 --out heartbeat.wav
    python3 synth_heartbeat.py --duration 49.04 --bpm 55 --out heartbeat.wav \
        --start-speed 0.5 --end-speed 2.0
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import soundfile as sf

SOUND_DIR = Path(__file__).parent


def thump_fallback(sr: int, freq: float, amp: float, decay: float, dur: float,
                    click_freq: float = 0.0, click_amp: float = 0.0, click_decay: float = 0.012) -> np.ndarray:
    """Old hand-rolled sine thump, kept as a fallback if lub.wav/dub.wav
    (rendered by Csound) aren't present. Low sine body + an optional short
    higher-frequency "click" layered on the attack."""
    n = int(dur * sr)
    t = np.arange(n) / sr
    envelope = np.exp(-t / decay)
    attack = np.minimum(t / 0.004, 1.0)
    body = amp * envelope * attack * np.sin(2 * np.pi * freq * t)
    if click_amp > 0:
        click_env = np.exp(-t / click_decay)
        body = body + click_amp * click_env * np.sin(2 * np.pi * click_freq * t)
    return body


def _load_wav_at_sr(path: Path, sr: int) -> np.ndarray:
    data, file_sr = sf.read(path, dtype="float64", always_2d=False)
    if data.ndim > 1:
        data = data.mean(axis=1)
    if file_sr != sr:
        # simple linear resample -- these are short one-shots, quality loss is inaudible
        n_out = int(len(data) * sr / file_sr)
        data = np.interp(np.linspace(0, len(data) - 1, n_out), np.arange(len(data)), data)
    return data


def make_beat_unit(sr: int) -> list[tuple[np.ndarray, float]]:
    """Returns [(sound, offset_within_beat), ...] to place once per beat.
    Source priority: real_heartbeat.wav (Freesound, single lub-dub already
    combined -> one placement) > Csound lub.wav/dub.wav (two placements,
    with a gap) > hand-rolled sine fallback (two placements)."""
    real_path = SOUND_DIR / "real_heartbeat.wav"
    if real_path.exists():
        real = _load_wav_at_sr(real_path, sr)
        return [(real, 0.0)]

    lub_path = SOUND_DIR / "lub.wav"
    dub_path = SOUND_DIR / "dub.wav"
    lub_dub_gap = 0.14
    if lub_path.exists() and dub_path.exists():
        lub = _load_wav_at_sr(lub_path, sr)
        dub = _load_wav_at_sr(dub_path, sr)
    else:
        lub = thump_fallback(sr, freq=55.0, amp=1.0, decay=0.09, dur=0.22, click_freq=280.0, click_amp=0.35)
        dub = thump_fallback(sr, freq=42.0, amp=0.55, decay=0.07, dur=0.18, click_freq=220.0, click_amp=0.20)
    return [(lub, 0.0), (dub, lub_dub_gap)]


def place(track: np.ndarray, sound: np.ndarray, start_time: float, sr: int) -> None:
    s0 = int(start_time * sr)
    s1 = s0 + len(sound)
    if s0 < 0 or s1 > len(track):
        return
    track[s0:s1] += sound


def synth_heartbeat(duration: float, bpm: float, sr: int) -> np.ndarray:
    """Constant-tempo heartbeat covering `duration` seconds."""
    beat_period = 60.0 / bpm
    n_beats = int(duration / beat_period) + 2
    total_samples = int((n_beats * beat_period + 1.0) * sr)
    track = np.zeros(total_samples, dtype=np.float64)
    unit = make_beat_unit(sr)

    for i in range(n_beats):
        beat_start = i * beat_period
        for sound, offset in unit:
            place(track, sound, beat_start + offset, sr)

    return track


def synth_heartbeat_ramped(duration: float, bpm: float, sr: int,
                            start_speed: float, end_speed: float) -> tuple[np.ndarray, float]:
    """Heartbeat whose beats accelerate smoothly from start_speed to
    end_speed (same closed-form ramp as speed_ramp.py/audio_speed_ramp.py),
    by re-triggering each beat at its warped time -- pitch of each hit
    never changes, only the gap between hits shrinks."""
    a, b, T = start_speed, end_speed, duration
    k = (b - a) / T
    out_duration = (1 / k) * np.log(1 + (k / a) * T) if abs(k) > 1e-9 else T / a

    beat_period = 60.0 / bpm
    n_beats = int(T / beat_period) + 2
    total_samples = int((out_duration + 1.0) * sr)
    track = np.zeros(total_samples, dtype=np.float64)
    unit = make_beat_unit(sr)

    for i in range(n_beats):
        t_nominal = i * beat_period
        if t_nominal > T:
            break
        if abs(k) > 1e-9:
            t_out = (1 / k) * np.log(1 + (k / a) * t_nominal) if t_nominal > 0 else 0.0
        else:
            t_out = t_nominal * a
        for sound, offset in unit:
            place(track, sound, t_out + offset, sr)

    return track, out_duration


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--duration", type=float, required=True, help="reference (nominal-tempo) duration in seconds")
    ap.add_argument("--bpm", type=float, default=55.0)
    ap.add_argument("--sr", type=int, default=48000)
    ap.add_argument("--out", type=str, required=True)
    ap.add_argument("--start-speed", type=float, default=None)
    ap.add_argument("--end-speed", type=float, default=None)
    args = ap.parse_args()

    if args.start_speed is not None or args.end_speed is not None:
        a = args.start_speed if args.start_speed is not None else 1.0
        b = args.end_speed if args.end_speed is not None else 1.0
        print(f"synthesizing {args.bpm} BPM heartbeat, ramping {a}x -> {b}x over {args.duration:.2f}s "
              f"(pitch-stable: re-triggered, not time-stretched)...")
        track, out_duration = synth_heartbeat_ramped(args.duration, args.bpm, args.sr, a, b)
        print(f"  output duration: {out_duration:.2f}s")
    else:
        print(f"synthesizing {args.bpm} BPM heartbeat for {args.duration:.2f}s (constant tempo)...")
        track = synth_heartbeat(args.duration, args.bpm, args.sr)

    peak = np.max(np.abs(track))
    if peak > 0:
        track = track / peak * 0.9
    sf.write(args.out, track, args.sr)
    print(f"done: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
