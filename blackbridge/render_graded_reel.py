#!/usr/bin/env python3
"""Build a preset-comparison reel that is genuinely rendered BY DAVINCI
RESOLVE (TimelineItem:SetCDL + StartRendering) -- not a numpy/ffmpeg
shortcut like preset_reel.py. Use this when the output needs to have
actually gone through Resolve's own render engine, e.g. because a later
step depends on Resolve-side color management, or simply because the user
wants everything that ships to have come out of Resolve's Deliver page.

Requires the `davinci-resolve` MCP bridge to be connected (bridge_client.py
talks to the same resolve_bridge.lua used by the live MCP tools). Run this
from a context that has bridge access -- it's an orchestration script, not
something to run headless from a plain shell without the bridge up.

Critical discovery this tool exists to work around (see
DESCOBERTAS_16.2.8.md, "AddRenderJob so renderiza 1 frame..."):
On Resolve 16.2.8, a timeline built with `MediaPool.AppendToTimeline`
called with explicit start/end/recordFrame args (what the `place_clip`
bridge op / `Timeline.PlaceClip` uses) renders only the FIRST FRAME,
no matter what render settings are used -- StartRendering silently
produces a 1-frame file. The plain `MediaPool.AppendToTimeline(clipList)`
call (what `append_clips` uses, called once per clip, letting Resolve
auto-place each one after the last) renders correctly. So this tool
places every clip via repeated append_clips, never place_clip.

A second discovery: Resolve will NOT render a still image (a plain
imported .jpg) placed on the timeline for its full placed duration --
only ever 1 frame, regardless of placement method. Photos must first be
turned into a real (if trivial) video file -- a few seconds of the still,
looped, via ffmpeg -- before Resolve will render their full duration.
That's why this tool's first step is always an ffmpeg pre-pass.

Usage:
    python3 render_graded_reel.py /tmp/grading_frames/frame16_0048.92s.jpg \
        --presets emmanuel_lubezki_the_revenant sven_nykvist_the_sacrifice \
        --duration 5 --out-dir /tmp/resolve_render_test --name top6_FINAL \
        --render-preset "H.264 Master"
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bridge_client import BridgeClient, BridgeError, BridgeTimeout  # noqa: E402

PRESETS_FILE = Path(__file__).parent / "presets.json"


def load_presets() -> dict[str, dict]:
    with open(PRESETS_FILE) as f:
        return {p["id"]: p for p in json.load(f)}


def make_still_clip(image_path: Path, duration: float, fps: int, out_path: Path) -> None:
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", str(image_path),
        "-t", str(duration), "-r", str(fps), "-pix_fmt", "yuv420p",
        str(out_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed to build still clip: {result.stderr[-800:]}")


def lua_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", type=Path)
    ap.add_argument("--presets", nargs="+", required=True, help="preset ids from presets.json, in order")
    ap.add_argument("--duration", type=float, default=5.0, help="seconds per preset")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--name", type=str, required=True, help="output filename (no extension)")
    ap.add_argument("--render-preset", type=str, default="H.264 Master")
    ap.add_argument("--timeline-name", type=str, default=None)
    args = ap.parse_args()

    presets_by_id = load_presets()
    missing = [p for p in args.presets if p not in presets_by_id]
    if missing:
        print(f"error: unknown preset id(s): {missing}", file=sys.stderr)
        return 1
    chosen = [presets_by_id[p] for p in args.presets]

    print("1/4 building still-as-video source clip with ffmpeg...")
    still_clip = args.out_dir / f"_source_{args.name}.mp4"
    args.out_dir.mkdir(parents=True, exist_ok=True)
    make_still_clip(args.image, args.duration, args.fps, still_clip)

    client = BridgeClient()
    timeline_name = args.timeline_name or f"Render {args.name}"

    print("2/4 building timeline in Resolve (import, timeline, append x N, real SetCDL per clip)...")
    lua = """
local mp = resolve:GetProjectManager():GetCurrentProject():GetMediaPool()
mp:SetCurrentFolder(mp:GetRootFolder())
local imported = resolve:GetMediaStorage():AddItemListToMediaPool({IMPORT_PATH})
assert(imported and #imported > 0, "import failed")
local clip = imported[1]

local proj = resolve:GetProjectManager():GetCurrentProject()
local tl = mp:CreateEmptyTimeline(TIMELINE_NAME)
assert(tl, "timeline creation failed")
proj:SetCurrentTimeline(tl)

for i = 1, N_CLIPS do
  mp:AppendToTimeline({clip})
end

local items = tl:GetItemListInTrack("video", 1)
assert(#items == N_CLIPS, "expected N_CLIPS clips, got " .. tostring(#items))

local grades = {
GRADES_TABLE
}

for i, it in ipairs(items) do
  local g = grades[i]
  local ok = it:SetCDL({ NodeIndex = "1", Slope = g.slope, Offset = g.offset, Power = g.power, Saturation = g.sat })
  assert(ok, "SetCDL failed on clip " .. tostring(i))
end

return "timeline ready: " .. tl:GetName() .. " with " .. tostring(#items) .. " clips"
"""
    grades_lua = []
    for p in chosen:
        cdl = p["cdl"]
        grades_lua.append(
            "  { slope = " + lua_str(cdl["slope"]) + ", offset = " + lua_str(cdl["offset"]) +
            ", power = " + lua_str(cdl["power"]) + ", sat = " + lua_str(str(cdl["saturation"])) + " },"
        )
    lua = (lua
           .replace("{IMPORT_PATH}", lua_str(str(still_clip)))
           .replace("TIMELINE_NAME", lua_str(timeline_name))
           .replace("N_CLIPS", str(len(chosen)))
           .replace("GRADES_TABLE", "\n".join(grades_lua)))

    try:
        result = client.call("eval", code=lua)
    except (BridgeTimeout, BridgeError) as e:
        print(f"error building timeline: {e}", file=sys.stderr)
        return 1
    print("   " + str(result))

    print(f"3/4 rendering via Resolve's real render engine (preset: {args.render_preset})...")
    render_lua = f"""
local proj = resolve:GetProjectManager():GetCurrentProject()
proj:LoadRenderPreset({lua_str(args.render_preset)})
proj:DeleteAllRenderJobs()
local ok = proj:SetRenderSettings({{
  TargetDir = {lua_str(str(args.out_dir))},
  CustomName = {lua_str(args.name)},
  SelectAllFrames = true,
}})
local job = proj:AddRenderJob()
local started = proj:StartRendering()
return "settings=" .. tostring(ok) .. " job=" .. tostring(job) .. " started=" .. tostring(started)
"""
    try:
        result = client.call("eval", code=render_lua)
    except (BridgeTimeout, BridgeError) as e:
        print(f"error starting render: {e}", file=sys.stderr)
        return 1
    print("   " + str(result))

    print("4/4 waiting for render to finish...")
    while True:
        try:
            still_going = client.call("is_rendering")
        except (BridgeTimeout, BridgeError):
            still_going = True
        if isinstance(still_going, dict):
            still_going = still_going.get("result", False)
        if not still_going:
            break
        time.sleep(2)

    out_file = args.out_dir / f"{args.name}.mov"
    if not out_file.exists():
        print(f"warning: expected output not found at {out_file} -- check Resolve's render queue", file=sys.stderr)
        return 1
    print(f"done: {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
