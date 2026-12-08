"""timeline_xml.py -- ROTA 3 da ESTRATEGIA_TIMELINE.md.

Edicao ESTRUTURAL da timeline por round-trip FCPXML, para tudo o que a API
ao vivo do Resolve 16.2.8 recusa (aparar/slip clips ja colocados, ripple,
apagar a meio, REORDENAR blocos, mudar transform estatico).

Fluxo:
  1. Nuno exporta: File > Export > Export AAF, XML... > FCPXML 1.9
     (o Resolve acrescenta " (Resolve)" ao nome).
  2. Este modulo le, edita, escreve um FCPXML novo.
  3. bridge_client.BridgeClient().call("import_timeline", file_path=...)
     traz uma timeline NOVA ao lado da original (nao lhe toca).

MODELO REAL (Resolve 16.2.8, FCPXML 1.9) -- estilo Final Cut X, com LANES:
  - <sequence format="rX" tcStart="3600/1s" duration=<total>>
      rX (<format frameDuration>) da o fps da timeline.
  - <spine>: a STORYLINE PRINCIPAL (= a pista V1), uma lista ordenada de
      <clip> / <asset-clip> / <transition> / <gap>.
  - Tudo o que esta noutra pista (V2, V3, audios) e' um FILHO ANINHADO
      dentro do clip da storyline que atravessa, com atributo lane
      (lane 1,2.. = video acima; lane 6,7,8.. = audio). O offset do filho
      e' no espaco de coordenadas do `start` do PAI -- por isso, ao mover
      um clip da storyline, mudamos so o seu `offset` (posicao) e NAO o
      `start`, e os filhos (titulos, som, split edits J/L) acompanham
      sozinhos, com a sincronia intacta.
  - <transition>: encostada a um corte (offset = corte - duracao/2). NAO
      ocupa tempo proprio na storyline.
  - <gap>: espaco vazio na storyline (ocupa tempo).
  - tempos racionais "N/Ds" (segundos).

BAIXAS conhecidas do round-trip (ver WORKFLOW_MONTAGEM.md):
  - comps Fusion nao exportam -> reaplicar com apply_fusion_zoom depois.
  - Additive Dissolve -> Cross Dissolve; transicoes "efeito desconhecido"
    caem.
  - adjust-transform (reenquadramentos do Inspector) SOBREVIVEM.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from fractions import Fraction

# ref-clip = compound/timeline aninhada referenciada na storyline (o Resolge
# exporta clips compostos e alguns clips graded assim). Ocupa tempo e move-se
# como um clip normal.
_TIME_KINDS = ("clip", "asset-clip", "ref-clip", "gap")   # ocupam tempo na storyline
_CLIP_KINDS = ("clip", "asset-clip", "ref-clip")


def _rat(s: str) -> Fraction:
    s = (s or "").strip().rstrip("s")
    if not s:
        return Fraction(0)
    if "/" in s:
        n, d = s.split("/")
        return Fraction(int(n), int(d))
    return Fraction(s)


def _fmt(f: Fraction) -> str:
    f = Fraction(f).limit_denominator(240000)
    return f"{f.numerator}s" if f.denominator == 1 else f"{f.numerator}/{f.denominator}s"


@dataclass
class Block:
    """Um elemento da storyline principal (spine child)."""
    el: ET.Element
    idx: int                 # posicao no spine (todos os filhos, 0..N-1)
    kind: str                # clip | asset-clip | transition | gap
    name: str
    offset: Fraction         # posicao na timeline (s, absoluto -- inclui tcStart)
    duration: Fraction
    start: Fraction           # ponto de entrada na fonte (clips)
    enabled: bool
    connected: list           # [(lane, name, kind)] dos filhos aninhados

    @property
    def is_clip(self) -> bool:
        return self.kind in _CLIP_KINDS

    @property
    def occupies_time(self) -> bool:
        return self.kind in _TIME_KINDS

    @property
    def end(self) -> Fraction:
        return self.offset + self.duration


class TimelineXML:
    def __init__(self, path: str):
        self.path = path
        self.tree = ET.parse(path)
        self.root = self.tree.getroot()
        self.seq = self.root.find(".//sequence")
        if self.seq is None:
            raise ValueError("FCPXML sem <sequence>")
        self.spine = self.seq.find("spine")
        self.tc_start = _rat(self.seq.get("tcStart", "0s"))
        fmt_id = self.seq.get("format")
        self.fps = Fraction(24)
        for fmt in self.root.findall(".//format"):
            if fmt.get("id") == fmt_id and _rat(fmt.get("frameDuration", "1/24s")):
                self.fps = 1 / _rat(fmt.get("frameDuration"))
        self._reload()

    # ---- leitura ----------------------------------------------------------
    def _reload(self):
        self.blocks: list[Block] = []
        for i, el in enumerate(list(self.spine)):
            conn = []
            for ch in el:
                if ch.get("lane"):
                    conn.append((int(ch.get("lane")), ch.get("name", ch.tag), ch.tag))
            self.blocks.append(Block(
                el=el, idx=i, kind=el.tag, name=el.get("name", el.tag),
                offset=_rat(el.get("offset", "0s")),
                duration=_rat(el.get("duration", "0s")),
                start=_rat(el.get("start", "0s")),
                enabled=el.get("enabled", "1") == "1",
                connected=conn,
            ))

    @property
    def clips(self) -> list[Block]:
        return [b for b in self.blocks if b.is_clip]

    def summary(self, connected: bool = True) -> str:
        out = [f"fps={self.fps}  tcStart={float(self.tc_start):.2f}s  "
               f"blocos={len(self.blocks)}  (clips={len(self.clips)})"]
        for b in self.blocks:
            rel = float(b.offset - self.tc_start)
            if b.kind == "transition":
                out.append(f"  [{b.idx:2}] ~~ TRANSITION {b.name:24} @ {rel:8.2f}s  "
                           f"dur {float(b.duration):.2f}s")
            elif b.kind == "gap":
                out.append(f"  [{b.idx:2}] -- gap {'':24} @ {rel:8.2f}s  "
                           f"dur {float(b.duration):.2f}s")
            else:
                sc = ""
                at = b.el.find("adjust-transform")
                if at is not None and at.get("scale", "1 1").split()[0] not in ("1", "1.0"):
                    sc = f"  [scale {at.get('scale').split()[0]}]"
                dis = "" if b.enabled else "  [OFF]"
                out.append(f"  [{b.idx:2}] {b.name[:38]:38} @ {rel:8.2f}s  "
                           f"dur {float(b.duration):6.2f}s{sc}{dis}")
                if connected:
                    for lane, nm, _k in b.connected:
                        out.append(f"          L{lane}: {nm[:44]}")
        return "\n".join(out)

    # ---- recomputo de offsets ------------------------------------------
    def _recompute(self):
        """Reescreve o offset de cada bloco da storyline pela ordem atual.
        clip/asset-clip/gap ocupam tempo; transition encosta ao corte
        (offset = corte - dur/2). Os filhos conectados NAO se tocam --
        o offset deles e' relativo ao `start` do pai, que nao muda."""
        cursor = self.tc_start
        children = list(self.spine)
        for j, el in enumerate(children):
            if el.tag in _TIME_KINDS:
                el.set("offset", _fmt(cursor))
                cursor += _rat(el.get("duration", "0s"))
            elif el.tag == "transition":
                d = _rat(el.get("duration", "0s"))
                el.set("offset", _fmt(cursor - d / 2))
        self.seq.set("duration", _fmt(cursor - self.tc_start))
        self._reload()

    def _frames(self, n: int) -> Fraction:
        return Fraction(n) / self.fps

    # ---- REORDENAR blocos --------------------------------------------------
    def move_range(self, first_idx: int, last_idx: int, before_idx: int):
        """Tira os spine children [first_idx..last_idx] (inclusive) e volta a
        inseri-los imediatamente ANTES de before_idx (indices na ordem
        ATUAL). before_idx = len(blocos) para por no fim. Os filhos
        conectados de cada bloco vao junto. Recalcula todos os offsets.

        Nota: transicoes nas pontas do intervalo que fiquem entre dois
        clips que nunca foram vizinhos ficam orfas -- o Resolve avisa e
        degrada para cross dissolve / descarta ao importar. Escolher o
        intervalo pelos numeros do summary() para incluir/excluir as
        transicoes de proposito.
        """
        children = list(self.spine)
        n = len(children)
        assert 0 <= first_idx <= last_idx < n, "intervalo fora dos limites"
        assert not (first_idx <= before_idx <= last_idx + 1), \
            "before_idx cai dentro (ou logo a seguir) do intervalo a mover"
        moving = children[first_idx:last_idx + 1]
        rest = children[:first_idx] + children[last_idx + 1:]
        # before_idx refere-se a indexacao original: encontrar o elemento
        # alvo e a sua nova posicao em `rest`
        if before_idx >= n:
            insert_at = len(rest)
        else:
            target = children[before_idx]
            insert_at = rest.index(target) if target in rest else len(rest)
        new_order = rest[:insert_at] + moving + rest[insert_at:]
        for el in list(self.spine):
            self.spine.remove(el)
        for el in new_order:
            self.spine.append(el)
        self._recompute()

    def move_block(self, idx: int, before_idx: int):
        """Atalho: mover um so bloco."""
        self.move_range(idx, idx, before_idx)

    def reorder(self, ranges):
        """Reconstroi a storyline pela ordem dada. `ranges` = lista de
        (first, last) inclusive, em indices da ORDEM ATUAL. Blocos nao
        listados sao DESCARTADOS (util para largar transicoes de costura e
        gaps). Recalcula todos os offsets; os filhos conectados acompanham."""
        children = list(self.spine)
        new_order = []
        for a, b in ranges:
            new_order.extend(children[a:b + 1])
        for el in children:
            self.spine.remove(el)
        for el in new_order:
            self.spine.append(el)
        self._recompute()

    def delete_range(self, first_idx: int, last_idx: int):
        children = list(self.spine)
        for el in children[first_idx:last_idx + 1]:
            self.spine.remove(el)
        self._recompute()

    # ---- edicoes finas num clip (ripple por ordem no spine) -----------
    def _shift_from(self, spine_pos: int, delta: Fraction):
        for x in list(self.spine)[spine_pos:]:
            if x.tag in ("clip", "asset-clip", "ref-clip", "transition", "gap"):
                x.set("offset", _fmt(_rat(x.get("offset", "0s")) + delta))
        self.seq.set("duration", _fmt(_rat(self.seq.get("duration", "0s")) + delta))

    def _pos(self, el):
        for i, x in enumerate(list(self.spine)):
            if x is el:
                return i
        raise ValueError("elemento fora do spine")

    def trim_head(self, clip_index: int, frames: int):
        c = self.clips[clip_index]; dt = self._frames(frames)
        c.el.set("start", _fmt(c.start + dt))
        c.el.set("duration", _fmt(c.duration - dt))
        self._shift_from(self._pos(c.el) + 1, -dt); self._reload()

    def trim_tail(self, clip_index: int, frames: int):
        c = self.clips[clip_index]; dt = self._frames(frames)
        c.el.set("duration", _fmt(c.duration - dt))
        self._shift_from(self._pos(c.el) + 1, -dt); self._reload()

    def set_duration(self, clip_index: int, frames: int):
        c = self.clips[clip_index]; new_d = self._frames(frames)
        c.el.set("duration", _fmt(new_d))
        self._shift_from(self._pos(c.el) + 1, new_d - c.duration); self._reload()

    def set_transform(self, clip_index: int, scale=None, position=None, anchor=None):
        c = self.clips[clip_index]
        at = c.el.find("adjust-transform")
        if at is None:
            at = ET.Element("adjust-transform"); c.el.insert(0, at)
        if scale is not None:
            at.set("scale", f"{scale} {scale}")
        if position is not None:
            at.set("position", f"{position[0]} {position[1]}")
        if anchor is not None:
            at.set("anchor", f"{anchor[0]} {anchor[1]}")

    def drop_connected(self, name_substr: str, only_blocks=None) -> int:
        """Remove filhos conectados (lane) cujo nome contem `name_substr`
        (case-insensitive). `only_blocks` = lista de indices de bloco (na
        ordem ATUAL) a limpar; None = todos. Devolve quantos tirou."""
        s = name_substr.lower()
        n = 0
        for i, blk in enumerate(list(self.spine)):
            if only_blocks is not None and i not in only_blocks:
                continue
            for ch in list(blk):
                if ch.get("lane") and s in ch.get("name", "").lower():
                    blk.remove(ch); n += 1
        self._reload()
        return n

    def rename(self, new_name: str):
        for tag in ("event", "project"):
            e = self.root.find(f".//{tag}")
            if e is not None:
                e.set("name", new_name)

    def save(self, path: str):
        ET.indent(self.tree, space="    ")
        body = ET.tostring(self.root, encoding="unicode")
        with open(path, "w", encoding="UTF-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n')
            f.write(body)
            if not body.endswith("\n"):
                f.write("\n")
        return path


if __name__ == "__main__":
    import sys
    print(TimelineXML(sys.argv[1]).summary())
