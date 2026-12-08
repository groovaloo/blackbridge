#!/usr/bin/env python3
"""Warn when the Resolve render queue is getting close to full.

Why this exists: on 16/08/2026 the render queue on this machine had
accumulated 11 stale jobs from unrelated past sessions, silently
blocking new renders from ever running -- and `DeleteRenderJob` doesn't
exist in this Resolve version, so a script can't clear them itself.
11 is the highest count seen in practice, not a documented hard limit,
but treated as the effective ceiling until shown otherwise.

Run this BEFORE queueing any new render job. If it warns, Nuno needs
to clear old jobs by hand in the Deliver page (select old jobs, Remove)
-- there's no scripted way to do it for him.

Usage:
    python3 check_render_queue.py
    python3 check_render_queue.py --threshold 8
"""
from __future__ import annotations

import argparse
import sys

from bridge_client import BridgeClient

OBSERVED_MAX = 11


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--threshold", type=int, default=10, help="warn at this many queued jobs (default 10)")
    args = ap.parse_args()

    client = BridgeClient()
    jobs = client.call("get_render_job_list")
    count = len(jobs) if isinstance(jobs, dict) else len(jobs or [])

    print(f"{count} job(s) in the render queue.")
    if count >= args.threshold:
        print(
            f"WARNING: queue at {count}/{OBSERVED_MAX} (observed practical max) -- "
            "clear old jobs by hand in Deliver page (select, Remove) before queueing more. "
            "DeleteRenderJob doesn't exist in this Resolve version, this can't be done by script.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
