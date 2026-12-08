# Como os profissionais trabalham a timeline no DaVinci Resolve

Pesquisa feita em 29/08/2026 a pedido do Nuno, para comparar com o método
dele (parquear no fim da timeline tudo o que não vai naquele sítio).
Fontes no fim.

---

## 1. Reestruturar a ordem das cenas: uma timeline por cena + timeline-mestra

O padrão profissional para "preciso de mudar a ordem das cenas muitas
vezes":

- Partir o filme em **uma timeline por cena** (ou por bloco), guardadas em
  bins.
- Montar tudo numa **timeline-mestra** onde cada cena entra como uma
  timeline **aninhada** (*nested*) ou colada em sequência.
- Reordenar o filme = arrastar os blocos aninhados na mestra.
- Editar dentro de uma cena reflete-se na mestra automaticamente.
- `botão direito no clip aninhado → Unnest` para reverter ao conteúdo
  solto quando preciso.

É a resposta profissional exatamente ao problema do Nuno. O `Cut One/2/3`
é a mesma ideia mas ao nível de **versões do filme inteiro**, não de cenas.

Trade-off: adotar isto a meio do projeto é uma reorganização grande.

---

## 2. Insert vs Overwrite (a distinção que evita destruir trabalho)

- **Overwrite** (tecla B / arrastar por cima): escreve por cima do que
  está lá, **destrói** o conteúdo por baixo. É o que o Nuno tem usado e
  daí o aviso "colocar sobrepõe, retira o que lá está".
- **Insert** (tecla V / F9): empurra tudo o que está à direita para abrir
  espaço, **nunca destrói**. Se o playhead está a meio de um clip, parte-o.
- **Ripple Overwrite**: overwrite + fecha/estica o buraco conforme o clip
  novo é mais curto/comprido.
- **Ripple Insert**: insert que empurra os clips à direita pela duração do
  clip novo.
- O **Edit Overlay** (arrastar do source para o visor da timeline) dá
  acesso rápido a insert / overwrite / replace / fit-to-fill / place-on-top
  / append-at-end / ripple-overwrite sem decorar atalhos.

---

## 3. Mover cenas e blocos sem gaps nem sobreposições

- **Swap Clips** — `Cmd+Shift+,` e `Cmd+Shift+.` : troca um clip (ou uma
  seleção) de lugar com o vizinho, sem gap e sem sobrepor. "Põe esta cena
  antes daquela" num atalho.
- **Mover a cena inteira como bloco**: marquee ou `Cmd+clique` em todos os
  clips da cena (vídeo + camadas de título + som) → arrastar tudo junto. O
  **Auto Track Selector** e a **Linked Selection** mantêm a sincronia
  entre pistas.
- **Selecionar tudo**: `Cmd+A` seleciona a timeline toda para arrastar em
  bloco.
- **Ripple Delete** — `Shift+Del` : tira um clip/cena e **fecha o buraco**
  de uma vez (vs `Del` normal, que deixa gap).
- Atenção ao **Auto Track Selector** (os cabeçalhos das pistas): decide
  que pistas são afetadas por insert/ripple/swap. Desligar as pistas que
  não se quer mexer.

---

## 4. J-cuts e L-cuts (edições em split — áudio e vídeo cortam em pontos diferentes)

Servem para os cortes ficarem **invisíveis**, sobretudo em diálogo e
mudança de cena.

- **L-cut**: o **vídeo corta primeiro**, o **áudio do clip que sai
  continua** por cima do plano seguinte. O som leva-te para fora da cena.
  (forma de "L")
- **J-cut**: o **áudio do clip que entra começa antes** do vídeo dele —
  ouves a cena seguinte antes de a veres. (forma de "J")

**Como se faz no Resolve** (com os clips já na timeline):

1. Manter áudio e vídeo **ligados**, mas **suspender a Linked Selection**
   (o ícone de corrente na barra da timeline, ou `Shift+Cmd+L`).
2. Arrastar **só a aresta do áudio** ou **só a aresta do vídeo** sobre o
   ponto de corte. Isso desalinha os dois lados sem partir a ligação.
3. Alternativa: **Trim Edit mode** (`T`) e `Alt+arrastar` o ponto de corte
   de vídeo/áudio independentemente.
4. Alternativa profissional: **dynamic trim** com as teclas `J K L` com o
   filme a correr — `V` seleciona o corte, `U` escolhe o lado (clip que
   sai / clip que entra), `J/L` aparam nesse sentido, `K` pausa.

**Precisa de handles** — tal como as transições: o lado que se estende tem
de ter frames de reserva (cabeça/cauda). Se faltar, encurta-se o outro
lado (ver `DESCOBERTAS_16.2.8.md` "Handles").

---

## 5. Reordenar uma cena que JÁ tem muitos J/L-cuts

Regra profissional: **não se reestrutura uma timeline cheia de split
edits.** Reestrutura-se ANTES. Ordem: montar com cortes a direito (pistas
alinhadas na vertical) → acertar a ordem das cenas → **picture lock** → só
depois J/L-cuts, transições, som. Os split edits pregam a imagem; depois
de lá estarem, mover uma cena é um pesadelo. (É a ordem do próprio
`WORKFLOW.md` do projeto: corte → picture lock → … → som.)

Se tem mesmo de se reordenar com os J/L-cuts lá — **compound / nesting**:

1. Selecionar **todos os clips da cena, em todas as pistas**, incluindo as
   caudas de áudio penduradas (os L-cuts). Botão direito → **New Compound
   Clip**. A cena inteira passa a ser **um clip só**, com os split edits
   preservados lá dentro.
2. Fazer o mesmo aos outros blocos a mexer.
3. Reordenar os compounds — cada um tem um corte limpo de cada lado
   (Insert / Swap Clips / arrastar).
4. Ordem certa → **decompor** (un-nest) só os blocos cujas junções é
   preciso afinar, e **refazer os J/L-cuts nas costuras novas**.
5. O resto fica em compound até picture lock.

**Decisão de fronteira**: uma cena com um L-cut a sair pelo fim (som
continua para o plano seguinte) — antes de mover, decidir se essa cauda de
som vai com a cena ou fica. Aparar o split de volta a corte a direito na
fronteira do bloco, mover, recriar o split no sítio novo.

**16.2.8 Free**: New Compound Clip existe na UI (botão direito na
seleção); `CreateCompoundClip` **não existe** por API. O `read_timeline`
mostra o compound como um item só, portanto dá para acompanhar.

## Recomendação para a `Cut 3` (Resolve 16.2.8 Free)

- Curto prazo: usar **Insert** em vez de Overwrite; **Swap Clips** para
  reordenar blocos; **seleção multi-pista** para mover cenas inteiras;
  **Ripple Delete** para tirar cenas. Dispensa o parqueamento no fim.
- J/L-cuts: suspender Linked Selection e aparar só um lado do corte.
- Médio prazo: se voltar a reestruturar muito, partir o filme em timelines
  por cena e montar numa mestra aninhada.

---

## Fontes

- https://forum.blackmagicdesign.com/viewtopic.php?f=21&t=60649 — Re-Order the Timelines
- https://unitechno.info/mastering-timeline-organization-a-comprehensive-guide-to-nesting-timelines-in-davinci-resolve/ — Nesting Timelines
- https://creativecow.net/forums/thread/organizing-a-massive-project/ — Organizing a massive project
- https://writedirect.co/how-to-insert-overwrite-and-delete-footage-in-resolve/ — Insert, Overwrite and Delete
- https://www.makeuseof.com/everything-you-need-to-know-ripple-editing-davinci-resolve-18/ — Ripple Editing
- https://videowithjens.com/how-to-move-clips-in-davinci-resolve/ — 8 Ways to Move Clips
- https://jayaretv.com/edit/5-tips-moving-footage-on-timeline-in-davinci-resolve/ — Moving Footage on Timeline
- https://creativevideotips.com/tutorials/creating-split-edits-in-davinci-resolve — Source J & L Cuts (split edit)
- https://cutsio.com/blog/davinci-resolve-mark-clips-in-out-points-split-edits — Mark in/out for split edits
