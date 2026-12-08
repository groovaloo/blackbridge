#!/usr/bin/env python3
"""Send Cmd+Z (undo) to DaVinci Resolve, N times, via a blind AppleScript
keystroke -- NOT computer-use (no screenshot, no vision, no per-click
token cost). This exists because the Resolve scripting API has no
Undo/Redo method at all, in any version (checked
docs_original/reference/resolve_scripting_api.txt) -- undo is a
UI-only operation, and this is the cheapest possible way to trigger it
from code instead of a human doing it by hand or an LLM doing it via
computer-use.

Brings Resolve to the front first (osascript activate), so the
keystroke actually reaches it regardless of which app currently has
focus.

IMPORTANT: this is a blunt instrument -- it can't target a specific
edit to undo, only "go back N steps" in whatever Resolve's undo stack
currently holds. Use --dry-run first to confirm intent before running
for real on a project with unsaved work you care about.

Usage:
    python3 resolve_undo.py --times 3
    python3 resolve_undo.py --times 1 --dry-run
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time


def send_undo() -> None:
    script = (
        'tell application "System Events" to keystroke "z" using command down'
    )
    subprocess.run(["osascript", "-e", script], check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--times", type=int, default=1, help="how many undo steps to send (default 1)")
    ap.add_argument("--delay", type=float, default=0.4, help="seconds between each undo, so Resolve keeps up (default 0.4)")
    ap.add_argument("--dry-run", action="store_true", help="print what would happen, send nothing")
    args = ap.parse_args()

    if args.times < 1:
        ap.error("--times must be >= 1")

    if args.dry_run:
        print(f"would activate Resolve and send Cmd+Z {args.times} time(s), {args.delay}s apart")
        return 0

    print("activating DaVinci Resolve...")
    subprocess.run(["osascript", "-e", 'tell application "DaVinci Resolve" to activate'], check=True)
    time.sleep(0.5)

    for i in range(args.times):
        print(f"undo {i + 1}/{args.times}")
        send_undo()
        if i < args.times - 1:
            time.sleep(args.delay)

    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
