#!/usr/bin/env python3
"""Read pages from the DaVinci Resolve manual bundled inside the app
itself -- the one source guaranteed to match this exact Resolve/Fusion
version (see fusion_library/README.md, "Version-matching warning").

The file is 118MB, over the normal PDF-reading tool's 100MB limit, so
this wraps `pdftotext` (poppler, already installed) instead.

Table of contents (page numbers, from the manual's own TOC, Fusion 16.28):
    PART 7  Fusion Fundamentals ............... starts p.960
      52 Introduction to Compositing in Fusion . p.961
      53 Exploring the Fusion Interface ........ p.968
      54 Getting Clips into the Fusion ......... p.1015
      55 Rendering Using Saver Nodes ........... p.1037
      56 Working in the Node Editor ............ p.1064
      57 Node Groups, Macros, Fusion Templates . p.1108
      58 Using Viewers .......................... p.1127
      59 Editing Parameters in the Inspector .... p.1169
      60 Animating: Keyframes Editor ........... p.1194
      61 Animating: Spline Editor ............... p.1212
      62 Animating with Motion Paths ............ p.1243
      63 Modifiers, Expressions, Custom Controls  p.1262
      64 Bins .................................... p.1275
      65 Fusion Connect .......................... p.1296
      66 Preferences .............................. p.1310
      67 Image Processing and Resolution ......... p.1356
      68 Managing Color for Visual Effects ....... p.1367
      69 Understanding Image Channels ............ p.1381
      70 Compositing Layers in Fusion ............ p.1408
      71 Rotoscoping with Masks .................. p.1433
      72 Paint ..................................... p.1456
      73 Using the Tracker Node .................. p.1484
      74 Planar Tracking .......................... p.1520
      75 OpenFX, ResolveFX, Fuse Plug-Ins ........ p.1527
      76 3D Compositing Basics .................... p.1531
      77 3D Camera Tracking ....................... p.1587
      78 Particle Systems ......................... p.1605
      79 Optical Flow and Stereoscopic Nodes ..... p.1615
    PART 8  Fusion Page Effects (node reference) .. starts p.1629
      80 3D Nodes .................................. p.1630
      81 3D Light Nodes ........................... p.1750
      82 3D Material Nodes ........................ p.1765
      83 3D Texture Nodes ......................... p.1794
      84 Blur Nodes ................................ p.1820
      85 Color Nodes ............................... p.1846
      86 Composite Nodes ........................... p.1904
      87 Deep Pixel Nodes .......................... p.1920
      88 Effect Nodes .............................. p.1938
      89 Generator Nodes ........................... p.1972
      90 Film Nodes ................................ p.2013
      91 Filter Nodes .............................. p.2032
      92 Flow Nodes ................................ p.2049
      93 Flow Organizational Nodes ................ p.2053
      94 Fuses ...................................... p.2059
      95 I/O Nodes .................................. p.2062
      (more categories continue past p.2062 -- re-run --toc to refresh)

Usage:
    python3 read_manual.py --pages 961-967
    python3 read_manual.py --search "kaleidoscope" --context 20-45
    python3 read_manual.py --toc
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

MANUAL_PATH = Path(
    "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Resources/DaVinci Resolve.pdf"
)


def extract_pages(first: int, last: int) -> str:
    result = subprocess.run(
        ["pdftotext", "-layout", "-f", str(first), "-l", str(last), str(MANUAL_PATH), "-"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr)
    return result.stdout


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", type=str, help="page range, e.g. 961-967")
    ap.add_argument("--search", type=str, help="keyword to search for (searches TOC range 1-45 by default)")
    ap.add_argument("--range", type=str, default="1-45", help="page range to search within, for --search")
    ap.add_argument("--toc", action="store_true", help="dump the table of contents (pages 1-45)")
    args = ap.parse_args()

    if not MANUAL_PATH.exists():
        print(f"error: manual not found at {MANUAL_PATH}", file=sys.stderr)
        return 1

    if args.toc:
        print(extract_pages(1, 45))
        return 0

    if args.search:
        first, last = (int(x) for x in args.range.split("-"))
        text = extract_pages(first, last)
        for i, line in enumerate(text.splitlines()):
            if args.search.lower() in line.lower():
                print(f"{i}: {line}")
        return 0

    if args.pages:
        first, last = (int(x) for x in args.pages.split("-"))
        print(extract_pages(first, last))
        return 0

    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
