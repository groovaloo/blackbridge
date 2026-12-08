"""Fase 0 — sondagem READ-ONLY das capacidades de timeline do Resolve 16.2.8.

Não escreve nada. Só deteta que métodos existem ao nível do TimelineItem e da
Timeline, e chama os Get* seguros para ver o que devolvem de verdade.
"""
import json
from bridge_client import BridgeClient

b = BridgeClient()
assert b.is_alive(), "bridge morta"

LUA = r"""
local pm = resolve:GetProjectManager()
local proj = pm:GetCurrentProject()
local tl = proj:GetCurrentTimeline()
local out = {}
out.timeline_name = tl:GetName()

-- lista de nomes de metodo a sondar no objeto TimelineItem
local ITEM_METHODS = {
  "GetName","GetDuration","GetStart","GetEnd","GetLeftOffset","GetRightOffset",
  "GetSourceStartFrame","GetSourceEndFrame","GetSourceStartTime","GetSourceEndTime",
  "GetProperty","SetProperty","GetFusionCompCount","GetFusionCompNameList",
  "GetFusionCompByIndex","AddFusionComp","ImportFusionComp","ExportFusionComp",
  "GetNumNodes","GetTakesCount","GetSelectedTakeIndex","AddTake","SelectTakeByIndex",
  "FinalizeTake","GetMediaPoolItem","GetStereoConvergenceValues","GetMarkers",
  "AddMarker","GetClipColor","SetClipColor","AddFlag","GetFlagList","ClearFlags",
  "SetStart","SetEnd","SetLeftOffset","SetRightOffset","SetScale","SetProperty",
  "GetVersionNameList","AddVersion","GetCurrentVersion","DeleteVersionByName",
  "LoadVersionByName","RenameVersionByName","SetCDL","SetLUT","GetLUT",
  "GetNodeLabel","UpdateSidecarFile","CopyGrades","SetClipEnabled","GetClipEnabled",
  "GetIsColorOutputCacheEnabled",
}

local TL_METHODS = {
  "GetName","GetStartFrame","GetEndFrame","GetTrackCount","GetItemListInTrack",
  "GetItemsInTrack","GetCurrentVideoItem","GetCurrentClipThumbnailImage",
  "GetSetting","SetSetting","GetStartTimecode","SetStartTimecode",
  "GetCurrentTimecode","SetCurrentTimecode","CreateCompoundClip","CreateFusionClip",
  "GetMarkInOut","SetMarkInOut","ClearMarkInOut","AddMarker","GetMarkers",
  "InsertGeneratorIntoTimeline","InsertFusionGeneratorIntoTimeline",
  "InsertTitleIntoTimeline","InsertFusionTitleIntoTimeline","InsertClipsToTimeline",
  "SetClipsLinked","AddTrack","DeleteTrack","SetTrackEnable","GetTrackEnable",
  "SetTrackName","GetTrackName","DuplicateTimeline","Export","GetUniqueId",
  "SetTrackLockState","GetTrackLockState","ApplyGradeFromDRX","AnalyzeDolbyVision",
}

local function probe(obj, names)
  local r = {}
  for _, n in ipairs(names) do
    r[n] = type(obj[n])   -- "function" = existe, "nil" = nao existe
  end
  return r
end

out.tl_methods = probe(tl, TL_METHODS)

-- item atual (ou 1o da pista V1)
local it = tl:GetCurrentVideoItem()
if not it then
  local items = tl:GetItemListInTrack("video", 1)
  it = items and items[1]
end
if not it then out.item = "sem item de video"; return out end

out.item_name = it:GetName()
out.item_methods = probe(it, ITEM_METHODS)

-- chamadas Get* seguras
local function try(label, fn)
  local ok, v = pcall(fn)
  out[label] = ok and v or ("<erro: " .. tostring(v) .. ">")
end

try("item_GetProperty_noargs", function() return it:GetProperty() end)
for _, k in ipairs({"ZoomX","ZoomY","ZoomGang","Pan","Tilt","RotationAngle",
                    "AnchorPointX","AnchorPointY","Pitch","Yaw","FlipX","FlipY",
                    "CropLeft","CropRight","CropTop","CropBottom","Opacity",
                    "DynamicZoomEase","MotionEstimation","Scaling",
                    "CompositeMode","Distortion"}) do
  try("prop_" .. k, function() return it:GetProperty(k) end)
end
try("item_GetLeftOffset", function() return it:GetLeftOffset() end)
try("item_GetRightOffset", function() return it:GetRightOffset() end)
try("item_GetSourceStartFrame", function() return it:GetSourceStartFrame() end)
try("item_GetFusionCompCount", function() return it:GetFusionCompCount() end)
try("item_GetTakesCount", function() return it:GetTakesCount() end)
try("item_GetNumNodes", function() return it:GetNumNodes() end)
try("tl_GetStartTimecode", function() return tl:GetStartTimecode() end)
try("tl_GetCurrentTimecode", function() return tl:GetCurrentTimecode() end)
try("tl_GetUniqueId", function() return tl:GetUniqueId() end)
try("tl_GetSetting_all", function() return tl:GetSetting() end)
try("tl_GetSetting_timelineResolutionWidth", function() return tl:GetSetting("timelineResolutionWidth") end)

return out
"""

res = b.call("eval", timeout=30, code=LUA)
print(json.dumps(res, indent=2, ensure_ascii=False))
