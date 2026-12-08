#!/usr/bin/env python3
"""Render the current (or named) timeline in full and open it in QuickTime
Player, so the Nuno can watch it fullscreen at native resolution.

Why this exists: Resolve's own Cinema Viewer / fullscreen playback goes
through the timeline proxy pipeline -- on this machine Proxy Mode
("Quarter Resolution") has to stay on to not overheat (see CLAUDE.md), so
fullscreen-in-Resolve always looks soft/blurred. Rendering the real file
and opening it in QuickTime Player sidesteps the proxy entirely (see
DESCOBERTAS_16.2.8.md, "Visualizador de ecrã inteiro do Resolve fica
desfocado"). This script is that fix as one step instead of doing it by
hand each time: SetRenderSettings + AddRenderJob + StartRendering (via
the bridge) -> wait for the render -> `open -a "QuickTime Player"`.

Usage:
    python3 preview_full_timeline.py --out-name my_preview
    python3 preview_full_timeline.py --timeline "Preview_Hotel_Glance" --out-name my_preview

Renders the ENTIRE current timeline (or the named one, if given) -- no
partial-range support here, that's what the render-job MarkIn/MarkOut
dance in DESCOBERTAS.md is for, this is deliberately the simple "just
show me the whole thing" case.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

from bridge_client import BridgeClient, BridgeError, BridgeTimeout

DEFAULT_TARGET_DIR = str(Path(__file__).resolve().parent.parent / "material_em_uso")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--timeline", type=str, default=None, help="timeline name (default: whichever is current)")
    ap.add_argument("--out-name", type=str, default="preview_full", help="output filename, no extension")
    ap.add_argument("--target-dir", type=str, default=DEFAULT_TARGET_DIR)
    ap.add_argument("--poll-interval", type=float, default=5.0, help="seconds between is_rendering checks")
    ap.add_argument("--timeout", type=float, default=600.0, help="max seconds to wait for the render")
    args = ap.parse_args()

    client = BridgeClient()

    if args.timeline:
        try:
            client.call("set_current_timeline", name=args.timeline)
        except (BridgeTimeout, BridgeError) as e:
            print(f"error: could not switch to timeline '{args.timeline}': {e}", file=sys.stderr)
            return 1

    try:
        client.call(
            "eval",
            code=(
                f'local pm = resolve:GetProjectManager(); local p = pm:GetCurrentProject(); '
                f'p:SetRenderSettings({{TargetDir = "{args.target_dir}", CustomName = "{args.out_name}"}}); '
                f'local jobs_before = p:GetRenderJobList(); '
                f'local id = p:AddRenderJob(); '
                f'local jobs = p:GetRenderJobList(); '
                f'local last_id = 0; '
                f'for k, v in pairs(jobs) do local n = tonumber(k); if n and n > last_id then last_id = n end end; '
                f'local ok = p:StartRendering(last_id); '
                f'return tostring(ok)'
            ),
        )
    except (BridgeTimeout, BridgeError) as e:
        print(f"error: render start failed: {e}", file=sys.stderr)
        return 1

    print("rendering...")
    waited = 0.0
    while waited < args.timeout:
        time.sleep(args.poll_interval)
        waited += args.poll_interval
        try:
            still_rendering = client.call("is_rendering")
        except (BridgeTimeout, BridgeError):
            continue
        if not still_rendering:
            break
    else:
        print("error: render did not finish within timeout", file=sys.stderr)
        return 1

    out_path = Path(args.target_dir) / f"{args.out_name}.mov"
    if not out_path.exists():
        out_path = Path(args.target_dir) / f"{args.out_name}.mp4"
    if not out_path.exists():
        print(f"error: expected output not found at {out_path}", file=sys.stderr)
        return 1

    print(f"rendered {out_path}, opening in QuickTime Player...")
    subprocess.run(["open", "-a", "QuickTime Player", str(out_path)], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
