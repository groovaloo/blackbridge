#!/usr/bin/env python3
"""Apply the same continuous linear speed ramp as speed_ramp.py (video),
but to ANY audio file -- not just the synthesized heartbeat. Generic:
takes a WAV/AAC/etc. and warps it in the sample domain so it
speeds up smoothly from --start-speed to --end-speed, in sync with a
video ramped the same way by speed_ramp.py.

Not a Resolve/Fairlight operation -- see DESCOBERTAS_16.2.8.md
("Velocidade variável e síntese de áudio"). Uses np.interp for
continuous resampling (audio needs a smooth warp, unlike video where
holding/dropping frames is acceptable).

Math: for speed ramping linearly in source time from a=start_speed to
b=end_speed over source duration T, output time out(t) for source time
t is out(t) = (1/k)*ln(1+(k/a)*t), k=(b-a)/T. Inverted to pull each
output sample from the right source position:
    t_in(t_out) = (a/k) * (exp(k*t_out) - 1)

Usage:
    python3 audio_speed_ramp.py heartbeat.wav --out heartbeat_ramped.wav \
        --start-speed 0.5 --end-speed 2.0
    python3 audio_speed_ramp.py engine_hum.wav --out engine_ramped.wav \
        --start-speed 1.0 --end-speed 6.0   # any sound, any ramp
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import soundfile as sf


def ramp_warp(signal: np.ndarray, sr: int, source_duration: float,
              start_speed: float, end_speed: float) -> tuple[np.ndarray, float]:
    """Warp `signal` (1D or [N, channels]) so playback speed ramps linearly
    (in source time) from start_speed to end_speed. Returns (warped, out_duration)."""
    a, b, T = start_speed, end_speed, source_duration
    k = (b - a) / T
    if abs(k) < 1e-9:
        out_duration = T / a
    else:
        out_duration = (1 / k) * np.log(1 + (k / a) * T)

    n_out = int(out_duration * sr)
    t_out = np.arange(n_out) / sr
    if abs(k) < 1e-9:
        t_in = t_out * a
    else:
        t_in = (a / k) * (np.exp(k * t_out) - 1)

    src_idx = np.clip(t_in * sr, 0, len(signal) - 1)
    x = np.arange(len(signal))

    if signal.ndim == 1:
        warped = np.interp(src_idx, x, signal)
    else:
        warped = np.stack([np.interp(src_idx, x, signal[:, ch]) for ch in range(signal.shape[1])], axis=1)

    return warped, out_duration


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio", type=str)
    ap.add_argument("--out", type=str, required=True)
    ap.add_argument("--start-speed", type=float, default=0.5)
    ap.add_argument("--end-speed", type=float, default=2.0)
    ap.add_argument("--duration", type=float, default=None,
                     help="source duration to ramp over (default: the whole file's own duration)")
    args = ap.parse_args()

    signal, sr = sf.read(args.audio)
    file_duration = len(signal) / sr
    source_duration = args.duration if args.duration is not None else file_duration

    print(f"source: {args.audio} ({file_duration:.2f}s @ {sr}Hz), "
          f"ramping {args.start_speed}x -> {args.end_speed}x over {source_duration:.2f}s...")

    warped, out_duration = ramp_warp(signal, sr, source_duration, args.start_speed, args.end_speed)

    peak = np.max(np.abs(warped))
    if peak > 0:
        warped = warped / peak * 0.9

    sf.write(args.out, warped, sr)
    print(f"done: {args.out} ({out_duration:.2f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
