"""montage_build.py -- monta uma timeline a partir de um SPEC declarativo.

O objetivo (pedido do Nuno): a ferramenta monta o filme sozinha a partir
de uma descricao, nao por resolve_eval a` mao. Edita-se o spec, corre-se
isto, e a timeline sai igual todas as vezes.

Fluxo:
  1. Le o FCPXML de referencia (export da Cut 2) com timeline_xml.TimelineXML.
  2. reorder() para a ordem das cenas do spec (descarta o resto).
  3. drop_connected() para cada regra de limpeza.
  4. save + import_timeline (via bridge) -> timeline nova, aberta.
  5. Para cada som do spec: resolve o "anchor" para um segundo da timeline
     e chama a op `place_audio` (J-cut / L-cut / camada).

SPEC (JSON):
{
  "source_fcpxml": "/caminho/Cut 2 (Resolve).fcpxml",
  "out_name": "MONTAGEM",
  "fps": 24,
  "scenes": [
    {"name": "1_lagoa",        "blocks": [[0, 1]]},
    {"name": "2_boca_grito",   "blocks": [[3, 3]]},
    {"name": "3_quarto",       "blocks": [[10, 10]]},
    {"name": "4_perseguicao",  "blocks": [[16, 17]]},
    {"name": "5_creditos",     "blocks": [[4, 4]]}
  ],
  "drop_connected": ["motorbike", "IMG_0374", "2026-08-28", "sonho1"],
  "sounds": [
    {"clip": "electricity_reversed.wav",
     "anchor": "clip:hotel_assassino_decelerate_freeze", "lead": 4.6},
    {"clip": "445294__luzanne0__female-breathing-variation.wav",
     "anchor": "clip:selecao_greenhill_22_08_render", "lead": 1.0},
    {"clip": "motorbike_hornet_600_onboard.wav",
     "anchor": "clip:15_estrada_reta_mirror_graded", "lead": 2.0, "src_out": 1500}
  ]
}

anchor:
  "clip:NAME"  -> at_s = inicio do 1o clip da timeline cujo nome contem NAME, menos `lead`
  "s:NUMERO"   -> at_s = NUMERO segundos, menos `lead`
"""
from __future__ import annotations

import json
import sys

from bridge_client import BridgeClient
from timeline_xml import TimelineXML


def _anchor_seconds(anchor: str, lead: float, tl_map: dict) -> float:
    if anchor.startswith("s:"):
        return float(anchor[2:]) - lead
    if anchor.startswith("clip:"):
        want = anchor[5:].lower()
        best = None
        for tr in tl_map.get("V", []):
            for it in tr.get("items", []):
                if want in it["name"].lower():
                    s = it.get("start_s")
                    if s is not None and (best is None or s < best):
                        best = s
        if best is None:
            raise ValueError(f"anchor nao encontrado na timeline: {anchor}")
        return best - lead
    raise ValueError(f"anchor invalido: {anchor}")


def build(spec_path: str) -> dict:
    spec = json.load(open(spec_path))
    b = BridgeClient()
    assert b.is_alive(), "ponte morta"

    fps = spec.get("fps", 24)

    # nome livre: import_timeline nao consegue reutilizar um nome existente
    existing = set(b.call("eval", timeout=15, code=(
        "local p=resolve:GetProjectManager():GetCurrentProject();local n={};"
        "for i=1,p:GetTimelineCount() do n[#n+1]=p:GetTimelineByIndex(i):GetName() end;return n"
    )) or [])
    base = spec["out_name"]
    out_name = base
    k = 2
    while out_name in existing:
        out_name = f"{base}_{k}"; k += 1

    # 1-3: reorder + limpeza no FCPXML
    t = TimelineXML(spec["source_fcpxml"])
    ranges = [tuple(r) for sc in spec["scenes"] for r in sc["blocks"]]
    t.reorder(ranges)
    dropped = {}
    for name in spec.get("drop_connected", []):
        dropped[name] = t.drop_connected(name)
    t.rename(out_name)
    tmp = spec_path.rsplit("/", 1)[0] + "/_montage_out.fcpxml"
    t.save(tmp)

    # 4: import + abrir (usar o nome REAL devolvido pelo import)
    imp = b.call("import_timeline", file_path=tmp, timeout=60)
    if isinstance(imp, str) and imp:
        out_name = imp
    # o Resolve as vezes so regista a timeline uns instantes depois do import
    import time
    for _ in range(10):
        try:
            b.call("set_current_timeline", name=out_name, timeout=15)
            break
        except Exception:
            time.sleep(1)
    else:
        b.call("set_current_timeline", name=out_name, timeout=15)

    # 5: sons
    tl_map = b.call("read_timeline", fps=fps, timeout=30)
    placed = []
    for snd in spec.get("sounds", []):
        at_s = _anchor_seconds(snd["anchor"], snd.get("lead", 0.0), tl_map)
        # tirar instancias antigas do mesmo som (do FCPXML) antes de repor
        b.call("strip_by_name", name_substr=snd["clip"].split(".")[0], video=False, timeout=20)
        r = b.call("place_audio", clip_name=snd["clip"], at_s=round(at_s, 2),
                   src_in=snd.get("src_in"), src_out=snd.get("src_out"),
                   track=snd.get("track"), fps=fps, timeout=30)
        placed.append({"clip": snd["clip"], "at_s": round(at_s, 2), **(r or {})})

    b.call("set_current_timeline", name=out_name, timeout=15)
    b.call("save_project", timeout=15)
    return {"imported": imp, "scenes": [s["name"] for s in spec["scenes"]],
            "dropped": dropped, "sounds": placed}


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1]), indent=2, ensure_ascii=False))
