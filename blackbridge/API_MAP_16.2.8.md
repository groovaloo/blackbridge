# Mapa de métodos reais — DaVinci Resolve 16.2.8 Free (testado 08/08/2026)
Gerado por sondagem em massa (uma única chamada Lua, sem executar nada, só
verificando `obj.Metodo ~= nil`) contra os objetos vivos do Resolve real do
Nuno. Candidatos extraídos de `docs_original/reference/resolve_scripting_api.txt`
(doc oficial, mas de versão mais recente — por isso muita coisa aqui dá `false`,
isso é esperado, não é erro).

**Regra: consultar esta tabela ANTES de tentar um método novo. Só testar ao
vivo o que aqui não está listado.**

## Resolve

**Resumo: 111/233 métodos candidatos existem nesta versão.**
| método | existe |
|---|---|
| `DeleteLayoutPreset` | ❌ |
| `DisableBackgroundTasksForCurrentResolveSession` | ❌ |
| `ExportBurnInPreset` | ❌ |
| `ExportLayoutPreset` | ❌ |
| `ExportRenderPreset` | ❌ |
| `Fusion` | ✅ |
| `GetCurrentPage` | ❌ |
| `GetFairlightPresets` | ❌ |
| `GetKeyframeMode` | ❌ |
| `GetMediaStorage` | ✅ |
| `GetProductName` | ❌ |
| `GetProjectManager` | ✅ |
| `GetVersion` | ❌ |
| `GetVersionString` | ❌ |
| `ImportBurnInPreset` | ❌ |
| `ImportLayoutPreset` | ❌ |
| `ImportRenderPreset` | ❌ |
| `LoadLayoutPreset` | ❌ |
| `OpenPage` | ✅ |
| `Quit` | ❌ |
| `SaveLayoutPreset` | ❌ |
| `SetKeyframeMode` | ❌ |
| `UpdateLayoutPreset` | ❌ |

## Project
| método | existe |
|---|---|
| `AddColorGroup` | ❌ |
| `AddRenderJob` | ✅ |
| `ApplyFairlightPresetToCurrentTimeline` | ❌ |
| `DeleteAllRenderJobs` | ✅ |
| `DeleteColorGroup` | ❌ |
| `DeleteRenderJob` | ❌ |
| `DeleteRenderPreset` | ❌ |
| `ExportCurrentFrameAsStill` | ❌ |
| `GenerateSpeech` | ❌ |
| `GetColorGroupsList` | ❌ |
| `GetCurrentRenderFormatAndCodec` | ✅ |
| `GetCurrentRenderMode` | ❌ |
| `GetCurrentTimeline` | ✅ |
| `GetGallery` | ❌ |
| `GetMediaPool` | ✅ |
| `GetName` | ✅ |
| `GetPresetList` | ✅ |
| `GetQuickExportRenderPresets` | ❌ |
| `GetRenderCodecs` | ✅ |
| `GetRenderFormats` | ✅ |
| `GetRenderJobList` | ✅ |
| `GetRenderJobStatus` | ✅ |
| `GetRenderPresetList` | ✅ |
| `GetRenderResolutions` | ❌ |
| `GetSetting` | ✅ |
| `GetTimelineByIndex` | ✅ |
| `GetTimelineCount` | ✅ |
| `GetUniqueId` | ❌ |
| `InsertAudioToCurrentTrackAtPlayhead` | ❌ |
| `IsRenderingInProgress` | ✅ |
| `LoadBurnInPreset` | ❌ |
| `LoadRenderPreset` | ✅ |
| `RefreshLUTList` | ❌ |
| `RenderWithQuickExport` | ❌ |
| `ResetIntellisearchAnalysis` | ❌ |
| `SaveAsNewRenderPreset` | ✅ |
| `SetCurrentRenderFormatAndCodec` | ✅ |
| `SetCurrentRenderMode` | ❌ |
| `SetCurrentTimeline` | ✅ |
| `SetName` | ✅ |
| `SetPreset` | ✅ |
| `SetRenderSettings` | ✅ |
| `SetSetting` | ✅ |
| `StartRendering` | ✅ |
| `StopRendering` | ✅ |

## MediaPool
| método | existe |
|---|---|
| `AddSubFolder` | ✅ |
| `AppendToTimeline` | ✅ (mas com bug: se `recordFrame` cair em cima de conteúdo já existente, não faz nada e não avisa — corrigido só na 20.0.1. Ver DESCOBERTAS_16.2.8.md) |
| `AutoSyncAudio` | ❌ |
| `CreateEmptyTimeline` | ✅ |
| `CreateStereoClip` | ❌ |
| `CreateTimelineFromClips` | ✅ |
| `DeleteClipMattes` | ❌ |
| `DeleteClips` | ✅ |
| `DeleteFolders` | ✅ |
| `DeleteTimelines` | ❌ |
| `ExportMetadata` | ❌ |
| `GetClipMatteList` | ❌ |
| `GetCurrentFolder` | ✅ |
| `GetRootFolder` | ✅ |
| `GetSelectedClips` | ❌ |
| `GetTimelineMatteList` | ❌ |
| `GetUniqueId` | ❌ |
| `ImportFolderFromFile` | ❌ |
| `ImportMedia` | ❌ (usar `resolve:GetMediaStorage():AddItemListToMediaPool(paths)` em vez disso — é assim que o `import_media` da ponte já funciona) |
| `ImportTimelineFromFile` | ✅ |
| `MoveClips` | ✅ |
| `MoveFolders` | ✅ |
| `RefreshFolders` | ❌ |
| `RelinkClips` | ❌ |
| `SetCurrentFolder` | ✅ |
| `SetSelectedClip` | ❌ |
| `UnlinkClips` | ❌ |

## Timeline
| método | existe |
|---|---|
| `AddMarker` | ✅ |
| `AddTrack` | ✅ |
| `AnalyzeDolbyVision` | ❌ |
| `ClearMarkInOut` | ❌ |
| `ConvertTimelineToStereo` | ❌ |
| `CreateCompoundClip` | ❌ |
| `CreateFusionClip` | ❌ |
| `CreateSubtitlesFromAudio` | ❌ |
| `DeleteClips` | ✅ |
| `DeleteMarkerAtFrame` | ✅ |
| `DeleteMarkerByCustomData` | ❌ |
| `DeleteMarkersByColor` | ✅ |
| `DeleteTrack` | ✅ |
| `DetectSceneCuts` | ❌ |
| `DuplicateTimeline` | ❌ (não há backup de timeline por API nesta versão) |
| `Export` | ❌ |
| `GetCurrentClipThumbnailImage` | ✅ |
| `GetCurrentTimecode` | ✅ |
| `GetCurrentVideoItem` | ✅ |
| `GetEndFrame` | ✅ |
| `GetIsTrackEnabled` | ✅ |
| `GetIsTrackLocked` | ✅ |
| `GetItemListInTrack` | ✅ |
| `GetMarkInOut` | ❌ |
| `GetMarkerByCustomData` | ❌ |
| `GetMarkerCustomData` | ❌ |
| `GetMarkers` | ✅ |
| `GetMediaPoolItem` | ❌ |
| `GetName` | ✅ |
| `GetNodeGraph` | ❌ |
| `GetSetting` | ❌ |
| `GetStartFrame` | ✅ |
| `GetStartTimecode` | ❌ |
| `GetTrackCount` | ✅ |
| `GetTrackName` | ✅ |
| `GetTrackSubType` | ❌ |
| `GetUniqueId` | ❌ |
| `GetVoiceIsolationState` | ❌ |
| `GrabAllStills` | ❌ |
| `GrabStill` | ❌ |
| `ImportIntoTimeline` | ❌ |
| `InsertFusionCompositionIntoTimeline` | ❌ |
| `InsertFusionGeneratorIntoTimeline` | ❌ |
| `InsertFusionTitleIntoTimeline` | ❌ |
| `InsertGeneratorIntoTimeline` | ❌ (sem playhead controlável — `SetCurrentTimecode` também falta — nem valeria a pena) |
| `InsertOFXGeneratorIntoTimeline` | ❌ |
| `InsertTitleIntoTimeline` | ❌ |
| `SetClipsLinked` | ✅ |
| `SetCurrentTimecode` | ❌ |
| `SetMarkInOut` | ❌ |
| `SetName` | ✅ |
| `SetSetting` | ❌ |
| `SetStartTimecode` | ❌ |
| `SetTrackEnable` | ✅ |
| `SetTrackLock` | ✅ |
| `SetTrackName` | ✅ |
| `SetVoiceIsolationState` | ❌ |
| `UpdateMarkerCustomData` | ❌ |

## TimelineItem
| método | existe |
|---|---|
| `AddFlag` | ✅ |
| `AddFusionComp` | ✅ |
| `AddMarker` | ✅ |
| `AddTake` | ✅ |
| `AddVersion` | ✅ |
| `AssignToColorGroup` | ❌ |
| `ClearClipColor` | ✅ |
| `ClearFlags` | ✅ |
| `CopyGrades` | ✅ |
| `CreateMagicMask` | ❌ |
| `DeleteFusionCompByName` | ✅ |
| `DeleteMarkerAtFrame` | ✅ |
| `DeleteMarkerByCustomData` | ❌ |
| `DeleteMarkersByColor` | ✅ |
| `DeleteTakeByIndex` | ✅ |
| `DeleteVersionByName` | ✅ |
| `ExportFusionComp` | ✅ |
| `ExportLUT` | ❌ |
| `FinalizeTake` | ✅ |
| `GetClipColor` | ✅ |
| `GetClipEnabled` | ✅ |
| `GetColorGroup` | ❌ |
| `GetCurrentVersion` | ❌ |
| `GetDuration` | ✅ |
| `GetEnd` | ✅ |
| `GetFlagList` | ✅ |
| `GetFusionCompByIndex` | ✅ |
| `GetFusionCompByName` | ✅ |
| `GetFusionCompCount` | ✅ |
| `GetFusionCompNameList` | ✅ |
| `GetIsColorOutputCacheEnabled` | ❌ |
| `GetIsFusionOutputCacheEnabled` | ❌ |
| `GetLeftOffset` | ✅ |
| `GetLinkedItems` | ❌ |
| `GetMarkerByCustomData` | ❌ |
| `GetMarkerCustomData` | ❌ |
| `GetMarkers` | ✅ |
| `GetMediaPoolItem` | ✅ |
| `GetName` | ✅ |
| `GetNodeGraph` | ❌ |
| `GetProperty` | ❌ **(sem esta, `set_item_property`/`get_...` da ponte não funcionam nesta versão — ver aviso abaixo)** |
| `GetRightOffset` | ✅ |
| `GetSelectedTakeIndex` | ✅ |
| `GetSourceAudioChannelMapping` | ❌ |
| `GetSourceEndFrame` | ❌ |
| `GetSourceEndTime` | ❌ |
| `GetSourceStartFrame` | ❌ |
| `GetSourceStartTime` | ❌ |
| `GetStart` | ✅ |
| `GetStereoConvergenceValues` | ✅ |
| `GetStereoLeftFloatingWindowParams` | ✅ |
| `GetStereoRightFloatingWindowParams` | ✅ |
| `GetTakeByIndex` | ✅ |
| `GetTakesCount` | ✅ |
| `GetTrackTypeAndIndex` | ❌ |
| `GetUniqueId` | ❌ |
| `GetVersionNameList` | ✅ |
| `GetVoiceIsolationState` | ❌ |
| `ImportFusionComp` | ✅ |
| `LoadBurnInPreset` | ❌ |
| `LoadFusionCompByName` | ✅ |
| `LoadVersionByName` | ✅ |
| `RegenerateMagicMask` | ❌ |
| `RemoveFromColorGroup` | ❌ |
| `RenameFusionCompByName` | ✅ |
| `RenameVersionByName` | ✅ |
| `ResetAllNodeColors` | ❌ |
| `SelectTakeByIndex` | ✅ |
| `SetCDL` | ✅ |
| `SetClipColor` | ✅ |
| `SetClipEnabled` | ✅ |
| `SetColorOutputCache` | ❌ |
| `SetFusionOutputCache` | ❌ |
| `SetName` | ❌ |
| `SetProperty` | ❌ **(sem isto: nada de Pan/Tilt/Zoom/Opacity/CompositeMode por API. Sem fade programático — Opacity é uma propriedade de SetProperty. Fade tem de ser feito à mão na UI nesta versão.)** |
| `SetVoiceIsolationState` | ❌ |
| `SmartReframe` | ❌ |
| `Stabilize` | ❌ |
| `UpdateMarkerCustomData` | ❌ |
| `UpdateSidecar` | ❌ |

## Consequências diretas para a ponte (`resolve_bridge.lua`)

- `ops.set_item_property` / `ops.get_current_video_item` (que dependem de
  `TimelineItem:SetProperty`/`GetProperty`) **vão falhar sempre** nesta
  versão. Não vale a pena chamá-los — nem por engano, nem "só para
  confirmar". Se for preciso mudar Pan/Tilt/Zoom/Opacity, é à mão na UI.
- `ops.insert_generator`/`insert_title`/`insert_fusion_*` **vão falhar
  sempre** (dependem de `InsertGeneratorIntoTimeline` etc., que não
  existem). Para pôr um clip novo na timeline, o único caminho que
  funciona é `MediaPool.AppendToTimeline` (via `place_clip`/
  `append_clip_range`), com a ressalva do bug de sobreposição.
- `ops.duplicate_timeline`/`delete_timeline` **vão falhar sempre**. Não há
  backup de timeline nem limpeza de timelines de teste por API — fazer à
  mão na UI se for preciso.
- Timelines de teste descartáveis continuam a ser o único jeito seguro de
  testar edições question antes de tocar na timeline real (`create_timeline`
  funciona, `delete_timeline` não — ficam por apagar à mão).
