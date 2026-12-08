"""Fase 1 — a expressao de um Transform Fusion sobrevive ao round-trip
AddFusionComp -> ExportFusionComp -> ImportFusionComp?

Corre no clip IMG_0464.MOV que ja esta na timeline Homem_Livro_Cafe (o Nuno
preparou-a para testes). Reversivel: no fim o comp e removido.
"""
import json, os
from bridge_client import BridgeClient

b = BridgeClient()
assert b.is_alive()

COMP_PATH = os.path.expanduser("~/Downloads/_fase1_zoom.comp")

LUA = r'''
local proj = resolve:GetProjectManager():GetCurrentProject()
local tl   = proj:GetCurrentTimeline()
local out  = { timeline = tl:GetName() }
local it   = tl:GetItemListInTrack("video", 1)[1]
out.item = it:GetName()

-- 1. AddFusionComp
local fcomp = it:AddFusionComp()
out.addfusioncomp_type = type(fcomp)
if not (type(fcomp) == "userdata" or type(fcomp) == "table") then
  out.erro = "AddFusionComp nao devolveu comp: " .. tostring(fcomp); return out
end

-- 2. grafo: MediaIn1 -> Transform1 -> MediaOut1, expressao no Size
local okp, perr = pcall(function()
  fcomp:Lock()
  local mi = fcomp:FindTool("MediaIn1")
  local mo = fcomp:FindTool("MediaOut1")
  out.has_MediaIn1  = mi ~= nil
  out.has_MediaOut1 = mo ~= nil
  local xf = fcomp:AddTool("Transform", -32768, -32768)
  out.addtool_transform = xf ~= nil and xf:GetAttrs("TOOLS_Name") or false
  if xf and mi and mo then
    xf:ConnectInput("Input", mi)
    mo:ConnectInput("Input", xf)
    xf.Size:SetExpression("1.0 + (time/300)*0.25")
    out.size_expr_after_set = tostring(xf.Size:GetExpression())
  end
  fcomp:Unlock()
end)
out.build_ok = okp
if not okp then out.build_err = tostring(perr) end

-- 3. exportar comp
local okx, exp = pcall(function() return it:ExportFusionComp("%%PATH%%", 0) end)
out.export_ok = okx and exp or ("<erro: " .. tostring(exp) .. ">")
return out
'''.replace("%%PATH%%", COMP_PATH)

print("--- passo 1-3: AddFusionComp, expressao, exportar ---")
res = b.call("eval", timeout=45, code=LUA)
print(json.dumps(res, indent=2, ensure_ascii=False))

if os.path.exists(COMP_PATH):
    txt = open(COMP_PATH, errors="replace").read()
    print(f"\n--- .comp exportado ({len(txt)} bytes): linhas relevantes ---")
    for ln in txt.splitlines():
        s = ln.strip()
        if any(k in s for k in ("Expression", "SetExpression", "Transform", "Size")):
            print("  ", s[:170])
else:
    print("\n!! .comp NAO exportado para", COMP_PATH)

LUA2 = r'''
local proj = resolve:GetProjectManager():GetCurrentProject()
local tl = proj:GetCurrentTimeline()
local it = tl:GetItemListInTrack("video", 1)[1]
local out = { item = it:GetName() }
local oki, imp = pcall(function() return it:ImportFusionComp("%%PATH%%") end)
out.import_ok = oki and imp or ("<erro: " .. tostring(imp) .. ">")
local fcomp = it:GetFusionCompByIndex(1)
out.getcomp_type = type(fcomp)
if type(fcomp) == "userdata" or type(fcomp) == "table" then
  out.tool_names = {}
  for _, t in ipairs(fcomp:GetToolList(false) or {}) do
    out.tool_names[#out.tool_names+1] = t:GetAttrs("TOOLS_Name")
  end
  local xf = fcomp:FindTool("Transform1")
  out.has_Transform1 = xf ~= nil
  if xf then
    local oke, expr = pcall(function() return xf.Size:GetExpression() end)
    out.size_expr_after_reimport = oke and tostring(expr) or ("<erro: "..tostring(expr)..">")
    out.size_value = tostring(xf:GetInput("Size"))
  end
end
return out
'''.replace("%%PATH%%", COMP_PATH)

print("\n--- passo 4: re-importar e ler expressao de volta ---")
res2 = b.call("eval", timeout=45, code=LUA2)
print(json.dumps(res2, indent=2, ensure_ascii=False))

# limpeza: remover o comp de teste do clip
LUA3 = r'''
local proj = resolve:GetProjectManager():GetCurrentProject()
local it = proj:GetCurrentTimeline():GetItemListInTrack("video", 1)[1]
local n = it:GetFusionCompCount()
local removed = 0
for i = n, 1, -1 do
  local name = it:GetFusionCompNameList and it:GetFusionCompNameList()[i] or tostring(i)
  if it:DeleteFusionCompByName then it:DeleteFusionCompByName(name); removed = removed + 1 end
end
return { comps_antes = n, removidos = removed, comps_agora = it:GetFusionCompCount() }
'''
print("\n--- passo 5: limpeza (remover comp de teste) ---")
try:
    print(json.dumps(b.call("eval", timeout=20, code=LUA3), indent=2, ensure_ascii=False))
except Exception as e:
    print("limpeza falhou (remover a mao no Fusion se ficar):", e)
