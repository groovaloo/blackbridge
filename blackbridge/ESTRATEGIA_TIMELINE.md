# Estratégia — editar a timeline apesar da API 16.2.8 (29/08/2026)

A Fase 0 (ver `DESCOBERTAS_16.2.8.md`) provou que a API ao vivo do Resolve
16.2.8 Free é, na prática:

- **escrita só no fim** (`AppendToTimeline`),
- **efeitos só por clip** (comp Fusion, cor),
- **leitura de tudo**.

Recusa edição estrutural (aparar, ripple, reordenar, inserir a meio) e todo
o painel Transform do Inspector. A estratégia é **contornar essas duas
paredes** com três rotas. Nenhuma precisa de computer-use.

---

## Rota 1 — "Pista fantasma": inserir em posição sem poder inserir  ✅ CONSTRUÍDA (29/08)

Op `place_on_ghost_track` (`resolve_bridge.lua` + tool MCP). Ver
`DESCOBERTAS_16.2.8.md` secção "ROTA 1 construída". `duration` só funciona
com ficheiros de vídeo; para stills o Resolve impõe a duração-padrão.


**Resolve:** pôr títulos, cartões, overlays, planos reenquadrados, stingers
de som num frame exato — em qualquer ponto da timeline, não só no fim.

**Como:** `AppendToTimeline({{mediaPoolItem=X, recordFrame=F, trackIndex=N}})`
funciona **na perfeição numa posição livre** (Fase 0 + nota de 08/08). Uma
pista nova e vazia está 100% livre por definição. Portanto:

1. `add_track("video")` → pista vazia nova por cima.
2. Para cada elemento: gerá-lo como ficheiro de media real (PNG/MOV com
   alfa via ffmpeg, ou as tools de créditos que já existem —
   `lost_highway_credits.py`, `lost_highway_logo_card.py`), importar para o
   Media Pool, `place_clip(record_frame=F, track_index=N)`.
3. Não há colisões: cada elemento cai em espaço vazio. Vários elementos na
   mesma pista fantasma desde que não se sobreponham; senão, uma pista cada.

**Desbloqueia:** toda a família "título/gerador/inserir no playhead" que a
Fase 0 matou — renascida como "renderiza + larga na pista fantasma". O
cartão "IN", o título "UNDERTOW" com glitch, lower-thirds, marcas de
capítulo.

**Limite:** é pista de overlay, compõe *por cima* do que está por baixo.
Título sobre preto → pôr também um slug preto atrás na pista fantasma, ou
aceitar que flutua sobre a imagem.

---

## Rota 2 — "Comp por clip": o Fusion como o Inspector que não temos

**Resolve:** zoom / punch-in / reenquadrar / pan / crop / vinheta num plano
específico — o painel Transform.

**Como:** `it:AddFusionComp()` + `it:ImportFusionComp(path)` existem os dois
(Fase 0). Um comp Fusion com um nó `Transform` **é** um reenquadramento.
Valores estáticos sobrevivem à importação (confirmado em sessões anteriores).

Para movimento (ex.: o zoom do homem do café), por ordem de preferência:

- **2a — Expressão Fusion, não keyframes. ✅ VALIDADA (Fase 1, 29/08).**
  A falha de 27/08 foi *modificadores de spline* a perder a ligação ao
  reimportar. Uma **expressão** Fusion é uma string simples guardada no
  parâmetro (`Transform1.Size = "1.0 + (time/300)*0.25"`). Não há objeto
  spline, não há ligação externa a perder-se. Confirmado: a expressão
  sobrevive intacta a `AddFusionComp → ExportFusionComp → ImportFusionComp`
  (ver `DESCOBERTAS_16.2.8.md` secção FASE 1). Zoom animado por API,
  100% autónomo, ajustável mudando um número. **É a via principal.**
- **2b — Parâmetros auto-animados (tipo `Seethe`).** 27/08 confirmou que
  `FastNoise.Seethe` anima-se sozinho sem keyframe. Ver se algum nó vizinho
  do Transform tem entrada de "drift" equivalente. Menos provável, barato de
  verificar.
- **2c — "Cozer".** `organic_zoom.py` / `decelerate_to_freeze.py` (já no
  repo) — ffmpeg renderiza o zoom com easing para ficheiro novo, que entra
  por pista fantasma (Rota 1) ou substitui a fonte. Foi o que era o
  `IMG_0464_ease.mov`. Robusto e reproduzível, mas achatado e é ffmpeg
  (último recurso pela regra do projeto).

**Preferência:** tentar 2a → cair para 2c.

---

## Rota 3 — "Round-trip FCPXML": a timeline como ficheiro editável  ✅ CONSTRUÍDA (29/08)

Módulo `timeline_xml.py` (`trim_head`/`trim_tail`/`set_duration`/
`delete_clip`/`set_transform`/`rename` + `save`) + op `import_timeline` da
ponte. Testado end-to-end. Ver `DESCOBERTAS_16.2.8.md` secção "ROTA 3
construída". Único passo manual: o Nuno exporta o FCPXML uma vez por ronda.


**Resolve:** tudo o que é estrutural e a API recusa — aparar/slip/roll de
clips já colocados, ripple, reordenar, apagar a meio, layout preciso de
vários clips, retiming.

**Como:** `MediaPool:ImportTimelineFromFile()` funciona (Fase 0). Exportar
**não** — por isso o único passo manual é o Nuno fazer uma vez
**File ▸ Export ▸ Timeline ▸ FCPXML**. Depois:

1. Python lê o FCPXML (é XML simples; `xml.etree`).
2. BlackBridge ganha um módulo `timeline_xml`: ler a lista de clips com
   in/out/posição exatos, aplicar transformações (deslocar um corte, aparar
   uma cabeça, tirar um clip, reordenar, mudar velocidade), escrever XML
   novo.
3. `import_timeline(novo.xml)` → timeline nova aparece ao lado da original.
   Original intocada (seguro).

**Desbloqueia:** "editar a edição" por completo, sem tocar destrutivamente
na timeline ao vivo.

**Custo:** uma exportação manual por ronda. Aceitável.

**Ângulo extra:** o FCPXML **carrega os valores de Transform/zoom por
clip**. Ou seja, a Rota 3 pode escrever os keyframes de zoom do café
diretamente no XML, sem passar pelo Fusion. Segundo caminho para o mesmo
problema.

---

## Princípio transversal — marcadores como playhead

Não se move o playhead. Mas `add_marker(frame)` funciona e o Nuno já navega
por marcador. Qualquer op que "precise de posição" recebe um número de frame
explícito (calculamo-lo); quando o Nuno precisa de ver onde é, largamos um
marcador colorido lá. O playhead ser fixo deixa de importar.

---

## Ordem de trabalho

1. ~~**Fase 1 — validar a Rota 2a**~~ ✅ FEITO (29/08). Expressão Fusion
   sobrevive ao round-trip. Rota 2a é a via principal para movimento por clip.
2. **Fase 2 (a seguir)** — implementar como op/tool da BlackBridge:
   `apply_fusion_zoom(item, from, to, ease, start_frame, dur)` que constrói
   o comp, mete a expressão, e fica. Confirmar primeiro que a expressão
   **renderiza** movimento (avaliar Transform em frames diferentes).
   Depois refazer o `IMG_0464_ease.mov` por esta via e escrever a receita.
3. **Fase 3** — Rota 1 (pista fantasma) para títulos/inserts, e Rota 3
   (FCPXML, menos autónoma) só quando a montagem pedir edição estrutural.

## Estado de limpeza / pendências

- Comp de teste da Fase 1 no clip `IMG_0464.MOV` (`Homem_Livro_Cafe`):
  neutralizado para passthrough (sem efeito visual), mas o contentor
  "Composition 1" continua no clip. Remover pela UI se incomodar, ou será
  reaproveitado na Fase 2 (é o clip que vai levar o zoom real).
- TODO ponte: `find_clip` recursivo (só procura na raiz do Media Pool).
- `_phase0_probe*.py` / `_phase1_fusion_expr.py` — scripts de teste, manter
  para re-correr; não são tools de produção.
