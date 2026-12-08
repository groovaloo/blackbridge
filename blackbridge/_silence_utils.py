"""Shared ffmpeg silence-detection helpers for the narration tools.

Split out of narration_fit.py so narration_split.py can reuse the same,
already-debugged detection logic (see the edge_tolerance note in
speech_bounds -- found the hard way, don't tighten it back up).
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

SILENCE_RE_START = re.compile(r"silence_start:\s*([0-9.]+)")
SILENCE_RE_END = re.compile(r"silence_end:\s*([0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)")


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def detect_silences(path: Path, noise_db: float, min_dur: float) -> list[tuple[float, float]]:
    """Returns [(start, end), ...] for each silent stretch, in order."""
    cmd = ["ffmpeg", "-i", str(path), "-af", f"silencedetect=noise={noise_db}dB:d={min_dur}", "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True)
    log = out.stderr
    starts = [float(m.group(1)) for m in SILENCE_RE_START.finditer(log)]
    ends = [float(m.group(1)) for m in SILENCE_RE_END.finditer(log)]
    if len(starts) != len(ends):
        raise RuntimeError(f"silencedetect parse mismatch: {len(starts)} starts vs {len(ends)} ends")
    return list(zip(starts, ends))


def speech_bounds(path: Path, silences: list[tuple[float, float]]) -> tuple[float, float]:
    """Where real speech starts/ends, i.e. the file trimmed of lead/trail silence."""
    # Tolerance is generous (0.5s): ffmpeg's silencedetect end time and ffprobe's
    # container duration don't agree to the millisecond. A tight tolerance here
    # silently fails to recognize the trailing block and speech_end falls back to
    # the full file length, swallowing the trailing pad into "speech" (found the
    # hard way building narration_fit.py -- see DESCOBERTAS_16.2.8.md).
    edge_tolerance = 0.5
    total_dur = probe_duration(path)
    speech_start = silences[0][1] if silences and silences[0][0] <= 0.05 else 0.0
    speech_end = silences[-1][0] if silences and silences[-1][1] >= total_dur - edge_tolerance else total_dur
    return speech_start, speech_end
