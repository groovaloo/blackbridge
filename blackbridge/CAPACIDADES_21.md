# O que o DaVinci Resolve 21 faz por código (e o 16.2.8 não fazia)

Levantamento de 07/09/2026, a partir de `/opt/resolve/Developer/Scripting/README.txt`
(o README de scripting da instalação do 21 no PC Linux). Substitui, na
prática, metade do `DESCOBERTAS_16.2.8.md` — que fica como registo histórico.

**Contexto:** a BlackBridge foi feita para o 16.2.8 Free, onde quase tudo
era contorno. No 21, grande parte já é nativo por API. Isto lista o que
mudou, área a área, e o que fazer a cada ferramenta antiga.

---

## Cor / grading — a mudança maior (é a prioridade do Nuno)

**16.2.8:** só `TimelineItem:SetCDL(slope/offset/power/sat)`, aplicado às
cegas. Os 24 presets de `presets.json` (Mirror/Rerberg, Nykvist, Doyle,
Deakins, Kurosawa, Blade Runner, Amélie, Almendros…) eram aproximações
CDL, "primeira reação para refinar", nunca um match a sério. Sem nós, sem
versões, sem gallery, sem color management por API.

**21 — API nova:**
- `TimelineItem:GetNodeGraph(layerIdx)` → objeto **`Graph`** com:
  `GetNumNodes`, `GetNodeLabel`, `GetToolsInNode`, `SetNodeEnabled`,
  `SetLUT(nodeIndex, lutPath)` / `GetLUT`, `ResetAllGrades`,
  **`ApplyGradeFromDRX(path, gradeMode)`**, `ApplyArriCdlLut`.
- Multi-camada de nós: `layerIdx` até `project.GetSetting("nodeStackLayers")`.
- **Color versions por clip:** `AddVersion`, `LoadVersionByName`,
  `GetVersionNameList`, `RenameVersionByName` — um clip pode carregar
  "Mirror", "Blade Runner" e "Amélie" ao mesmo tempo e trocar entre elas.
- **Color groups:** `AssignToColorGroup`, `GetPreClipNodeGraph` /
  `GetPostClipNodeGraph` — grading de grupo (todas as cenas do hotel juntas).
- **Gallery / PowerGrades:** `CreateGalleryPowerGradeAlbum`, `GetStills`,
  `ImportStills`, `ExportStills([...], folder, prefix, "drx")`,
  `Timeline:GrabStill()` / `GrabAllStills(1|2)`.
- `TimelineItem:ExportLUT(exportType, path)` — cozer o grade de um clip num LUT.
- `TimelineItem:CopyGrades([tgtItems])` — propagar um grade a vários clips.
- `SetCDL` continua a existir (compatível).

**O que fazer:** os 24 "looks" de realizador renascem como **24 PowerGrades
`.drx`** (ou LUTs 3D), guardados num PowerGrade album, aplicados por
`ApplyGradeFromDRX`. Grading por nós a sério, não CDL cega. A normalização
do input (HLG→SDR, `hlg_to_sdr_normalize.py`) deixa de ser hack: usa-se o
color management do 21 (`SetSetting` de color science / timeline color space).
`suggest_preset.py` (linguagem natural → nome de look) fica — é a camada
que interessa.

---

## Timeline

**16.2.8 não tinha:** `DuplicateTimeline`, inserir a meio, mover playhead,
ripple, compound por API, `Timeline:Export`. Daí `timeline_xml.py`
(round-trip FCPXML), `place_on_ghost_track`, edição de `.comp` em disco.

**21 tem:** `DuplicateTimeline(name)`, `CreateCompoundClip([items],{info})`,
`CreateFusionClip([items])`, `Export(file, type, subtype)`,
`ImportIntoTimeline(aaf,{opts})`, `InsertFusionTitleIntoTimeline(name)`,
`InsertFusionCompositionIntoTimeline()`, `GrabStill`/`GrabAllStills`,
markers com `customData` (get/update/delete by customData).

**O que fazer:** `timeline_xml.py`, `place_on_ghost_track`, `.comp` em
disco → **aposentar / reduzir a wrappers finos**. Testar se
`TimelineItem` do 21 já tem trim/slip/slide ao vivo (ver secção TimelineItem
do README).

---

## Media pool

**16.2.8:** sem relink por API; `ImportMedia` intermitente.
**21:** `MediaPool:RelinkClips([items], folder)`, `MediaPoolItem:ReplaceClip`,
`ReplaceClipPreserveSubClip`, `ImportMedia` fiável (devolve os items),
`LinkProxyMedia`/`UnlinkProxyMedia`/`LinkFullResolutionMedia`, `UnlinkClips`,
`ImportFolderFromFile` (.drb), `ImportTimelineFromFile` (AAF/EDL/XML/FCPXML/DRT/OTIO).

**O que fazer:** `blackbridge_relink.py` já usa `RelinkClips` — fica como a
ferramenta boa. `relink_media.py` (reescrita do `Project.db`) fica só como
emergência com o Resolve fechado.

---

## Render

**16.2.8:** `DeleteRenderJob` não existia (fila entupia), `StartRendering`
disparava a fila toda.
**21:** `DeleteRenderJob(id)`, `DeleteAllRenderJobs`, `GetRenderJobStatus(id)`,
`StartRendering([ids], interactive)`, `RenderWithQuickExport(preset,{params})`,
`SetRenderSettings`, `GetRender{Formats,Codecs,Resolutions}`, presets.

**O que fazer:** `check_render_queue.py` → aposentar (a fila agora limpa-se
por API).

---

## O que NÃO mudou — ferramentas custom que ficam 100%

- **Áudio (Fairlight continua sem API nenhuma, nem no 21):**
  `cinematic_audio_cleanup.py`, `audio_presets.py` + json, `dream_reverb.py`,
  `narration_split.py` / `narration_fit.py`, `audio_normalize.py`,
  `preset_clip_audio.py`, `audio_speed_ramp.py`, `sound_library/`.
- **Visão para o LLM:** `frame_sampler.py`, `contact_sheet.py`.
- **Efeitos cozidos em ffmpeg** (escolhas criativas, não contornos de API):
  `jump_scare.py`, `ground_fog.py`, `lens_ghost_flare.py`, `night_flashlight.py`,
  `grain.py` (grão de película).
- **Créditos:** `lost_highway_credits.py`, `lost_highway_logo_card.py`.
- **Presets de cor** `presets.json` — o *conteúdo* (24 looks de DoP) fica;
  muda a *forma de os aplicar* (PowerGrade em vez de CDL).

---

## Ponte v2

- Scripting **externo** continua Studio-only (Free: `scriptapp("Resolve")`
  devolve `None`). Confirmado no 21.
- O **menu Scripts do 21 corre Python direto** e injeta `resolve`
  (provado 07/09/2026 com `blackbridge_relink.py`). É por aqui que a v2 fala
  com o Resolve — sem o hack Lua-por-ficheiro do 16.2.8.
- Pasta de scripts (Linux): `~/.local/share/DaVinciResolve/Fusion/Scripts/`
  com subpastas `Utility` (todas as páginas), `Edit`, `Color`, `Comp`, `Deliver`.
- O fork `src/` (`samuelgursky/davinci-resolve-mcp`) foi feito para o
  19–21 — passa a ser a base real, testar método a método.

## Ainda por confirmar

- `TimelineItem` do 21: trim/slip/slide/retime ao vivo? (ler README linhas 466–564)
- Fusion no 21: o bug de "valores escritos não pegam" (16.2.8) desapareceu?
  Se sim, a técnica de editar `.comp` em disco morre.
- Undo/Redo: continua sem método na API? (não apareceu no levantamento) —
  no Linux não há AppleScript; alternativa `xdotool` Ctrl+Z.
