"""Fase 0 (parte 2) — dump COMPLETO de metodos + verificar Export e rotas alternativas."""
import json
from bridge_client import BridgeClient

b = BridgeClient()

LUA = r"""
local pm = resolve:GetProjectManager()
local proj = pm:GetCurrentProject()
local mp = proj:GetMediaPool()
local tl = proj:GetCurrentTimeline()
local out = {}

-- dump completo do __index de um objeto (todos os metodos reais)
local function all_methods(obj)
  local mt = getmetatable(obj)
  local names = {}
  if mt and type(mt.__index) == "table" then
    for k, v in pairs(mt.__index) do names[#names+1] = k end
  end
  -- fallback: alguns bindings poem os metodos direto no objeto
  for k, v in pairs(obj) do if type(v) == "function" then names[#names+1] = k end end
  table.sort(names)
  return names
end

local it = tl:GetCurrentVideoItem()
if not it then local its = tl:GetItemListInTrack("video",1); it = its and its[1] end

out.timeline = tl:GetName()
out.item = it and it:GetName() or "<nenhum>"
out.ITEM_all_methods = it and all_methods(it) or {}
out.TL_all_methods = all_methods(tl)
out.PROJECT_all_methods = all_methods(proj)
out.MEDIAPOOL_all_methods = all_methods(mp)

-- Export: existe algalgures?
local function has(o, n) return type(o[n]) == "function" end
out.export_routes = {
  ["timeline.Export"] = has(tl, "Export"),
  ["timeline.ExportCurrentFrameAsStill"] = has(tl, "ExportCurrentFrameAsStill"),
  ["project.ExportCurrentFrameAsStill"] = has(proj, "ExportCurrentFrameAsStill"),
  ["mediapool.ExportMetadata"] = has(mp, "ExportMetadata"),
  ["project.ExportAAF"] = has(proj, "ExportAAF"),
}

return out
"""

res = b.call("eval", timeout=30, code=LUA)
print(json.dumps(res, indent=2, ensure_ascii=False))
