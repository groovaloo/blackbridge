"""MCP server exposing DaVinci Resolve (Free edition) editing tools.

Every tool routes through the in-Resolve Lua bridge (bridge/resolve_bridge.lua),
which must be running inside DaVinci Resolve:

    Workspace > Console (Lua):  dofile("<repo>/bridge/resolve_bridge.lua")
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

try:
    from .bridge_client import BridgeClient, BridgeError, BridgeTimeout
except ImportError:  # run directly as a script (`python3 server.py`), not as a package
    from bridge_client import BridgeClient, BridgeError, BridgeTimeout

mcp = FastMCP("davinci-resolve-free")
bridge = BridgeClient()


def _call(op: str, **args) -> Any:
    try:
        return bridge.call(op, **args)
    except BridgeTimeout as e:
        return {"error": "bridge_not_running", "detail": str(e),
                "hint": "In Resolve open Workspace > Console (Lua) and run "
                        'dofile("<repo>/bridge/resolve_bridge.lua").'}
    except BridgeError as e:
        return {"error": "operation_failed", "detail": str(e)}


# ====================== status / app ======================

@mcp.tool()
def resolve_info() -> Any:
    """Resolve product name, version, current page. Call first to confirm the
    bridge is connected."""
    return _call("get_info")


@mcp.tool()
def open_page(page: str) -> Any:
    """Switch the active page: media, cut, edit, fusion, color, fairlight, deliver."""
    return _call("open_page", page=page)


# ====================== projects ======================

@mcp.tool()
def list_projects() -> Any:
    """List project names in the current project-manager folder."""
    return _call("list_projects")


@mcp.tool()
def current_project() -> Any:
    """Current project's name and timeline count."""
    return _call("get_current_project")


@mcp.tool()
def open_project(name: str) -> Any:
    """Open an existing project by name."""
    return _call("open_project", name=name)


@mcp.tool()
def create_project(name: str) -> Any:
    """Create and open a new project."""
    return _call("create_project", name=name)


@mcp.tool()
def save_project() -> Any:
    """Save the current project."""
    return _call("save_project")


@mcp.tool()
def close_project() -> Any:
    """Close the current project (prompts to save in Resolve if needed)."""
    return _call("close_project")


@mcp.tool()
def get_project_setting(key: str = "") -> Any:
    """Read a project setting (empty key returns all settings)."""
    return _call("get_project_setting", key=key)


@mcp.tool()
def set_project_setting(key: str, value: str) -> Any:
    """Set a project setting, e.g. timelineFrameRate, timelineResolutionWidth."""
    return _call("set_project_setting", key=key, value=value)


# ====================== media ======================

@mcp.tool()
def import_media(paths: list[str]) -> Any:
    """Import media files (absolute paths on the Resolve machine) into the current
    media pool folder."""
    return _call("import_media", paths=paths)


@mcp.tool()
def list_media() -> Any:
    """List clips in the media pool root (name, type, fps, duration, resolution)."""
    return _call("list_media")


@mcp.tool()
def list_bins() -> Any:
    """List sub-folder (bin) names in the media pool root."""
    return _call("list_bins")


@mcp.tool()
def list_bin_media(name: str) -> Any:
    """List clips inside any bin by name, searched recursively through all
    sub-folders (not just the media pool root or whichever bin happens to be
    'current' in the UI)."""
    return _call("list_bin_media", name=name)


@mcp.tool()
def move_clip_to_bin(name: str, bin: str = "") -> Any:
    """Move a clip (or a timeline, which is a special clip) to a target bin
    by name, searching the whole media pool tree for it first. Omit bin to
    move it to the Master/root folder."""
    return _call("move_clip_to_bin", name=name, bin=bin)


@mcp.tool()
def create_bin(name: str) -> Any:
    """Create a new bin (sub-folder) in the media pool root."""
    return _call("create_bin", name=name)


@mcp.tool()
def get_clip_property(name: str, property: str = "") -> Any:
    """Get a media pool clip's property by clip name (empty property = all)."""
    return _call("get_clip_property", name=name, property=property)


@mcp.tool()
def delete_clips(names: list[str]) -> Any:
    """Delete media pool clips (root folder) by name. NOTE: on Resolve 16.2.8
    this does NOT remove any instance of the clip already placed on a
    timeline -- it leaves an orphaned/offline item there. Use
    delete_timeline_clip first if the clip is on the timeline you're
    editing."""
    return _call("delete_clips", names=names)


@mcp.tool()
def delete_timeline_clip(name: str, track_type: str = "video", track_index: int = 1) -> Any:
    """Remove a clip from a timeline track by name (does not touch the media
    pool item). Use this to clean up a clip that's on the timeline; use
    delete_clips to remove it from the media pool entirely."""
    return _call("delete_timeline_clip", name=name, track_type=track_type, track_index=track_index)


@mcp.tool()
def rename_clip(name: str, new_name: str) -> Any:
    """Rename a media pool clip's display name (Clip Name). Does not rename
    the underlying file on disk."""
    return _call("rename_clip", name=name, new_name=new_name)


# ====================== timelines ======================

@mcp.tool()
def list_timelines() -> Any:
    """List timeline names in the current project."""
    return _call("list_timelines")


@mcp.tool()
def current_timeline() -> Any:
    """Current timeline name, frame range and track counts."""
    return _call("get_current_timeline")


@mcp.tool()
def set_current_timeline(name: str) -> Any:
    """Make the named timeline the current one."""
    return _call("set_current_timeline", name=name)


@mcp.tool()
def create_timeline(name: str) -> Any:
    """Create a new empty timeline."""
    return _call("create_timeline", name=name)


@mcp.tool()
def create_timeline_from_clips(name: str, clip_names: list[str]) -> Any:
    """Create a timeline pre-filled with the named media pool clips."""
    return _call("create_timeline_from_clips", name=name, clip_names=clip_names)


@mcp.tool()
def duplicate_timeline(name: str, new_name: str) -> Any:
    """Duplicate a timeline under a new name."""
    return _call("duplicate_timeline", name=name, new_name=new_name)


@mcp.tool()
def delete_timeline(name: str) -> Any:
    """Delete a timeline by name."""
    return _call("delete_timeline", name=name)


@mcp.tool()
def append_clips(clip_names: list[str] | None = None) -> Any:
    """Append media pool clips to the current timeline (all clips if names omitted)."""
    return _call("append_clips", clip_names=clip_names)


# ====================== tracks & items ======================

@mcp.tool()
def get_track_count(track_type: str = "video") -> Any:
    """Number of tracks of a type: video, audio, or subtitle."""
    return _call("get_track_count", track_type=track_type)


@mcp.tool()
def add_track(track_type: str = "video") -> Any:
    """Add a track of the given type (video, audio, subtitle)."""
    return _call("add_track", track_type=track_type)


@mcp.tool()
def delete_track(track_type: str, index: int) -> Any:
    """Delete the track at index (1-based) of the given type."""
    return _call("delete_track", track_type=track_type, index=index)


@mcp.tool()
def set_track_name(track_type: str, index: int, name: str) -> Any:
    """Rename a track."""
    return _call("set_track_name", track_type=track_type, index=index, name=name)


@mcp.tool()
def set_track_enable(track_type: str, index: int, enabled: bool) -> Any:
    """Enable or disable a track."""
    return _call("set_track_enable", track_type=track_type, index=index, enabled=enabled)


@mcp.tool()
def get_timeline_items(track_type: str = "video", index: int = 1) -> Any:
    """List clips on a track (name, start, end, duration)."""
    return _call("get_timeline_items", track_type=track_type, index=index)


@mcp.tool()
def read_timeline(fps: int = 24, relative_tc: bool = True) -> Any:
    """FULL map of the current timeline in one call: every video AND audio
    track, each item with name, absolute start/end frames, duration, source
    in/out (LeftOffset/RightOffset), enabled flag, is_transition, Fusion comp
    count, clip color; plus markers and per-track lock state. With relative_tc
    (default), each item also gets start_s/end_s in seconds from the timeline
    start (pass the timeline's real fps — Homem/Cut timelines are 24, iPhone
    media is 30; GetSetting for fps does not exist in this Resolve). Use this
    whenever you need to know the state of the whole timeline."""
    return _call("read_timeline", fps=fps, relative_tc=relative_tc)


@mcp.tool()
def place_audio(clip_name: str, at_s: float, src_in: int | None = None,
                src_out: int | None = None, track: int | None = None,
                allow_new_track: bool = True, fps: int = 24) -> Any:
    """MONTAGE: drop a sound at an EXACT second of the current timeline.
    Replaces hand-written resolve_eval for J-cuts / L-cuts / sound layers.
    Finds the clip (recursive), guarantees a FREE audio track (creates a
    stereo one if needed — AddTrack('audio') alone fails in this Resolve),
    places at at_s (seconds from timeline start), optionally trimmed to
    src_in..src_out (source frames — use to cut a long tail). Audio only.
    J-cut = at_s = scene_start - lead. L-cut = at_s so the sound runs past
    the scene end. Errors instead of overwriting if the position is busy."""
    return _call("place_audio", clip_name=clip_name, at_s=at_s, src_in=src_in,
                 src_out=src_out, track=track, allow_new_track=allow_new_track, fps=fps)


@mcp.tool()
def strip_by_name(name_substr: str, video: bool = True, audio: bool = True) -> Any:
    """MONTAGE: delete from the current timeline every clip whose name
    contains name_substr (case-insensitive). Use to clean tails / overlays
    left by an FCPXML reorder (e.g. strip_by_name('IMG_0374'))."""
    return _call("strip_by_name", name_substr=name_substr, video=video, audio=audio)


@mcp.tool()
def set_item_property(track_type: str, track_index: int, item_index: int,
                      property: str, value: Any) -> Any:
    """Set a timeline item property (Pan, Tilt, ZoomX, ZoomY, Opacity,
    CompositeMode, RetimeProcess, CropLeft, ...). Items are 1-based per track."""
    return _call("set_item_property", track_type=track_type, track_index=track_index,
                 item_index=item_index, property=property, value=value)


# ====================== markers ======================

@mcp.tool()
def add_marker(frame: int, color: str = "Blue", name: str = "", note: str = "",
               duration: int = 1, custom_data: str = "") -> Any:
    """Add a marker to the current timeline at a frame."""
    return _call("add_marker", frame=frame, color=color, name=name, note=note,
                 duration=duration, custom_data=custom_data)


@mcp.tool()
def get_markers() -> Any:
    """All markers on the current timeline, keyed by frame."""
    return _call("get_markers")


@mcp.tool()
def delete_marker(frame: int) -> Any:
    """Delete the marker at a frame."""
    return _call("delete_marker", frame=frame)


@mcp.tool()
def delete_markers_by_color(color: str) -> Any:
    """Delete all markers of a color ('All' deletes every marker)."""
    return _call("delete_markers_by_color", color=color)


# ====================== color (Free-compatible) ======================

@mcp.tool()
def get_num_nodes() -> Any:
    """Number of color nodes on the current video item."""
    return _call("get_num_nodes")


@mcp.tool()
def set_lut(node_index: int, lut_path: str) -> Any:
    """Apply a LUT to a node (1-based) on the current video item."""
    return _call("set_lut", node_index=node_index, lut_path=lut_path)


@mcp.tool()
def set_cdl(node_index: int, slope: str, offset: str, power: str,
            saturation: float = 1.0) -> Any:
    """Apply CDL (slope/offset/power as 'R G B' strings) to a node on the current item."""
    return _call("set_cdl", node_index=node_index, slope=slope, offset=offset,
                 power=power, saturation=saturation)


@mcp.tool()
def add_color_version(name: str, version_type: int = 0) -> Any:
    """Add a color version to the current video item (0=local, 1=remote)."""
    return _call("add_color_version", name=name, version_type=version_type)


# ====================== render / delivery ======================
# NOTE: Free edition limits — 8-bit, <= UHD 3840x2160, <= 60fps. Studio-only
# effects watermark the output.

@mcp.tool()
def list_render_presets() -> Any:
    """List available render presets."""
    return _call("list_render_presets")


@mcp.tool()
def get_render_formats() -> Any:
    """Map of available render formats to file extensions."""
    return _call("get_render_formats")


@mcp.tool()
def get_render_codecs(format: str) -> Any:
    """Available codecs for a render format."""
    return _call("get_render_codecs", format=format)


@mcp.tool()
def set_render_format_and_codec(format: str, codec: str) -> Any:
    """Set the current render format and codec."""
    return _call("set_render_format_and_codec", format=format, codec=codec)


@mcp.tool()
def load_render_preset(name: str) -> Any:
    """Load a render preset by name."""
    return _call("load_render_preset", name=name)


@mcp.tool()
def set_render_settings(settings: dict) -> Any:
    """Set render settings, e.g. {"TargetDir": "/out", "CustomName": "v1",
    "FormatWidth": 1920, "FormatHeight": 1080, "MarkIn": 0, "MarkOut": 240}."""
    return _call("set_render_settings", settings=settings)


@mcp.tool()
def add_render_job() -> Any:
    """Add the current render settings to the render queue; returns the job id."""
    return _call("add_render_job")


@mcp.tool()
def get_render_job_list() -> Any:
    """List queued render jobs."""
    return _call("get_render_job_list")


@mcp.tool()
def delete_render_job(job_id: str) -> Any:
    """Remove a render job from the queue."""
    return _call("delete_render_job", job_id=job_id)


@mcp.tool()
def start_render() -> Any:
    """Start rendering the queue."""
    return _call("start_render")


@mcp.tool()
def stop_render() -> Any:
    """Stop rendering."""
    return _call("stop_render")


@mcp.tool()
def is_rendering() -> Any:
    """Whether a render is in progress."""
    return _call("is_rendering")


@mcp.tool()
def get_render_job_status(job_id: str) -> Any:
    """Status/progress of a render job."""
    return _call("get_render_job_status", job_id=job_id)


# ====================== interchange ======================

@mcp.tool()
def import_timeline(file_path: str, options: dict | None = None) -> Any:
    """Import a timeline from AAF/EDL/XML/FCPXML/DRT/OTIO. Returns the new timeline name."""
    return _call("import_timeline", file_path=file_path, options=options or {})


# export_timeline REMOVIDO (29/08/2026): Timeline:Export() nao existe no
# Resolve 16.2.8 Free (ver DESCOBERTAS_16.2.8.md seccao FASE 0). Exportar a
# timeline a mao pela UI (File > Export > Timeline); import_timeline e o
# modulo timeline_xml tratam do resto.


# ====================== editing (Phase 2) ======================

@mcp.tool()
def place_clip(clip_name: str, record_frame: int | None = None,
               start_frame: int | None = None, end_frame: int | None = None,
               track_index: int | None = None, media_type: int | None = None) -> Any:
    """Place a media pool clip onto the current timeline with precise framing.
    start_frame/end_frame = in/out within the source; record_frame = where it lands
    on the timeline; media_type 1=video only, 2=audio only."""
    return _call("append_clip_range", clip_name=clip_name, record_frame=record_frame,
                 start_frame=start_frame, end_frame=end_frame, track_index=track_index,
                 media_type=media_type)


@mcp.tool()
def place_on_ghost_track(file_path: str | None = None, clip_name: str | None = None,
                         record_frame: int | None = None, track_index: int | None = None,
                         duration: int | None = None, track_name: str | None = None,
                         bin: str | None = None) -> Any:
    """ROTA 1 — 'ghost track': drop a title / card / insert at an EXACT timeline
    frame. The API can't insert mid-timeline or move the playhead, but
    AppendToTimeline with recordFrame works on a FREE position — and a brand-new
    video track is 100% free. Generate the card first as a file (ffmpeg / the
    credits tools); this only imports it and lands it in place.

    file_path imports a new media file; clip_name uses one already in the pool
    (searched recursively). record_frame defaults to the end of the target
    track's content. track_index defaults to a fresh track created on top
    (named track_name if given). duration (frames) is for stills; omit to use
    the clip's natural length. Errors instead of corrupting if the target
    position on that track is already occupied. Strips any linked audio that
    slips in. See ESTRATEGIA_TIMELINE.md Rota 1."""
    return _call("place_on_ghost_track", file_path=file_path, clip_name=clip_name,
                 record_frame=record_frame, track_index=track_index,
                 duration=duration, track_name=track_name, bin=bin)


# add_title / add_generator / add_fusion_title / add_fusion_generator
# REMOVIDOS (29/08/2026): nenhum dos Insert*IntoTimeline existe no Resolve
# 16.2.8 Free e nao ha como mover o playhead por API (ver DESCOBERTAS_16.2.8.md
# seccao FASE 0). Via de substituicao: gerar o titulo/gerador como ficheiro de
# media (ffmpeg / tools de creditos), importar para o Media Pool, e place_clip
# com record_frame numa pista de video vazia dedicada.


@mcp.tool()
def set_clip_color(track_type: str, track_index: int, item_index: int, color: str) -> Any:
    """Set the clip color label of a timeline item (Orange, Apricot, Yellow, Lime,
    Olive, Green, Teal, Navy, Blue, Purple, Violet, Pink, Tan, Beige, Brown, Chocolate)."""
    return _call("set_clip_color", track_type=track_type, track_index=track_index,
                 item_index=item_index, color=color)


@mcp.tool()
def get_timeline_setting(key: str = "") -> Any:
    """Read a current-timeline setting (empty key = all)."""
    return _call("get_timeline_setting", key=key)


@mcp.tool()
def set_timeline_setting(key: str, value: str) -> Any:
    """Set a current-timeline setting."""
    return _call("set_timeline_setting", key=key, value=value)


@mcp.tool()
def apply_fusion_zoom(clip_name: str | None = None, track_type: str = "video",
                      track_index: int = 1, item_index: int = 1,
                      size_from: float = 1.0, size_to: float = 1.3,
                      ease: str = "smooth", duration: int | None = None,
                      hold: float = 0.0,
                      center_from: dict | None = None,
                      center_to: dict | None = None) -> Any:
    """Animated zoom + virtual dolly on a timeline clip via a Fusion comp whose
    Transform.Size and Center are driven by EXPRESSIONS (survive export/import,
    unlike keyframes on this Resolve version). Fully autonomous, no render step.

    Target the clip by clip_name (searched across all video tracks) or by
    track_type/track_index/item_index. ease: smooth (default) | linear | in |
    out. duration defaults to the clip length. hold = fraction (0..1) held
    still before the move starts. center_from / center_to = {"x": .., "y": ..}
    for the dolly (Transform.Center, 0..1: x>0.5 = window left, y>0.5 = window
    down). Source 1080p on a 1080p timeline has almost no zoom headroom before
    softening — keep size_to <= ~1.35. Written to ALL Fusion comps on the clip
    (no API to pick/delete the active one). Re-applying overwrites, no stacking.
    See DESCOBERTAS_16.2.8.md sections FASE 1/2 and ESTRATEGIA_TIMELINE.md."""
    return _call("apply_fusion_zoom", clip_name=clip_name, track_type=track_type,
                 track_index=track_index, item_index=item_index,
                 size_from=size_from, size_to=size_to, ease=ease,
                 duration=duration, hold=hold,
                 center_from=center_from, center_to=center_to)


# ====================== high-level workflows ======================

@mcp.tool()
def bridge_status() -> Any:
    """Check whether the in-Resolve bridge is running and reachable. Use this when
    other tools report 'bridge_not_running'."""
    try:
        info = bridge.call("get_info", timeout=4)
        return {"connected": True, **info}
    except (BridgeTimeout, BridgeError) as e:
        return {"connected": False, "detail": str(e),
                "hint": "In DaVinci Resolve: Workspace > Console, switch to Lua, run "
                        'dofile("<repo>/bridge/resolve_bridge.lua").'}


@mcp.tool()
def assemble_rough_cut(media_paths: list[str], timeline_name: str,
                       bin_name: str | None = None) -> Any:
    """One-shot rough cut: (optionally create+select a bin) import the media files,
    create a timeline, and append every imported clip to it."""
    steps: dict[str, Any] = {}
    if bin_name:
        steps["bin"] = _call("create_bin", name=bin_name)
        steps["select_bin"] = _call("set_current_bin", name=bin_name)
    steps["import"] = _call("import_media", paths=media_paths)
    steps["timeline"] = _call("create_timeline", name=timeline_name)
    steps["append"] = _call("append_clips")
    return steps


@mcp.tool()
def render_to_file(target_dir: str, custom_name: str, preset: str | None = None) -> Any:
    """Queue and start rendering the current timeline to target_dir/custom_name.
    Optionally load a render preset first (e.g. 'YouTube - 1080p', 'H.264 Master').
    Free-edition limits apply: 8-bit, <= UHD 3840x2160, <= 60fps."""
    out: dict[str, Any] = {}
    if preset:
        out["preset"] = _call("load_render_preset", name=preset)
    out["settings"] = _call("set_render_settings",
                            settings={"TargetDir": target_dir, "CustomName": custom_name})
    out["job_id"] = _call("add_render_job")
    out["started"] = _call("start_render")
    return out


@mcp.tool()
def free_render_check(width: int, height: int, fps: float, bit_depth: int = 8) -> Any:
    """Advisory: flag render settings that exceed DaVinci Resolve Free limits
    (8-bit, <= UHD 3840x2160, <= 60fps). Does not change anything."""
    warnings = []
    if width > 3840 or height > 2160:
        warnings.append(f"{width}x{height} exceeds Free's UHD 3840x2160 ceiling (needs Studio).")
    if fps > 60:
        warnings.append(f"{fps}fps exceeds Free's 60fps ceiling (needs Studio).")
    if bit_depth > 8:
        warnings.append(f"{bit_depth}-bit exceeds Free's 8-bit ceiling (needs Studio).")
    return {"ok": not warnings, "warnings": warnings}


# ====================== power tool ======================

@mcp.tool()
def resolve_eval(lua_code: str) -> Any:
    """Run arbitrary Lua inside Resolve against the live `resolve` object. Code MUST
    `return` a value, e.g. 'return resolve:GetProjectManager():GetCurrentProject():GetName()'.
    Escape hatch for operations not yet wrapped as a dedicated tool."""
    return _call("eval", code=lua_code)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
