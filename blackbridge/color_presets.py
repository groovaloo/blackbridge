#!/usr/bin/env python3
"""Named CDL color-grading presets, applied through the real Resolve bridge
(TimelineItem.SetCDL, confirmed working on 16.2.8 -- see DESCOBERTAS_16.2.8.md).

CDL (ASC Color Decision List) is the industry-standard "here's a look, as
four numbers per channel" format -- slope/offset/power per RGB channel plus
overall saturation. That's exactly what a named preset needs to store.

Data lives in presets.json, one entry per FILM (not per colorist -- a
colorist's work varies film to film, so the look belongs to the film, not
the person in general). Each entry has colorist/director/film/year so it
can be found from any of those angles, not just by a name you have to
remember.

Applies to whatever clip is at the current playhead on the current
timeline, on node 1 unless --node is given.

Usage:
    python3 color_presets.py --list
    python3 color_presets.py --director "Andrei Tarkovsky"
    python3 color_presets.py --colorist "Sven Nykvist"
    python3 color_presets.py --film Stalker
    python3 color_presets.py alexander_knyazhinsky_stalker
    python3 color_presets.py alexander_knyazhinsky_stalker --node 2

Add a preset by adding an entry to presets.json -- describe the
reference/intent in "description", not just the numbers, so the next
person (or the next session) knows why those values were chosen.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from bridge_client import BridgeClient, BridgeError, BridgeTimeout

PRESETS_FILE = Path(__file__).parent / "presets.json"


def load_presets() -> list[dict]:
    with open(PRESETS_FILE) as f:
        return json.load(f)


def print_preset_line(p: dict) -> None:
    print(f"  {p['id']}")
    print(f"      {p['colorist']} -- {p['director']}, \"{p['film']}\" ({p['year']})")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("preset_id", nargs="?", help="preset id to apply")
    ap.add_argument("--node", type=int, default=1)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--colorist", type=str, default=None, help="filter/search by colorist (substring, case-insensitive)")
    ap.add_argument("--director", type=str, default=None, help="filter/search by director (substring, case-insensitive)")
    ap.add_argument("--film", type=str, default=None, help="filter/search by film title (substring, case-insensitive)")
    args = ap.parse_args()

    presets = load_presets()

    def matches(p: dict) -> bool:
        if args.colorist and args.colorist.lower() not in p["colorist"].lower():
            return False
        if args.director and args.director.lower() not in p["director"].lower():
            return False
        if args.film and args.film.lower() not in p["film"].lower():
            return False
        return True

    if args.list or args.colorist or args.director or args.film or not args.preset_id:
        found = [p for p in presets if matches(p)]
        if not found:
            print("No presets match.", file=sys.stderr)
            return 1
        print(f"{len(found)} preset(s):")
        for p in found:
            print_preset_line(p)
        return 0

    preset = next((p for p in presets if p["id"] == args.preset_id), None)
    if not preset:
        print(f"error: unknown preset id '{args.preset_id}'. Use --list to see options.", file=sys.stderr)
        return 1

    cdl = preset["cdl"]
    client = BridgeClient()
    try:
        result = client.call(
            "set_cdl",
            node_index=args.node,
            slope=cdl["slope"],
            offset=cdl["offset"],
            power=cdl["power"],
            saturation=cdl["saturation"],
        )
    except (BridgeTimeout, BridgeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    print(f"applied '{preset['id']}' ({preset['colorist']}, {preset['film']} {preset['year']}) to node {args.node}: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
