#!/usr/bin/env python3
"""Walk the Nuno through deleting disposable/leftover timelines, one at a
time, without him having to read tiny text in the Media Pool.

Why this exists: `MediaPool:DeleteTimelines({...})` does not exist on
Resolve 16.2.8 -- confirmed, see DESCOBERTAS_16.2.8.md ("Apagar
timelines: sem API nesta versão"). There is no way to delete a timeline
by script. But `set_current_timeline` DOES work, and the Media Pool
visibly marks whichever timeline is "current" (a highlighted icon/red
marker on it) -- so this script exploits that as a *pointer*, not a
delete: it marks one timeline as current, tells the Nuno which one to
look for (by that visual marker, not by reading its name -- he has
trouble reading small text, see memory: user-health-context), waits for
him to confirm he deleted it by hand in the UI, then moves to the next.

Usage:
    python3 timeline_delete_helper.py --prefix _teste_
    python3 timeline_delete_helper.py --names _teste_a _teste_b _teste_c

Each step prints a short instruction and waits for Enter before marking
the next one -- run this interactively (a session/terminal the Nuno is
watching), not unattended.
"""
from __future__ import annotations

import argparse
import sys

from bridge_client import BridgeClient, BridgeError, BridgeTimeout


def list_timelines(client: BridgeClient) -> list[str]:
    result = client.call("list_timelines")
    if isinstance(result, list):
        return result
    if isinstance(result, dict):
        return list(result.values())
    return []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prefix", type=str, default=None, help="delete every timeline whose name starts with this")
    ap.add_argument("--names", nargs="*", default=None, help="explicit list of timeline names to delete")
    ap.add_argument("--keep-current", type=str, default="Preview_Hotel_Glance",
                     help="never touch this timeline even if it matches --prefix (default: Preview_Hotel_Glance)")
    args = ap.parse_args()

    client = BridgeClient()

    if args.names:
        targets = args.names
    elif args.prefix:
        all_tl = list_timelines(client)
        targets = [t for t in all_tl if t.startswith(args.prefix) and t != args.keep_current]
    else:
        print("error: give --prefix or --names", file=sys.stderr)
        return 1

    if not targets:
        print("nothing to delete.")
        return 0

    print(f"{len(targets)} timeline(s) to remove: {', '.join(targets)}")
    for name in targets:
        try:
            client.call("set_current_timeline", name=name)
        except (BridgeTimeout, BridgeError) as e:
            print(f"skip '{name}': {e}", file=sys.stderr)
            continue
        input(
            f"\n'{name}' is now marked CURRENT -- look for the highlighted/marked "
            f"clip icon in the Media Pool (not the name), right-click it, "
            f"'Remove Timeline...', confirm.\nPress Enter here once deleted "
            f"(or Ctrl+C to stop)... "
        )

    # Restore a sane current timeline so nothing is left dangling on a
    # timeline that no longer exists.
    try:
        client.call("set_current_timeline", name=args.keep_current)
    except (BridgeTimeout, BridgeError):
        pass

    print("done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
