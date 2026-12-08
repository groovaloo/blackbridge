#!/usr/bin/env python3
"""Send Cmd+Shift+Z (redo) to DaVinci Resolve, N times -- the companion
to resolve_undo.py. Same rationale: no Redo method exists in the
Resolve scripting API at all, this is the cheapest way to trigger it
from code (blind AppleScript keystroke, no screenshot/vision, not
computer-use).

Usage:
    python3 resolve_redo.py --times 2
    python3 resolve_redo.py --times 1 --dry-run
"""
from __future__ import annotations

import argparse
import subprocess
import time


def send_redo() -> None:
    script = (
        'tell application "System Events" to keystroke "z" using {command down, shift down}'
    )
    subprocess.run(["osascript", "-e", script], check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--times", type=int, default=1, help="how many redo steps to send (default 1)")
    ap.add_argument("--delay", type=float, default=0.4, help="seconds between each redo (default 0.4)")
    ap.add_argument("--dry-run", action="store_true", help="print what would happen, send nothing")
    args = ap.parse_args()

    if args.times < 1:
        ap.error("--times must be >= 1")

    if args.dry_run:
        print(f"would activate Resolve and send Cmd+Shift+Z {args.times} time(s), {args.delay}s apart")
        return 0

    print("activating DaVinci Resolve...")
    subprocess.run(["osascript", "-e", 'tell application "DaVinci Resolve" to activate'], check=True)
    time.sleep(0.5)

    for i in range(args.times):
        print(f"redo {i + 1}/{args.times}")
        send_redo()
        if i < args.times - 1:
            time.sleep(args.delay)

    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
