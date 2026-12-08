--[[
  resolve_bridge.lua  --  In-Resolve RPC bridge for the FREE/Community edition.

  WHY: Resolve Free blocks EXTERNAL scripting (scriptapp("Resolve") -> nil), but
  scripts run INSIDE Resolve have full access to the live `resolve` object. This
  runs inside Resolve and exposes that object to an external MCP server over a
  file-based RPC channel.

  PROTOCOL
    Request  <DIR>/req.txt : a Lua table literal, e.g.
                 return { id="abc", op="create_timeline", args={ name="A" } }
             (Lua parses its own syntax via load() -> zero JSON-decode risk.)
    Response <DIR>/res.txt : JSON
                 {"id":"abc","ok":true,"result":...}  or  {"id":...,"ok":false,"error":"..."}

  RUN:  dofile("<repo>/bridge/resolve_bridge.lua")
  STOP: create <DIR>/stop  (or quit Resolve). UI is NOT blocked by this loop.
]]

-- PROTO version: bump to isolate this channel from any stale/rogue bridge
-- instance still polling an older filename. Must match bridge_client.py PROTO.
local PROTO = "v2"
local DIR  = (os.getenv("HOME") or "/tmp") .. "/.davinci-mcp-bridge"
local REQ  = DIR .. "/req." .. PROTO
local RES  = DIR .. "/res." .. PROTO
local STOP = DIR .. "/stop." .. PROTO
local POLL = 0.05
local MAX_SECONDS = 12 * 3600

os.execute('mkdir -p "' .. DIR .. '"')

----------------------------------------------------------------------
-- Obtain the live `resolve` object robustly.
-- In the Console it is a global. In some script contexts (e.g. the Fusion
-- Comp folder) it is NOT injected, so fall back and, if all else fails, abort
-- loudly instead of running broken and racing other instances.
----------------------------------------------------------------------
do
  local R = rawget(_G, "resolve")
  if not R and bmd and bmd.scriptapp then R = bmd.scriptapp("Resolve") end
  if not R and fusion and fusion.GetResolve then R = fusion:GetResolve() end
  if not R and app and app.GetResolve then R = app:GetResolve() end
  assert(R, "[bridge] FATAL: could not obtain the `resolve` object in this context. "
        .. "Start the bridge from Workspace > Console (Lua) where `resolve` exists, "
        .. "not from the Fusion 'Comp' Scripts folder.")
  resolve = R   -- expose to all ops below
end

----------------------------------------------------------------------
-- JSON encoder (decoding handled by Lua load())
----------------------------------------------------------------------
local function json_encode(v)
  local t = type(v)
  if v == nil then return "null"
  elseif t == "boolean" then return v and "true" or "false"
  elseif t == "number" then
    if v ~= v or v == math.huge or v == -math.huge then return "null" end
    return tostring(v)
  elseif t == "string" then
    return '"' .. v:gsub('[%z\1-\31\\"]', function(c)
      local m = {['"']='\\"',['\\']='\\\\',['\n']='\\n',['\r']='\\r',
                 ['\t']='\\t',['\b']='\\b',['\f']='\\f'}
      return m[c] or string.format('\\u%04x', string.byte(c))
    end) .. '"'
  elseif t == "table" then
    local n = 0; for _ in pairs(v) do n = n + 1 end
    if n == #v then
      local p = {}; for i = 1, #v do p[i] = json_encode(v[i]) end
      return "[" .. table.concat(p, ",") .. "]"
    else
      local p = {}
      for k, val in pairs(v) do
        if k ~= "__flags" then              -- strip Resolve's list metadata key
          p[#p + 1] = json_encode(tostring(k)) .. ":" .. json_encode(val)
        end
      end
      return "{" .. table.concat(p, ",") .. "}"
    end
  else return json_encode(tostring(v)) end
end

----------------------------------------------------------------------
-- Object accessors + helpers
----------------------------------------------------------------------
local function pm()   return resolve:GetProjectManager() end
local function proj() local p = pm():GetCurrentProject(); assert(p, "no project open"); return p end
local function mp()   return proj():GetMediaPool() end
local function tl()   local t = proj():GetCurrentTimeline(); assert(t, "no current timeline"); return t end

-- Convert a Resolve list-table ({1=a,2=b,__flags=N}) into a clean array.
local function to_array(t)
  local out = {}; for i, v in ipairs(t or {}) do out[i] = v end; return out
end

-- Find a media-pool clip in the root folder by name.
local function find_clip(name)
  for _, c in ipairs(mp():GetRootFolder():GetClipList() or {}) do
    if c:GetName() == name then return c end
  end
  return nil
end

-- Recursively find a sub-folder (bin) by name anywhere in the media pool tree.
local function find_folder(name, root)
  root = root or mp():GetRootFolder()
  if root:GetName() == name then return root end
  for _, f in ipairs(root:GetSubFolderList() or {}) do
    local found = find_folder(name, f)
    if found then return found end
  end
  return nil
end

-- Recursively find a clip (incl. timelines, which are special clips) anywhere
-- in the media pool tree, not just the root folder.
local function find_clip_anywhere(name, root)
  root = root or mp():GetRootFolder()
  for _, c in ipairs(root:GetClipList() or {}) do
    if c:GetName() == name then return c end
  end
  for _, f in ipairs(root:GetSubFolderList() or {}) do
    local found = find_clip_anywhere(name, f)
    if found then return found end
  end
  return nil
end

-- Find a timeline object by name.
local function find_timeline(name)
  local p = proj()
  for i = 1, p:GetTimelineCount() do
    local t = p:GetTimelineByIndex(i)
    if t:GetName() == name then return t end
  end
  return nil
end

----------------------------------------------------------------------
-- Operations
----------------------------------------------------------------------
local ops = {}

-- status / app -------------------------------------------------------
function ops.ping()    return "pong" end
local function safe_call(fn)
  -- NUNCA devolver nil: uma tabela Lua só com campos nil fica vazia, e uma
  -- tabela vazia não se distingue de uma lista vazia — o encoder JSON
  -- serializa-a como [] em vez de {}, e o lado Python rejeita ("'list'
  -- object is not a mapping"). Descoberto 08/08/2026 ao corrigir o crash
  -- de GetProductName: o crash ficou resolvido, mas os 3 campos desta
  -- versão falham sempre, e a tabela resultante ficava vazia.
  local ok, val = pcall(fn)
  if ok and val ~= nil then return val else return "unavailable" end
end

function ops.get_info()
  -- GetProductName/GetVersionString/GetCurrentPage não existem nesta
  -- versão (16.2.8) — confirmado em NOTES.md. Cada campo em pcall próprio,
  -- para um método em falta não rebentar os outros dois.
  return {
    product = safe_call(function() return resolve:GetProductName() end),
    version = safe_call(function() return resolve:GetVersionString() end),
    page = safe_call(function() return resolve:GetCurrentPage() end),
  }
end
function ops.open_page(a)        return resolve:OpenPage(a.page) end
function ops.get_current_page()  return safe_call(function() return resolve:GetCurrentPage() end) end

-- projects -----------------------------------------------------------
function ops.list_projects()        return to_array(pm():GetProjectListInCurrentFolder()) end
function ops.get_current_project()
  local p = pm():GetCurrentProject(); if not p then return nil end
  return { name = p:GetName(), timeline_count = p:GetTimelineCount() }
end
function ops.open_project(a)        return pm():LoadProject(a.name) ~= nil end
function ops.create_project(a)      return pm():CreateProject(a.name) ~= nil end
function ops.save_project()         return pm():SaveProject() end
function ops.close_project()        return pm():CloseProject(proj()) end
function ops.get_project_setting(a) return proj():GetSetting(a.key or "") end
function ops.set_project_setting(a) return proj():SetSetting(a.key, tostring(a.value)) end

-- media --------------------------------------------------------------
function ops.import_media(a)
  local clips = resolve:GetMediaStorage():AddItemListToMediaPool(a.paths)
  local names = {}; for i, c in ipairs(clips or {}) do names[i] = c:GetName() end
  return { imported = #names, names = names }
end
function ops.list_media()
  local out = {}
  for i, c in ipairs(mp():GetRootFolder():GetClipList() or {}) do
    out[i] = { name = c:GetName(), type = c:GetClipProperty("Type"),
               fps = c:GetClipProperty("FPS"), duration = c:GetClipProperty("Duration"),
               resolution = c:GetClipProperty("Resolution") }
  end
  return out
end

function ops.list_current_folder_media()
  local folder = mp():GetCurrentFolder()
  local out = {}
  for i, c in ipairs(folder:GetClipList() or {}) do
    out[i] = { name = c:GetName(), type = c:GetClipProperty("Type"),
               fps = c:GetClipProperty("FPS"), duration = c:GetClipProperty("Duration"),
               resolution = c:GetClipProperty("Resolution") }
  end
  return out
end
function ops.list_bins()
  local out = {}
  for i, f in ipairs(mp():GetRootFolder():GetSubFolderList() or {}) do out[i] = f:GetName() end
  return out
end
-- Lists the contents of any bin by name, searched recursively (not just the
-- root or whichever folder happens to be "current" in the UI). Covers the
-- gap where list_media/list_current_folder_media only ever see one folder.
function ops.list_bin_media(a)
  local folder = find_folder(a.name)
  assert(folder, "bin not found: " .. tostring(a.name))
  local out = {}
  for i, c in ipairs(folder:GetClipList() or {}) do
    out[i] = { name = c:GetName(), type = c:GetClipProperty("Type"),
               fps = c:GetClipProperty("FPS"), duration = c:GetClipProperty("Duration"),
               resolution = c:GetClipProperty("Resolution") }
  end
  return out
end

-- Moves a clip (or a timeline, which shows up as a special clip) from
-- wherever it currently lives to a target bin -- default target is the
-- Master/root folder, so this doubles as "bring this to Master so the Nuno
-- can see it without hunting through sub-folders".
function ops.move_clip_to_bin(a)
  local c = find_clip_anywhere(a.name)
  assert(c, "clip not found anywhere in the media pool: " .. tostring(a.name))
  local dest = a.bin and find_folder(a.bin) or mp():GetRootFolder()
  assert(dest, "bin not found: " .. tostring(a.bin))
  local ok = mp():MoveClips({ c }, dest)
  return { moved = ok and true or false }
end

function ops.create_bin(a)
  local f = mp():AddSubFolder(mp():GetRootFolder(), a.name)
  return f ~= nil and f:GetName() or false
end
function ops.get_clip_property(a)
  local c = find_clip(a.name); assert(c, "clip not found: " .. tostring(a.name))
  return a.property and c:GetClipProperty(a.property) or c:GetClipProperty()
end
function ops.delete_clips(a)
  local kill = {}
  for _, n in ipairs(a.names or {}) do
    local c = find_clip(n); if c then kill[#kill + 1] = c end
  end
  if #kill == 0 then return { deleted = 0 } end
  local ok = mp():DeleteClips(kill)
  return { deleted = ok and #kill or 0 }
end

-- Removes an item straight off a timeline track. NOT the same as
-- ops.delete_clips (that one removes the media pool item, which on this
-- version does NOT cascade to remove any timeline instance -- confirmed
-- 08/08/2026, leaves an orphaned/offline clip on the timeline). Use this
-- one when the goal is "take this clip off the timeline", use
-- ops.delete_clips when the goal is "remove this from the media pool".
function ops.delete_timeline_clip(a)
  local items = tl():GetItemListInTrack(a.track_type or "video", a.track_index or 1)
  local kill = {}
  for _, it in ipairs(items or {}) do
    if it:GetName() == a.name then kill[#kill + 1] = it end
  end
  if #kill == 0 then return { deleted = 0 } end
  local ok = tl():DeleteClips(kill)
  return { deleted = ok and #kill or 0 }
end

-- Renames a media pool clip's display name (the "Clip Name" property --
-- what shows in bins/timelines/Inspector). Does NOT rename the underlying
-- file on disk ("File Name" stays put); confirmed 09/08/2026 via
-- get_clip_property that these are two separate, independent properties.
function ops.rename_clip(a)
  local c = find_clip(a.name); assert(c, "clip not found: " .. tostring(a.name))
  return c:SetClipProperty("Clip Name", a.new_name)
end

-- timelines ----------------------------------------------------------
function ops.list_timelines()
  local p, out = proj(), {}
  for i = 1, p:GetTimelineCount() do out[i] = p:GetTimelineByIndex(i):GetName() end
  return out
end
function ops.get_current_timeline()
  local t = proj():GetCurrentTimeline(); if not t then return nil end
  return { name = t:GetName(), start_frame = t:GetStartFrame(), end_frame = t:GetEndFrame(),
           video_tracks = t:GetTrackCount("video"), audio_tracks = t:GetTrackCount("audio") }
end
function ops.set_current_timeline(a)
  local t = find_timeline(a.name); assert(t, "timeline not found: " .. tostring(a.name))
  return proj():SetCurrentTimeline(t)
end
function ops.create_timeline(a)
  local t = mp():CreateEmptyTimeline(a.name); return t ~= nil and t:GetName() or false
end
function ops.create_timeline_from_clips(a)
  local clips = {}
  for _, n in ipairs(a.clip_names or {}) do
    local c = find_clip(n); if c then clips[#clips + 1] = c end
  end
  local t = mp():CreateTimelineFromClips(a.name, clips)
  return t ~= nil and t:GetName() or false
end
function ops.duplicate_timeline(a)
  local t = find_timeline(a.name); assert(t, "timeline not found: " .. tostring(a.name))
  local d = t:DuplicateTimeline(a.new_name); return d ~= nil and d:GetName() or false
end
function ops.delete_timeline(a)
  local t = find_timeline(a.name); assert(t, "timeline not found: " .. tostring(a.name))
  return mp():DeleteTimelines({ t })
end
-- Appends media pool clips (by name, in the given order) to the END of the
-- current timeline. Searches the WHOLE media pool tree (sub-bins included).
-- Reports which names were found/missing. With strip_audio=true (default),
-- deletes any camera audio that rode along, for clips whose timeline start
-- is at/after the append point -- keeps the film's "clips sem som de camara"
-- rule (14/08/2026) without touching anything already on the timeline.
function ops.append_clips(a)
  local clips, found, missing = {}, {}, {}
  if a.clip_names then
    for _, n in ipairs(a.clip_names) do
      local c = find_clip_anywhere(n)
      if c then clips[#clips + 1] = c; found[#found + 1] = n else missing[#missing + 1] = n end
    end
  else
    clips = mp():GetRootFolder():GetClipList()
  end
  local t = tl()
  local start0 = t:GetStartFrame()
  -- append point = current end of the timeline (last frame of any track)
  local mark = 0
  for _, kind in ipairs({ "video", "audio" }) do
    for ti = 1, t:GetTrackCount(kind) do
      for _, it in ipairs(t:GetItemListInTrack(kind, ti) or {}) do
        if it:GetEnd() > mark then mark = it:GetEnd() end
      end
    end
  end
  local items = mp():AppendToTimeline(clips)
  local appended = (type(items) == "table") and #items or (items and 1 or 0)
  local stripped = 0
  if a.strip_audio ~= false and a.clip_names then
    local want = {}
    for _, n in ipairs(found) do want[n] = true end
    local kill = {}
    for ai = 1, t:GetTrackCount("audio") do
      for _, it in ipairs(t:GetItemListInTrack("audio", ai) or {}) do
        if it:GetStart() >= mark and want[it:GetName()] then kill[#kill + 1] = it end
      end
    end
    if #kill > 0 and t:DeleteClips(kill) then stripped = #kill end
  end
  return { appended = appended, found = found, missing = missing, audio_stripped = stripped }
end
function ops.append_all_to_timeline()
  local items = mp():AppendToTimeline(mp():GetRootFolder():GetClipList())
  if type(items) == "table" then return { appended = #items } end
  return { appended = items and 1 or 0 }
end

-- tracks & items -----------------------------------------------------
function ops.get_track_count(a)  return tl():GetTrackCount(a.track_type or "video") end
function ops.add_track(a)        return tl():AddTrack(a.track_type or "video") end
function ops.delete_track(a)     return tl():DeleteTrack(a.track_type or "video", a.index) end
function ops.set_track_name(a)   return tl():SetTrackName(a.track_type or "video", a.index, a.name) end
function ops.set_track_enable(a) return tl():SetTrackEnable(a.track_type or "video", a.index, a.enabled and true or false) end
function ops.get_timeline_items(a)
  local items, out = tl():GetItemListInTrack(a.track_type or "video", a.index or 1), {}
  for i, it in ipairs(items or {}) do
    out[i] = { name = it:GetName(), start = it:GetStart(), ["end"] = it:GetEnd(),
               duration = it:GetDuration() }
  end
  return out
end

-- Leitura COMPLETA da timeline atual: todas as pistas de video e audio, com
-- cada item (nome, posicao, duracao, in/out de fonte, ligado/desligado,
-- se e' transicao, nº de comps Fusion, cor). Uma chamada = o mapa todo.
-- args: relative_tc (default true) -> start_rel/end_rel em segundos desde o
--       inicio da timeline, alem dos frames absolutos.
function ops.read_timeline(a)
  local t = tl()
  local S = t:GetStartFrame()
  local fps = 24
  do  -- inferir fps do 1º item de video que tenha media 30fps? nao fiavel;
      -- usar GetSetting falha nesta versao. Deixar o cliente passar/assumir.
    fps = a.fps or 24
  end
  local rel = (a.relative_tc ~= false)
  local function pack(it)
    local mpi = it:GetMediaPoolItem()
    local r = {
      name = it:GetName(),
      start = it:GetStart(), ["end"] = it:GetEnd(),
      dur = it:GetEnd() - it:GetStart(),
      is_transition = (mpi == nil),
      src_in = it:GetLeftOffset(), src_out = it:GetRightOffset(),
      enabled = it:GetClipEnabled(),
      fusion_comps = it:GetFusionCompCount(),
      color = it:GetClipColor(),
    }
    if rel then
      r.start_s = (it:GetStart() - S) / fps
      r.end_s   = (it:GetEnd() - S) / fps
    end
    return r
  end
  local out = {
    name = t:GetName(), fps_assumed = fps,
    start_frame = S, end_frame = t:GetEndFrame(),
    video_tracks = t:GetTrackCount("video"),
    audio_tracks = t:GetTrackCount("audio"),
    V = {}, A = {}, markers = t:GetMarkers(),
  }
  for vi = 1, t:GetTrackCount("video") do
    local items = {}
    for _, it in ipairs(t:GetItemListInTrack("video", vi) or {}) do items[#items + 1] = pack(it) end
    out.V[vi] = { name = t:GetTrackName("video", vi), locked = t:GetIsTrackLocked("video", vi),
                  count = #items, items = items }
  end
  for ai = 1, t:GetTrackCount("audio") do
    local items = {}
    for _, it in ipairs(t:GetItemListInTrack("audio", ai) or {}) do items[#items + 1] = pack(it) end
    out.A[ai] = { name = t:GetTrackName("audio", ai), locked = t:GetIsTrackLocked("audio", ai),
                  count = #items, items = items }
  end
  return out
end
function ops.set_item_property(a)
  local items = tl():GetItemListInTrack(a.track_type or "video", a.track_index or 1)
  local it = items and items[a.item_index or 1]; assert(it, "timeline item not found")
  return it:SetProperty(a.property, a.value)
end

-- markers ------------------------------------------------------------
function ops.add_marker(a)
  return tl():AddMarker(a.frame or 0, a.color or "Blue", a.name or "", a.note or "",
                        a.duration or 1, a.custom_data or "")
end
function ops.get_markers()       return tl():GetMarkers() end
function ops.delete_marker(a)    return tl():DeleteMarkerAtFrame(a.frame) end
function ops.delete_markers_by_color(a) return tl():DeleteMarkersByColor(a.color) end

-- color (Free-compatible) --------------------------------------------
-- 16.2.8: TimelineItem:GetNumNodes() nao existe (ver DESCOBERTAS FASE 0).
-- Devolve nil em vez de rebentar, para nao partir fluxos de cor que so
-- querem aplicar CDL/LUT e nao precisam mesmo da contagem de nos.
function ops.get_num_nodes()
  local it = tl():GetCurrentVideoItem(); assert(it, "no current video item")
  if type(it.GetNumNodes) ~= "function" then return nil end
  return it:GetNumNodes()
end
function ops.set_lut(a)
  local it = tl():GetCurrentVideoItem(); assert(it, "no current video item")
  return it:SetLUT(a.node_index or 1, a.lut_path)
end
function ops.set_cdl(a)
  local it = tl():GetCurrentVideoItem(); assert(it, "no current video item")
  return it:SetCDL({ NodeIndex = tostring(a.node_index or 1), Slope = a.slope,
                     Offset = a.offset, Power = a.power, Saturation = tostring(a.saturation or 1) })
end
function ops.add_color_version(a)
  local it = tl():GetCurrentVideoItem(); assert(it, "no current video item")
  return it:AddVersion(a.name, a.version_type or 0)
end

-- render / delivery (mind Free limits: 8-bit / <=UHD / <=60fps) -------
function ops.list_render_presets()  return to_array(proj():GetRenderPresetList()) end
function ops.get_render_formats()    return proj():GetRenderFormats() end
function ops.get_render_codecs(a)    return proj():GetRenderCodecs(a.format) end
function ops.get_current_render_format_and_codec() return proj():GetCurrentRenderFormatAndCodec() end
function ops.set_render_format_and_codec(a) return proj():SetCurrentRenderFormatAndCodec(a.format, a.codec) end
function ops.load_render_preset(a)   return proj():LoadRenderPreset(a.name) end
function ops.set_render_settings(a)  return proj():SetRenderSettings(a.settings or {}) end
function ops.add_render_job()        return proj():AddRenderJob() end
function ops.delete_render_job(a)    return proj():DeleteRenderJob(a.job_id) end
function ops.delete_all_render_jobs() return proj():DeleteAllRenderJobs() end
function ops.get_render_job_list()   return proj():GetRenderJobList() end
function ops.start_render()          return proj():StartRendering() end
function ops.stop_render()           return proj():StopRendering() end
function ops.is_rendering()          return proj():IsRenderingInProgress() end
function ops.get_render_job_status(a) return proj():GetRenderJobStatus(a.job_id) end

-- interchange --------------------------------------------------------
function ops.import_timeline(a)
  local t = mp():ImportTimelineFromFile(a.file_path, a.options or {})
  return t ~= nil and t:GetName() or false
end
-- 16.2.8: Timeline:Export() / project:Export() / ExportAAF nao existem
-- (ver DESCOBERTAS FASE 0). Exportar timeline so pela UI:
-- File > Export > Timeline > FCPXML/AAF/EDL. Depois disso o import_timeline
-- e o modulo timeline_xml tratam do resto por codigo.
function ops.export_timeline(a)
  error("export_timeline: Timeline:Export nao existe no Resolve 16.2.8. "
     .. "Exportar a timeline a mao (File > Export > Timeline), depois usar "
     .. "import_timeline / timeline_xml. Ver DESCOBERTAS_16.2.8.md seccao FASE 0.")
end

-- editing (Phase 2) --------------------------------------------------
function ops.set_current_bin(a)
  for _, f in ipairs(mp():GetRootFolder():GetSubFolderList() or {}) do
    if f:GetName() == a.name then return mp():SetCurrentFolder(f) end
  end
  error("bin not found: " .. tostring(a.name))
end
-- Append a clip with precise in/out and placement (frames). All fields optional
-- except clip_name. media_type: 1=video only, 2=audio only.
function ops.append_clip_range(a)
  local c = find_clip_anywhere(a.clip_name); assert(c, "clip not found: " .. tostring(a.clip_name))
  local info = { mediaPoolItem = c }
  if a.start_frame  then info.startFrame  = a.start_frame  end
  if a.end_frame    then info.endFrame    = a.end_frame    end
  if a.record_frame then info.recordFrame = a.record_frame end
  if a.track_index  then info.trackIndex  = a.track_index  end
  if a.media_type   then info.mediaType   = a.media_type   end
  local items = mp():AppendToTimeline({ info })
  if type(items) == "table" then return { appended = #items } end
  return { appended = items and 1 or 0 }
end

-- ROTA 1 -- "pista fantasma": colocar um titulo / cartao / insert num frame
-- EXATO da timeline. A API nao deixa inserir a meio nem mover o playhead,
-- mas AppendToTimeline com recordFrame funciona numa posicao LIVRE -- e uma
-- pista de video nova esta 100% livre. Ver ESTRATEGIA_TIMELINE.md Rota 1.
-- O titulo/cartao gera-se antes como ficheiro (ffmpeg / tools de creditos);
-- esta op so o importa e larga no sitio certo.
-- args:
--   file_path    -- media a importar (opcional se clip_name dado)
--   clip_name    -- clip ja no Media Pool (procura recursiva)
--   record_frame -- frame da timeline (default: fim do conteudo na pista alvo)
--   track_index  -- pista de video alvo (default: cria pista nova no topo)
--   duration     -- nº de frames. Funciona para VIDEO. Para um STILL (PNG),
--                   o Resolve ignora e usa a duracao-padrao de still do
--                   projeto (~120f) -- para cartoes de duracao exata, gerar
--                   como .mov curto (as tools de creditos ja fazem isso).
--   bin          -- bin destino do import (default: pasta atual do Media Pool)
function ops.place_on_ghost_track(a)
  local t = tl()

  -- 1. media pool item
  local mpi
  if a.clip_name then
    mpi = find_clip_anywhere(a.clip_name)
    assert(mpi, "clip nao encontrado: " .. tostring(a.clip_name))
  elseif a.file_path then
    if a.bin then local f = find_folder(a.bin); if f then mp():SetCurrentFolder(f) end end
    local added = resolve:GetMediaStorage():AddItemListToMediaPool({ a.file_path })
    mpi = added and added[1]
    assert(mpi, "falha a importar: " .. tostring(a.file_path))
  else
    error("place_on_ghost_track: preciso de file_path ou clip_name")
  end

  -- 2. pista alvo (nova no topo por omissao)
  local ti, created_track = a.track_index, false
  if not ti then
    t:AddTrack("video")
    ti = t:GetTrackCount("video")
    created_track = true
    if a.track_name then t:SetTrackName("video", ti, a.track_name) end
  end

  -- 3. frame alvo
  local rf = a.record_frame
  if rf == nil then
    local items = t:GetItemListInTrack("video", ti)
    rf = (items and #items > 0) and items[#items]:GetEnd() or t:GetStartFrame()
  end

  -- 4. a posicao tem de estar LIVRE nessa pista (recordFrame em zona
  --    ocupada corrompe -- nota 08/08). Verificar contra uma estimativa.
  local dur_guess = a.duration or 120
  for _, it in ipairs(t:GetItemListInTrack("video", ti) or {}) do
    local s, e = it:GetStart(), it:GetEnd()
    if not (rf + dur_guess <= s or rf >= e) then
      error(string.format(
        "posicao [%d..%d] na pista V%d ja tem '%s' [%d..%d]. Usar outra "
        .. "pista ou outro frame -- recordFrame em zona ocupada corrompe.",
        rf, rf + dur_guess, ti, it:GetName(), s, e))
    end
  end

  -- 5. colocar
  local info = { mediaPoolItem = mpi, recordFrame = rf, trackIndex = ti, mediaType = 1 }
  if a.duration then info.startFrame = 0; info.endFrame = a.duration - 1 end
  local placed = mp():AppendToTimeline({ info })

  -- 6. limpar audio ligado que possa ter vindo (mediaType=1 as vezes ignorado)
  local removed_audio = 0
  for ati = 1, t:GetTrackCount("audio") do
    local kill = {}
    for _, it in ipairs(t:GetItemListInTrack("audio", ati) or {}) do
      if it:GetName() == mpi:GetName()
         and it:GetStart() >= rf - 2 and it:GetStart() <= rf + 2 then
        kill[#kill + 1] = it
      end
    end
    if #kill > 0 then t:DeleteClips(kill, false); removed_audio = removed_audio + #kill end
  end

  -- 7. relatar o que realmente ficou na pista
  local landed
  for _, it in ipairs(t:GetItemListInTrack("video", ti) or {}) do
    if it:GetName() == mpi:GetName()
       and math.abs(it:GetStart() - rf) <= 3 then landed = it end
  end
  return {
    ok = (type(placed) == "table" and #placed > 0) or placed == true,
    clip = mpi:GetName(), track = ti, created_track = created_track,
    requested_frame = rf,
    placed_start = landed and landed:GetStart() or nil,
    placed_dur = landed and (landed:GetEnd() - landed:GetStart()) or nil,
    removed_audio = removed_audio,
  }
end
-- 16.2.8: nenhum dos Insert*IntoTimeline existe, e nao ha como mover o
-- playhead por API (ver DESCOBERTAS FASE 0). Titulos/geradores entram por
-- outra via: gerar como ficheiro de media (ffmpeg / tools de creditos) ->
-- importar para o Media Pool -> place_clip com record_frame numa PISTA
-- VAZIA dedicada (posicao livre = sem conflito de ocupacao).
local function _no_insert(name)
  return function()
    error(name .. ": nao existe no Resolve 16.2.8. Alternativa: gerar como "
       .. "media, importar, e place_clip numa pista vazia. Ver "
       .. "DESCOBERTAS_16.2.8.md seccao FASE 0.")
  end
end
ops.insert_title            = _no_insert("insert_title")
ops.insert_fusion_title     = _no_insert("insert_fusion_title")
ops.insert_generator        = _no_insert("insert_generator")
ops.insert_fusion_generator = _no_insert("insert_fusion_generator")
-- 16.2.8: Timeline:GetSetting/SetSetting nao existem (ver DESCOBERTAS FASE 0).
function ops.get_timeline_setting()
  error("get_timeline_setting: Timeline:GetSetting nao existe no Resolve 16.2.8. "
     .. "Ver DESCOBERTAS_16.2.8.md seccao FASE 0.")
end
function ops.set_timeline_setting()
  error("set_timeline_setting: Timeline:SetSetting nao existe no Resolve 16.2.8. "
     .. "Ver DESCOBERTAS_16.2.8.md seccao FASE 0.")
end
function ops.set_clip_color(a)
  local items = tl():GetItemListInTrack(a.track_type or "video", a.track_index or 1)
  local it = items and items[a.item_index or 1]; assert(it, "timeline item not found")
  return it:SetClipColor(a.color)
end
function ops.get_current_video_item()
  local it = tl():GetCurrentVideoItem(); if not it then return nil end
  -- GetNumNodes nao existe ao nivel do item na 16.2.8 (ver DESCOBERTAS FASE 0)
  local nodes = (type(it.GetNumNodes) == "function") and it:GetNumNodes() or nil
  return { name = it:GetName(), num_nodes = nodes, duration = it:GetDuration(),
           start = it:GetStart(), ["end"] = it:GetEnd(),
           left_offset = it:GetLeftOffset(), right_offset = it:GetRightOffset() }
end

-- Fusion por clip (Fase 2) -----------------------------------------
-- Encontra um TimelineItem: por clip_name (procura em todas as pistas de
-- video), ou por track_type/track_index/item_index.
local function find_item(a)
  local t = tl()
  if a.clip_name then
    local vt = t:GetTrackCount("video")
    for ti = 1, vt do
      for _, it in ipairs(t:GetItemListInTrack("video", ti) or {}) do
        if it:GetName() == a.clip_name then return it end
      end
    end
    error("timeline item nao encontrado por nome: " .. tostring(a.clip_name))
  end
  local items = t:GetItemListInTrack(a.track_type or "video", a.track_index or 1)
  local it = items and items[a.item_index or 1]
  assert(it, "timeline item nao encontrado")
  return it
end

-- Constroi a string de expressao Fusion para uma rampa com easing.
-- t normalizado 0..1 sobre a duracao; hold = fracao inicial parada (0..1);
-- ease: linear|smooth|in|out. (Center usa Point(<x>,<y>) -- ver FASE 2.)
local function ramp_expr(from_v, to_v, dur_f, ease, hold)
  hold = hold or 0
  local D = math.max(dur_f, 1)
  local x
  if hold > 0 then
    x = string.format("max(0,min(1,(time/%d - %s)/%s))", D, tostring(hold), tostring(1 - hold))
  else
    x = string.format("max(0,min(1,time/%d))", D)
  end
  local e
  if ease == "linear" then e = x
  elseif ease == "in"  then e = "(" .. x .. "*" .. x .. ")"
  elseif ease == "out" then e = "(1-(1-" .. x .. ")*(1-" .. x .. "))"
  else e = "(" .. x .. "*" .. x .. "*(3-2*" .. x .. "))" end  -- smooth (default)
  return string.format("%s + (%s-%s)*%s",
    tostring(from_v), tostring(to_v), tostring(from_v), e)
end

-- apply_fusion_zoom: zoom + dolly virtual num clip da timeline. Mete um no
-- Transform num comp Fusion, com Size e Center animados por EXPRESSAO
-- (sobrevivem ao round-trip; keyframes nao -- ver DESCOBERTAS FASE 1/2).
-- Center e' animado com Point(<x_expr>, <y_expr>) -- as sub-chaves .X/.Y
-- NAO existem nesta versao. Aplica a TODOS os comps do clip porque nao ha
-- API para escolher/apagar o comp ativo (FASE 1/2).
-- Convencao Center (janela visivel sobre a fonte): X>0.5 janela p/ esquerda,
-- Y>0.5 janela p/ baixo. Fonte 1080p em timeline 1080p => quase sem margem
-- de zoom sem amolecer; manter to ~<=1.35.
-- args: clip_name | (track_type,track_index,item_index);
--   size_from (1.0), size_to (1.3), ease ("smooth"|"linear"|"in"|"out"),
--   duration (def = comprimento do clip), hold (0..1, fracao parada antes de
--   mover), center_from={x,y}, center_to={x,y} (opcional).
function ops.apply_fusion_zoom(a)
  local it = find_item(a)
  local dur  = a.duration or (it:GetEnd() - it:GetStart())
  local ease = a.ease or "smooth"
  local hold = a.hold or 0
  local sfrom = a.size_from or a["from"] or 1.0
  local sto   = a.size_to   or a["to"]   or 1.3

  if it:GetFusionCompCount() == 0 then it:AddFusionComp() end

  local size_expr = ramp_expr(sfrom, sto, dur, ease, 0)
  local cx_expr, cy_expr, center_expr
  if a.center_from and a.center_to then
    cx_expr = ramp_expr(a.center_from.x, a.center_to.x, dur, ease, hold)
    cy_expr = ramp_expr(a.center_from.y, a.center_to.y, dur, ease, hold)
    center_expr = "Point(" .. cx_expr .. ", " .. cy_expr .. ")"
  end

  local n = it:GetFusionCompCount()
  for i = 1, n do
    local fc = it:GetFusionCompByIndex(i)
    fc:Lock()
    local mi = fc:FindTool("MediaIn1")
    local mo = fc:FindTool("MediaOut1")
    assert(mi and mo, "comp " .. i .. " sem MediaIn1/MediaOut1")
    local old = fc:FindTool("Transform1"); if old then old:Delete() end
    local xf = fc:AddTool("Transform", -32768, -32768)
    xf:ConnectInput("Input", mi)
    mo:ConnectInput("Input", xf)
    xf.Size:SetExpression(size_expr)
    if center_expr then xf.Center:SetExpression(center_expr) end
    fc:Unlock()
  end

  return { item = it:GetName(), comps_written = n, ease = ease, duration = dur,
           hold = hold, size_expr = size_expr, center_expr = center_expr }
end

-- MONTAGEM: colocar um som num segundo exato da timeline atual ----
-- Substitui o resolve_eval a` mao para J-cuts / L-cuts / camadas de som.
-- Encontra o clip (recursivo), garante uma pista de audio LIVRE nessa
-- zona (cria pista stereo nova se preciso -- AddTrack("audio") sozinho
-- falha nesta versao), coloca no `at_s` (segundos desde o inicio da
-- timeline), opcionalmente com in/out de fonte. So audio (mediaType=2).
-- args:
--   clip_name (req), at_s (req, segundos desde o inicio da timeline),
--   src_in / src_out (frames de fonte, opcional -- para aparar a cauda),
--   track (indice de pista de audio; default = 1a livre, ou nova),
--   allow_new_track (default true).
-- Um J-cut faz-se dando at_s = (inicio da cena) - lead. Um L-cut =
-- at_s tal que o som passa o fim da cena.
function ops.place_audio(a)
  local t = tl()
  local S = t:GetStartFrame()
  local fps = a.fps or 24
  local c = find_clip_anywhere(a.clip_name)
  assert(c, "clip nao encontrado: " .. tostring(a.clip_name))
  assert(a.at_s ~= nil, "place_audio: falta at_s")
  local rf = S + math.floor(a.at_s * fps)

  -- estimar duracao para o teste de ocupacao
  local dur_guess
  if a.src_in and a.src_out then dur_guess = math.max(a.src_out - a.src_in, 1)
  else
    local d = c:GetClipProperty("Frames")
    d = (type(d) == "table" and tonumber(d.Frames)) or tonumber(d) or 240
    dur_guess = math.floor(d * 0.9)
  end

  local function track_free(ai)
    for _, it in ipairs(t:GetItemListInTrack("audio", ai) or {}) do
      local s, e = it:GetStart(), it:GetEnd()
      if not (rf + dur_guess <= s or rf >= e) then return false end
    end
    return true
  end

  local at = a.track
  local created = false
  if at then
    assert(track_free(at), "pista A" .. at .. " ocupada na zona pedida")
  else
    for ai = 1, t:GetTrackCount("audio") do
      if track_free(ai) then at = ai; break end
    end
    if not at then
      if a.allow_new_track == false then error("sem pista de audio livre") end
      t:AddTrack("audio", "stereo")
      at = t:GetTrackCount("audio")
      created = true
    end
  end

  local info = { mediaPoolItem = c, recordFrame = rf, trackIndex = at, mediaType = 2 }
  if a.src_in  then info.startFrame = a.src_in  end
  if a.src_out then info.endFrame   = a.src_out end
  local placed = mp():AppendToTimeline({ info })

  local landed
  for _, it in ipairs(t:GetItemListInTrack("audio", at) or {}) do
    if it:GetName() == c:GetName() and math.abs(it:GetStart() - rf) <= 3 then landed = it end
  end
  return {
    ok = (type(placed) == "table" and #placed > 0) or placed == true,
    clip = c:GetName(), track = at, created_track = created,
    start_s = landed and (landed:GetStart() - S) / fps or nil,
    end_s = landed and (landed:GetEnd() - S) / fps or nil,
  }
end

-- MONTAGEM: apagar da timeline atual todos os clips cujo nome contem
-- `name_substr` (video e/ou audio). Para limpar caudas / overlays de um
-- reorder. args: name_substr (req), video (default true), audio (default true).
function ops.strip_by_name(a)
  local t = tl()
  local s = tostring(a.name_substr):lower()
  local kill = {}
  if a.video ~= false then
    for vi = 1, t:GetTrackCount("video") do
      for _, it in ipairs(t:GetItemListInTrack("video", vi) or {}) do
        if it:GetName():lower():find(s, 1, true) then kill[#kill + 1] = it end
      end
    end
  end
  if a.audio ~= false then
    for ai = 1, t:GetTrackCount("audio") do
      for _, it in ipairs(t:GetItemListInTrack("audio", ai) or {}) do
        if it:GetName():lower():find(s, 1, true) then kill[#kill + 1] = it end
      end
    end
  end
  local ok = #kill > 0 and t:DeleteClips(kill, false) or true
  return { removed = #kill, ok = ok }
end

-- power escape hatch -------------------------------------------------
function ops.eval(a)
  local loader = load or loadstring
  local fn, err = loader(a.code); if not fn then error("compile: " .. tostring(err)) end
  return fn()
end

----------------------------------------------------------------------
-- Loop
----------------------------------------------------------------------
local function read_file(p) local f = io.open(p, "r"); if not f then return nil end
  local s = f:read("*a"); f:close(); return s end
local function write_file(p, s) local f = io.open(p, "w"); f:write(s); f:close() end

-- Singleton: claim ownership. Any older instance will see a different token and
-- retire itself, so starting a new bridge cleanly supersedes a stale one and
-- there is never more than one handler racing on req.txt.
local OWNER = DIR .. "/owner." .. PROTO
local TOKEN = tostring(os.time()) .. "-" .. tostring({}):gsub("table: ", "")
local CRASH_LOG = DIR .. "/crash.log"
write_file(OWNER, TOKEN)

-- bmd.wait only exists in some script contexts (e.g. Fusion Comp Console).
-- When run from Workspace > Scripts, `bmd` itself may be nil, which used to
-- crash the loop silently on iteration 1 with no console to see why. Fall
-- back to a plain OS sleep in that case.
local function safe_wait(s)
  if bmd and bmd.wait then bmd.wait(s)
  else os.execute("sleep " .. tostring(s)) end
end

local function run_loop()
  local diag = {}
  diag[#diag+1] = "[bridge] UP. dir=" .. DIR .. " resolve_type=" .. type(resolve)
  local pok, pname = pcall(function() return resolve:GetProductName() end)
  diag[#diag+1] = "[bridge] product=" .. (pok and tostring(pname) or ("<unavailable: " .. tostring(pname) .. ">"))
  diag[#diag+1] = "[bridge] ops registered=" .. (function() local n = 0; for _ in pairs(ops) do n = n + 1 end; return n end)()
  diag[#diag+1] = "[bridge] owner token=" .. TOKEN
  write_file(DIR .. "/diag.log", table.concat(diag, "\n") .. "\n")
  for _, line in ipairs(diag) do print(line) end
  local handled = 0
  for i = 1, math.floor(MAX_SECONDS / POLL) do
    if read_file(STOP) then os.remove(STOP); print("[bridge] STOP."); break end
    if (read_file(OWNER) or TOKEN) ~= TOKEN then
      print("[bridge] superseded by a newer instance, exiting."); break
    end
    local raw = read_file(REQ)
    if raw then
      os.remove(REQ)
      local loader = load or loadstring
      local resp
      local fn, lerr = loader(raw)
      if not fn then
        resp = { ok = false, error = "request parse error: " .. tostring(lerr) }
      else
        local pok, req = pcall(fn)
        if not pok or type(req) ~= "table" then
          resp = { ok = false, error = "request eval error: " .. tostring(req) }
        else
          local h = ops[req.op]
          if not h then
            resp = { id = req.id, ok = false, error = "unknown op: " .. tostring(req.op) }
          else
            local ok2, result = pcall(h, req.args or {})
            resp = ok2 and { id = req.id, ok = true, result = result }
                        or  { id = req.id, ok = false, error = tostring(result) }
          end
        end
      end
      write_file(RES, json_encode(resp))
      handled = handled + 1
      print("[bridge] #" .. handled .. " ok=" .. tostring(resp.ok))
    end
    if i % 1200 == 0 then print("[bridge] alive " .. math.floor(i * POLL) .. "s, handled=" .. handled) end
    safe_wait(POLL)
  end
  print("[bridge] DONE. handled=" .. handled)
end

local ok, err = pcall(run_loop)
if not ok then
  write_file(CRASH_LOG, "[bridge] CRASHED: " .. tostring(err) .. "\n")
  print("[bridge] CRASHED: " .. tostring(err))
end
