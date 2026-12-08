#!/usr/bin/env python3
"""Find the best frame in a clip to loop back to frame 0 -- i.e. the
timestamp whose frame is most visually similar to the very first frame,
searched across the whole clip (not just near the end), since handheld
rotation footage can swing back past its starting orientation more than
once.

Compares small downsampled grayscale thumbnails (cheap, robust to exact
pixel noise) via mean absolute difference. Reports the best few
candidates so a human can pick, rather than silently trusting the single
lowest-error match -- similarity here is approximate, not proof the
horizon/composition truly lines up.

Usage:
    python3 find_loop_point.py video.mp4 --every 0.5
    python3 find_loop_point.py video.mp4 --every 0.25 --search-from 20 --search-to 49
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    )
    return float(result.stdout.strip())


def extract_thumb(video: Path, t: float, out: Path, size: int = 64) -> np.ndarray | None:
    cmd = ["ffmpeg", "-y", "-ss", str(t), "-i", str(video), "-frames:v", "1",
           "-vf", f"scale={size}:-1", str(out)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0 or not out.exists():
        return None
    img = Image.open(out).convert("L")
    return np.asarray(img).astype(np.float64)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--every", type=float, default=0.5, help="seconds between candidate frames")
    ap.add_argument("--search-from", type=float, default=None)
    ap.add_argument("--search-to", type=float, default=None)
    ap.add_argument("--top", type=int, default=5)
    args = ap.parse_args()

    if not args.video.exists():
        print(f"error: {args.video} not found", file=sys.stderr)
        return 1

    T = probe_duration(args.video)
    t0 = args.search_from if args.search_from is not None else max(2.0, T * 0.3)
    t1 = args.search_to if args.search_to is not None else T - 0.1

    tmpdir = Path(tempfile.mkdtemp(prefix="loop_find_"))
    try:
        ref_path = tmpdir / "ref.jpg"
        ref = extract_thumb(args.video, 0.0, ref_path)
        if ref is None:
            print("error: could not extract reference frame at t=0", file=sys.stderr)
            return 1

        candidates = []
        t = t0
        while t <= t1:
            cand_path = tmpdir / f"c_{t:.2f}.jpg"
            frame = extract_thumb(args.video, t, cand_path)
            if frame is not None and frame.shape == ref.shape:
                diff = np.mean(np.abs(frame - ref))
                candidates.append((diff, t))
            t += args.every

        if not candidates:
            print("error: no candidate frames extracted", file=sys.stderr)
            return 1

        candidates.sort(key=lambda x: x[0])
        print(f"Ref: t=0.00s. Searched {t0:.1f}s-{t1:.1f}s every {args.every}s. "
              f"Melhores candidatos (menor diferença = mais parecido):\n")
        for diff, t in candidates[: args.top]:
            print(f"  t={t:6.2f}s   diferença média={diff:6.2f}  (0=identico, ~255=oposto)")

        return 0
    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
