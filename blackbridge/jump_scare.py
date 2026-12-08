#!/usr/bin/env python3
"""Turn an approach shot (subject moving toward the lens) into a Lynch-style
jump scare, entirely outside Resolve, baked to one file.

Shape -- per the Nuno's read of the Inland Empire "Susan running" scene
after watching it many times:
  - The WHOLE thing is slow motion. There is no hard cut.
  - Speed RAMPS UP continuously inside the slow-mo: slow walk -> faster ->
    at the very end a real rush where the face rushes into frame.
  - It ends ON the face with only a tiny settle (a few frames), not a
    long freeze.
  - The "wrong" look (RGB split, vignette tighten, crush, barrel bulge)
    blooms only in that final rush.
  - No stinger baked -- sound is added later in Resolve.

Two segments, concatenated:
  A = [in .. out-tail]  speed ramps start_speed -> mid_speed, clean grade.
  B = [out-tail .. out]  speed ramps mid_speed -> end_speed, ugliness on,
      plus a short settle on the last frame.

Ramp math = speed_ramp.py's closed form (integral of 1/speed for a linear
speed(t)); see that file. ffmpeg only, libx264 yuv420p so Resolve 16.2.8
attaches it.

Usage:
    python3 jump_scare.py IMG_0489.MOV --in 16.8 --out 30.8 \
        --start-speed 0.35 --mid-speed 1.0 --end-speed 2.4 \
        --tail 1.1 --settle 6 --out-file IMG_0489_jumpscare.mov
"""
from __future__ import annotations

import argparse
import math
import subprocess
import sys
import tempfile
from pathlib import Path

X264 = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
        "-preset", "veryfast", "-movflags", "+faststart"]


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-3000:])
        raise SystemExit(1)


def ramp_setpts(a: float, b: float, dur: float) -> str:
    """setpts expr for speed(t) linear from a to b over `dur` source seconds."""
    if abs(b - a) < 1e-6:
        return f"(T/{a})/TB"
    k = (b - a) / dur
    return f"((1/{k})*log(1+({k}/{a})*T))/TB"


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--in", dest="tin", type=float, required=True)
    ap.add_argument("--out", dest="tout", type=float, required=True,
                    help="the scare frame, seconds into the source")
    ap.add_argument("--start-speed", type=float, default=0.35)
    ap.add_argument("--mid-speed", type=float, default=1.0)
    ap.add_argument("--end-speed", type=float, default=2.4)
    ap.add_argument("--tail", type=float, default=1.1,
                    help="source seconds before --out that form the final rush")
    ap.add_argument("--settle", type=int, default=6,
                    help="frames to hold the last frame (tiny, not a freeze)")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--shake-from", type=float, default=None,
                    help="fraction 0..1 of the OUTPUT where the camera shake "
                         "starts escalating (e.g. 0.95). Omit for no shake. "
                         "Baked here because a keyframed Fusion Transform via "
                         "the bridge blanks the Edit render on 16.2.8 Free.")
    ap.add_argument("--shake-px", type=float, default=26.0)
    ap.add_argument("--no-warp", action="store_true",
                    help="skip the baked barrel warp (use when a Fusion Dent "
                         "handles the distortion instead)")
    ap.add_argument("--lynch-light", action="store_true",
                    help="Inland-Empire follow-spot: crush the surround to "
                         "near-black, a warm pool roughly on the subject's "
                         "path that opens up as they approach. Baked -- a "
                         "tracked Fusion light won't refresh reliably.")
    ap.add_argument("--out-file", dest="outfile", type=Path, required=True)
    a = ap.parse_args()

    fps = a.fps
    a_in, a_out = a.tin, a.tout
    a_mid = max(a_in, a_out - a.tail)
    dur_a = a_mid - a_in
    dur_b = a_out - a_mid

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        segA, segB, last = td / "a.mov", td / "b.mov", td / "last.png"

        # the "wrong" look -- applied to the WHOLE clip now, per the Nuno
        UGLY = ("lenscorrection=k1=0.14:k2=0.04,"
                "eq=saturation=0.5:contrast=1.2:brightness=-0.04,"
                "rgbashift=rh=-6:bh=6:rv=2:bv=-2,"
                "vignette=PI/3.4,"
                "noise=alls=6:allf=t")
        # heavy facial warp for the final rush + settle: strong barrel
        # pinch + a small twist. Fusion Dent via the bridge does not render
        # on 16.2.8 Free (comp builds, connections correct, no image flows),
        # so the distort is baked here -- same call as the grade/retime tools.
        WARP = ("lenscorrection=k1=0.42:k2=0.18:cx=0.5:cy=0.55,"
                "scale=w=2*trunc(iw*1.14/2):h=2*trunc(ih*1.14/2),"
                "crop=iw/1.14:ih/1.14")

        # A: slow -> mid, ugly look on
        run([
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{a_in}", "-to", f"{a_mid}", "-i", str(a.video), "-an",
            "-vf", (
                f"setpts={ramp_setpts(a.start_speed, a.mid_speed, dur_a)},"
                f"fps={fps},{UGLY},format=yuv420p"
            ),
            *X264, str(segA),
        ])

        # B: mid -> end, the rush, ugliness on
        run([
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{a_mid}", "-to", f"{a_out}", "-i", str(a.video), "-an",
            "-vf", (
                f"setpts={ramp_setpts(a.mid_speed, a.end_speed, dur_b)},"
                f"fps={fps},{UGLY}," + ("" if a.no_warp else f"{WARP},") + "format=yuv420p"
            ),
            *X264, str(segB),
        ])

        parts = [segA, segB]

        # tiny settle on the last frame (same ugly look as B)
        if a.settle > 0:
            grab = max(0.0, a_out - 1.0 / fps)
            run([
                "ffmpeg", "-y", "-v", "error",
                "-ss", f"{grab}", "-i", str(a.video),
                "-update", "1", "-frames:v", "1", str(last),
            ])
            settle = td / "settle.mov"
            run([
                "ffmpeg", "-y", "-v", "error",
                "-loop", "1", "-i", str(last), "-t", f"{a.settle / fps:.4f}",
                "-vf", f"fps={fps},{UGLY}," + ("" if a.no_warp else f"{WARP},") + "format=yuv420p",
                *X264, str(settle),
            ])
            parts.append(settle)

        lst = td / "l.txt"
        lst.write_text("".join(f"file '{p}'\n" for p in parts))
        cur = td / "joined.mov"
        run([
            "ffmpeg", "-y", "-v", "error",
            "-f", "concat", "-safe", "0", "-i", str(lst),
            *X264, str(cur),
        ])

        def nframes(p):
            r = subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-count_frames", "-show_entries", "stream=nb_read_frames",
                 "-of", "default=nw=1:nk=1", str(p)],
                capture_output=True, text=True)
            return int(r.stdout.strip() or "0")

        passes = []  # (name, vf)

        if a.lynch_light:
            N = nframes(cur)
            # t: 0 at start -> 1 at the end (subject far -> face fills lens)
            t = f"clip(n/{max(1, N - 1)}\\,0\\,1)"
            # follow-spot centre: subject walks roughly centre, slight drift
            x0 = f"w*(0.5 + 0.03*sin(n/55))"
            y0 = f"h*(0.46 - 0.04*{t})"
            # vignette aperture opens up as they approach (more light on face)
            ap = f"PI/3.3 + (PI/7)*{t}"
            passes.append(("lynch", (
                # crush surround + a warm cast (static -- colorbalance/curves
                # take no per-frame expr; the "growing" is the vignette)
                f"eq=brightness=-0.06:contrast=1.06:gamma_r=1.10:gamma_b=0.90,"
                f"vignette=eval=frame:x0='{x0}':y0='{y0}':a='{ap}',"
                f"format=yuv420p"
            )))

        if a.shake_from is not None:
            N = nframes(cur)
            START = max(1, int(round(N * a.shake_from)))
            m = a.shake_px + 6
            amp = f"pow(clip((n-{START})/({max(1, N - 1 - START)})\\,0\\,1)\\,2)"
            px = a.shake_px
            xexpr = f"{m} + {px}*{amp}*(random(n*2+1)-0.5)*3"
            yexpr = f"{m} + {px}*{amp}*(random(n*2+9)-0.5)*3"
            passes.append(("shake", (
                f"crop=iw-2*{m}:ih-2*{m}:x='{xexpr}':y='{yexpr}',"
                f"scale=1920:1080,setsar=1,format=yuv420p"
            )))

        for i, (name, vf) in enumerate(passes):
            dst = a.outfile if i == len(passes) - 1 else (td / f"p{i}.mov")
            run(["ffmpeg", "-y", "-v", "error", "-i", str(cur),
                 "-vf", vf, *X264, str(dst)])
            cur = dst

        if not passes:
            run(["ffmpeg", "-y", "-v", "error", "-i", str(cur),
                 *X264, str(a.outfile)])

    print(f"jump scare -> {a.outfile}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
