# Registo contínuo — o que existe de verdade no Resolve 16.2.8 Free do Nuno

**CORREÇÃO IMPORTANTE (10/08/2026)**: várias entradas abaixo dizem que o
"Fusion não é scriptável". Isso está errado/incompleto — a API do
*Resolve* não tem ops para mexer no grafo de nós do Fusion, mas o
*Fusion tem a sua própria API nativa* (`comp:AddTool`, etc.), acessível
pela mesma ponte, confirmada a funcionar a sério (criar e apagar nós).
Ver `fusion_library/README.md` para o detalhe. Ficam as entradas antigas
como registo histórico do raciocínio (e porque algumas partes, como
Text+/legendas, podem ainda ter limites próprios a confirmar de novo à
luz disto) — mas não assumir mais "Fusion não dá" sem testar primeiro.

Regra deste ficheiro: **antes de testar qualquer coisa contra o Resolve
real, verificar aqui primeiro se já foi descoberto.** Só ligar o Resolve e
gastar tempo/tokens a testar quando não houver resposta aqui. Cada
descoberta nova (o que existe, o que não existe, bugs, workarounds) fica
registada na hora, não no fim da sessão.

`docs_original/reference/resolve_scripting_api.txt` é a doc oficial da
Blackmagic, mas é de uma versão mais recente (menciona Resolve 18.1+) — é
ponto de partida, não verdade sobre a 16.2.8. Confirmar sempre aqui antes de
assumir que um método existe.

## Confirmado que EXISTE nesta versão

- `resolve:GetProjectManager()` — ok
- `pm:GetCurrentProject()` — ok
- `pm:GetProjectListInCurrentFolder()` — ok (lista "da pasta", não inclui o
  projeto atualmente aberto — ver NOTES.md)
- `pm:LoadProject(name)`, `pm:CreateProject(name)`, `pm:SaveProject()` — ok
- `project:GetName()` — ok
- `project:GetMediaPool()` — ok (via `mp()`)
- `mediapool:AddItemListToMediaPool(paths)` — ok, escreve mesmo no projeto
- `mediapool:GetRootFolder():GetClipList()` — ok
- `project:GetTimelineByIndex`/timelines — `list_timelines` confirmado ok
- `timeline:SetCurrentTimeline` equivalente (`set_current_timeline`) — ok
- `timeline:AddMarker(...)`, `GetMarkers()`, `DeleteMarkerAtFrame(...)` — ok,
  escrita e leitura confirmadas, inclusive visualmente na UI

## Confirmado que NÃO EXISTE nesta versão (não tentar outra vez)

- `resolve:GetProductName()` — "attempt to call method ... a nil value"
- `resolve:GetVersionString()` — idem
- `timeline:SetCurrentTimecode(...)` — não existe (confirmado 08/08/2026).
  Sem isto, não há como mover o playhead por API — qualquer op que dependa
  de "inserir na posição do playhead" (`insert_generator`, `insert_title`,
  etc.) fica sem controlo de posição fiável.
- `timeline:InsertGeneratorIntoTimeline(...)` — não existe. `ops.insert_generator`
  no Lua vai falhar sempre nesta versão (não testar, já sabemos).
- `timeline:InsertClip(...)` — não existe.
- `timeline:GetSetting(...)` — não existe (`get_timeline_setting` falha
  sempre). Usar `get_project_setting` em vez disso (esse funciona —
  confirmado `timelineFrameRate` = 24.000).
- `project:DuplicateTimeline(...)` — não existe (`duplicate_timeline` falha
  sempre). Não há forma de fazer cópia de segurança de uma timeline por
  API nesta versão. Antes de edições arriscadas: usar `save_project` como
  checkpoint (grava o estado atual), e sugerir ao Nuno que confirme
  visualmente antes de continuar.
- `mediapool:DeleteTimelines({...})` — não existe (`delete_timeline` falha
  sempre). Timelines de teste descartáveis ficam por apagar via API —
  apagar à mão na UI se acumularem (Botão direito > Delete Timeline).
- `MediaPoolItem:ReplaceClip(...)` / `RelinkClips(...)` — não existem
  (confirmado no consolidado de 02/09/2026). Não há relink por API nesta
  versão. **Contorno (07/09/2026):** `blackbridge/relink_media.py`
  — com o Resolve fechado, reescreve `Sm2TiItem.MediaFilePath` no
  `Project.db` (SQLite), mapeando cada ficheiro em falta pelo nome contra
  pastas-raiz de backup. Faz backup do `.db` antes. Ver
  `CATALOGO_FERRAMENTAS.md` › "Migração / relink".
- `resolve:GetCurrentPage()` — idem
- Console do Fusion (Workspace > Console) — não existe na versão Free, é
  funcionalidade Studio. Não é a mesma coisa que o menu Scripts (esse
  existe e funciona).
- LuaSocket — não vem com o Lua embutido do Fusion desta versão.

## Ambiente / contexto de execução (bugs de plataforma, já corrigidos)

- Scripts corridos via **Workspace > Scripts** (não Console, que não
  existe) — pasta:
  `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility/`
  — só deteta scripts novos depois de reiniciar o Resolve.
- `bmd.wait()` não existe neste contexto (só existe dentro do Fusion
  Comp/Console) — a ponte usa `os.execute("sleep ...")` como alternativa.
- Sem Console, não há como ver `print()`. A ponte escreve
  `~/.davinci-mcp-bridge/diag.log` e `crash.log` para isso.
- Strings localizadas do Resolve (idioma da interface = português) vêm em
  Latin-1, não UTF-8 (ex.: "Vídeo + Áudio"). Corrigido no lado Python
  (`bridge_client.py`), não no Lua.

## `place_clip`/`MediaPool.AppendToTimeline` com `record_frame` — comportamento real (08/08/2026)

Testado numa timeline descartável (`_teste_insercao_descartavel`, criada só
para isto, depois apagada):

- Com `record_frame` numa posição **livre**: funciona perfeitamente, o clip
  fica exatamente onde se pede.
- Com `record_frame` numa posição **já ocupada por outro clip**: a chamada
  devolve sucesso (`{appended: 1}`), mas **não faz nada** — não sobrepõe,
  não faz ripple/insert, o timeline fica inalterado. Silencioso, sem erro.
- **Conclusão prática:** não há "inserir e empurrar tudo para a frente" via
  API nesta versão. Para adicionar algo antes de conteúdo existente é
  preciso: apagar os clips existentes da timeline (`delete_clips`?  — por
  confirmar o que apaga exatamente) e recolocá-los um a um nas novas
  posições com `place_clip`, mais o novo clip na posição inicial. Chato,
  mas funciona — testar sempre numa timeline descartável primeiro
  (`create_timeline` de um nome tipo `_teste_...`, `set_current_timeline`,
  testar, depois `delete_timeline` para limpar).
- Não existe `DuplicateTimeline` nesta versão (ver acima) — por isso a
  timeline de teste descartável é o único jeito seguro de testar edições
  arriscadas sem pôr em risco a timeline real.

## Inserir clip no início da timeline por UI — o que funciona de verdade (08/08/2026)

Tentei repetidamente via automação (menu Edição ▸ Inserir, atalho F9) e
**nunca funcionou** — nem erro, nem efeito, apesar do playhead estar no
frame 0 e o clip carregado no visualizador de origem. F9 sozinho, já agora,
é interceptado pelo macOS como atalho de sistema (Mission Control) em vez
de chegar ao Resolve — não usar F9 sozinho, só via clique no menu.

O Nuno fez à mão em segundos, por intuição, e funcionou à primeira:
1. **Ligar o Ímã (Snap/Magnet)** — estava desligado, foi o primeiro passo.
   Ícone na barra de ferramentas da timeline (forma de íman).
2. Arrastar o gerador "Cor Sólida" da Biblioteca de Efeitos para a timeline.
3. Arrastar o clip preto **para trás**, até encostar ao início — com o ímã
   ligado, encaixa (snap) exatamente no frame 0 e empurra tudo o resto para
   a frente automaticamente (ripple insert).

**Conclusão prática: o ímã ligado parece ser a peça em falta.** As minhas
tentativas anteriores (drag sem verificar o estado do ímã) provavelmente
falhavam ou sobrepunham por causa disto. Da próxima vez que se tentar
inserir algo por automação (computer-use), confirmar primeiro que o ímã
está ligado antes de arrastar.

Fade-in também foi feito à mão pelo Nuno (arrastar o "punho" do canto
superior esquerdo do clip) — sem precisar de aumentar a pista, mas ajuda
ver melhor. Confirmado visualmente (triângulo de fade no canto do clip).

## `AddTrack("audio")` sem subtipo falha nesta versão (08/08/2026)

A doc oficial diz que `subTrackType` é opcional e assume `"mono"` por
omissão. Nesta versão **isso não é verdade** — `tl:AddTrack("audio")`
sozinho devolve `false` (falha silenciosa, sem erro Lua). Só funciona
passando o subtipo explícito: `tl:AddTrack("audio", "stereo")`. O
`ops.add_track` da ponte já aceita `track_type` — falta um parâmetro
para o subtipo; por agora, usar `eval` para pistas de áudio novas.

## Narração colocada com sucesso (08/08/2026)

Fluxo completo testado, ponta a ponta: gravar em OBS (`Captura de áudio
macOS`, formato QuickTime .mov) → extrair WAV por `ffmpeg -vn` →
`import_media` → criar pista de áudio dedicada (`AddTrack` com subtipo
explícito) → `place_clip` com `media_type=2` no frame exato. Sem
problemas de sobreposição, porque é sempre pista nova/vazia — muito mais
simples do que mexer em conteúdo já existente na timeline.

## Por descobrir (ainda não testado)

- Cortar/mover clips na timeline (`AppendToTimeline`, `InsertClip`, etc.)
- Exportar/renderizar (`AddRenderJob`, `StartRendering`) — ops já existem no
  Lua e no server.py, nunca testados contra o Resolve real
- Cor/grading além do básico (`SetLUT`, `SetCDL`) — ops existem, não
  testados

## `SetMarkInPoint`/`SetMarkOutPoint` não existem por API — e na UI também falham na página Edit (15/08/2026)

Testado exaustivamente numa sessão longa a tentar montar um loop In/Out
na página Edit para o Nuno afinar Zoom/Posição ao vivo:

- Por código: nenhuma destas existe no objeto `Timeline` nesta versão —
  `SetMarkInPoint`, `SetMarkOutPoint`, `SetInPoint`, `SetOutPoint`,
  `SetMarkIn`, `SetMarkOut`, `SetMarkInOut` — todas `nil`. Confirmado
  com teste direto (`tl["Nome"] ~= nil`), não é suposição.
- Por UI: mesmo usando o menu **Mark ▸ Mark In / Mark Out** (não o
  atalho de teclado I/O, que tem bug documentado noutros fóruns), na
  página **Edit** desta versão não aparece nenhuma marca visível na
  régua nem o Loop passa a respeitar o intervalo. Não percebemos a
  causa raiz exata — pode ser um bug específico desta versão antiga
  (16.2.8, 2020), já que o loop entre In/Out multi-clip só nasceu no
  Resolve 16 e parece ter sido pensado primeiro para a página **Color**.
- **Na página Color, o problema não existe**: cada miniatura da fita de
  clips já corresponde exactamente ao troço da timeline (não é preciso
  marcar In/Out nenhum) — basta selecionar o clip e o Loop já só toca
  esse troço. O painel equivalente ao Inspector/Transform da página
  Edit chama-se **Sizing** (Pan=Posição X, Tilt=Posição Y, Zoom, Rotate)
  — é uma camada de transformação **separada** da Transform da página
  Edit, soma-se por cima, não partilha valores.
- **Tracker da página Color, painel "Sizing"**: pede primeiro uma
  **Power Window** ativa antes de rastrear ("Please select a power
  window and enable interactive tracking mode first") — não dá para
  rastrear um ponto solto ligado só ao Sizing sem essa Window. Não
  chegámos a testar esse caminho completo (criar Power Window → track →
  ligar ao Sizing), por ser mais um passo frágil de encontrar às cegas.

**Contorno usado nesta sessão**: abandonar o loop nativo do Resolve
para este caso e construir por fora (`crop_loop_preview.py`,
`track_and_crop.py` em `blackbridge/`) — ver
`CATALOGO_FERRAMENTAS.md`. Fica também registada a alternativa nunca
testada: o Tracker do **Fusion** (não o da página Color), que o Nuno já
usou bastante no passado e é acessível pela API nativa do Fusion (ver
correção no topo deste ficheiro) — provavelmente o caminho mais robusto
para a próxima vez que for preciso rastrear algo dentro do Resolve.

## Mark In/Out afinal ficou marcado (16/08/2026) — resolve o mistério de ontem

Continuação da secção anterior. Na sessão seguinte (16/08), o Nuno
reparou numa barra cinzenta na régua da timeline, com pontas
arredondadas, que não deixava clicar livremente na régua (clicar fora
das pontas só move o playhead, não arrasta a barra). Isto é quase de
certeza o **In/Out que tentámos marcar ontem via menu Mark** — nunca
apareceu visualmente na altura (por isso concluímos que tinha falhado),
mas ficou ativo de qualquer forma, só sem feedback visual imediato.

**Correção**: **Option + X** limpa o In/Out marcado. Alternativa: menu
**Mark ▸ Clear In and Out**. Ação manual do Nuno, não scriptável (ver
secção anterior — não há `SetMarkInPoint`/etc. por API nesta versão, e
por simetria não há forma óbvia de limpar por código também).

**Lição prática**: se o Mark In/Out não mostrar feedback visual
imediato na página Edit desta versão, não assumir que falhou — pode só
estar sem renderizar a marca a tempo, e reaparecer/persistir mais tarde
de forma incómoda. Verificar sempre com Option+X se algo parecer
"preso" a um intervalo.

## `mediapool:DeleteClips` deixa clip órfão na timeline (08/08/2026)

Apagar um item do media pool (`ops.delete_clips` / `MediaPool.DeleteClips`)
**não remove a instância já colocada na timeline**. O item fica lá,
"offline". Se depois se importar um novo ficheiro com nome parecido,
Resolve pode fazer relink automático ao slot antigo — mas **mantém a
duração/in-out antigos**, não estica para o tamanho real do novo ficheiro.
Resultado: parece que colocaste o clip novo, mas está cortado no
comprimento do antigo.

**Correção:** para "substituir" um clip na timeline, apagar primeiro a
instância da PRÓPRIA timeline (`Timeline.DeleteClips`, novo op
`delete_timeline_clip` — ver abaixo), só depois `place_clip` de novo. Não
basta apagar do media pool e reimportar.

## Novo op: `delete_timeline_clip` (08/08/2026)

Faltava uma forma de tirar um clip só da timeline, sem tocar no media
pool — `ops.delete_clips` só fazia a versão media pool
(`MediaPool.DeleteClips`). Adicionado `ops.delete_timeline_clip(name,
track_type, track_index)`, que usa `Timeline.DeleteClips` (método
diferente, já confirmado que existe nesta versão). Ligado ao
`server.py` como ferramenta MCP `delete_timeline_clip`.

## Segmentação de narração por silêncio — método (08/08/2026)

O Nuno pediu para a ponte (via `ffmpeg`, não a API do Resolve — isto é
edição de áudio bruto, fora do que a API expõe) cortar uma narração
gravada de uma vez só em frases separadas, com espaços deliberados entre
elas, e o resultado final a bater certo com a duração exata da cena.

Método usado (repetir sempre que for preciso):
1. `ffmpeg -af silencedetect=noise=-35dB:d=0.25` no ficheiro bruto — dá
   timestamps de início/fim de cada silêncio.
2. Como não dá para ouvir o áudio, distinguir "pausa de frase" (silêncio
   mais longo, normalmente a seguir a um ponto final) de "pausa interna"
   (vírgula, travessão — silêncio mais curto) pela duração relativa.
3. **Cortar sempre no meio do silêncio detetado**, nunca na borda — dá
   margem de segurança mesmo que a fronteira da frase esteja avaliada
   com um pouco de erro. Não corta nenhuma palavra, só muda ligeiramente
   o comprimento da pausa relativa.
4. Reconstruir com `filter_complex`: `atrim` por segmento +
   `anullsrc...d=X` para cada espaço deliberado + `concat`.
5. `apad=whole_dur=<duração da cena em segundos>` no fim, para bater
   certo exatamente com a cena.

## Bug real: `narration_split.py` produzia clips silenciosos (08/08/2026)

Os dois primeiros segmentos gerados por `narration_split.py` ficaram
com áudio a -91dB (silêncio total), apesar da gravação original ter
níveis normais de fala (-27.9dB médio, -10.2dB de pico). Só se notou
porque o Nuno colocou os clips na timeline e não veio som nenhum.

Causa: `cut_segment()` misturava `-ss`/`-to` (opções de linha de
comandos) com um filtro `afade` no `-af`. O `afade` calcula o ponto de
"começar a esbater" (`st=`) relativo ao PTS que o filtro recebe — sem
`asetpts=PTS-STARTPTS` a repor o PTS a zero depois do corte, esse ponto
cai algures na linha temporal do ficheiro ORIGINAL, não do excerto
cortado. Como todos os excertos começam bem dentro do ficheiro fonte,
esse ponto já tinha passado — o fade-out ficava "atrás" do áudio e
silenciava o clip inteiro.

Correção: mover o corte para dentro do próprio filtergraph
(`atrim=start:end,asetpts=PTS-STARTPTS,afade=...`), tal como já se fazia
no `narration_fit.py` (que nunca teve este bug, por usar sempre `atrim`
+ `asetpts`, nunca `-ss`/`-to` da linha de comandos com filtros a
seguir). Lição: **nunca misturar `-ss`/`-to` com filtros de áudio que
dependam de tempo relativo (`afade`, etc.) — fazer o corte sempre dentro
do filtergraph.**

## Novo op: `rename_clip` (09/08/2026)

`MediaPoolItem:SetClipProperty("Clip Name", novo_nome)` funciona nesta
versão e renomeia o que aparece no pool de mídia/timeline/Inspector. Não
mexe no ficheiro em disco — "Clip Name" e "File Name" são propriedades
independentes (confirmado com `get_clip_property`: mudar uma não muda a
outra). Ligado como `ops.rename_clip(name, new_name)` / ferramenta MCP
`rename_clip`.

## Como este ficheiro se relaciona com os outros

- `NOTES.md` — história de como a ponte foi construída e decisões
  arquiteturais (não repetir aqui).
- Este ficheiro (`DESCOBERTAS_16.2.8.md`) — só factos testados sobre o que
  a API desta versão específica aceita ou não. Atualizar sempre que se
  descobrir algo novo, mesmo a meio de uma sessão.

## Ferramentas de "visão" para vídeo (09/08/2026)

Descoberta importante conversando com o Nuno: a limitação de eu "ver"
vídeo não é o computador dele (extrair frames para disco é barato, umas
centenas de MB no máximo) — é a MINHA janela de contexto, que não aguenta
centenas/milhares de imagens de uma vez.

- `frame_sampler.py` — extrai frames a intervalo fixo ou N frames
  igualmente espaçados, diretamente do ficheiro via ffmpeg (não depende
  do Resolve nem da ponte — `GetCurrentClipThumbnailImage` existe nesta
  versão mas só lê o frame onde o playhead já está, e `SetCurrentTimecode`
  não existe para o mover por código).
- `contact_sheet.py` (novo) — junta N frames numa grelha (folha de
  contactos), para eu "ver" muitos momentos como uma imagem só, gastando
  o orçamento de contexto de uma imagem em vez de N. Testado com 16
  frames de uma rotação de 360° gravada na Lagoa de Óbidos — deu para
  perceber a volta toda numa única imagem, incluindo voltar ao mesmo
  ponto de partida.
- **Por explorar:** amostragem adaptada ao movimento (mais frames onde a
  imagem muda mais depressa, menos onde está parada) para planos rápidos
  (ex.: filmar de uma mota em movimento) — intervalo fixo perde
  demasiado nesses casos.

## `SetCDL` confirmado a funcionar de verdade (09/08/2026)

Testado no clip real da timeline "Grading Test": `TimelineItem:SetCDL({...})`
funciona nesta versão — confirmado visualmente nos scopes (waveform e
vectorscope mudaram exatamente como esperado depois de aplicar). `ops.set_cdl`
já existia na ponte, nunca tinha sido testado contra o Resolve real até agora.

A partir disto, `color_presets.py` (novo) guarda presets nomeados de CDL
(slope/offset/power/saturação) e aplica-os pela ponte — primeiro preset:
"sven_nykvist", inspirado no diretor de fotografia do Bergman (e do último
filme do Tarkovski, "O Sacrifício").

## Visualizador de ecrã inteiro do Resolve fica desfocado — não é bug, é o Proxy Mode (09/08/2026)

Ao pôr um render em ecrã inteiro (Cinema Viewer) para o Nuno ver, a imagem
e o texto das legendas apareciam muito desfocados. Causa: o Proxy Mode
("Quarter Resolution") está sempre ligado nesta máquina por precisar de
não aquecer (ver `CLAUDE.md`) — isso corta a reprodução *ao vivo* na
timeline a 1/4 e depois estica para ecrã inteiro. O ficheiro em si estava
bem (1920×1300, confirmado com `ffprobe`).

**Solução usada**: abrir o `.mp4` já renderizado diretamente no QuickTime
Player (`open -a "QuickTime Player" ficheiro.mp4`), fora do Resolve — sem
o corte do proxy, resolução nativa. Fica registado: sempre que for pedido
"ecrã inteiro" para *ver* algo já pronto (não editar), preferir QuickTime
ao Cinema Viewer do Resolve.

## Metadados do ficheiro-fonte (câmara/dispositivo) — como extrair (09/08/2026)

Pedido do Nuno: incluir nos vídeos gerados qual câmara/telemóvel filmou o
material de origem. O caminho real do ficheiro (não o nome dentro do
Resolve) vem de `clip:GetClipProperty()["File Path"]` — o `GetClipProperty("File Path")`
com argumento direto devolveu vazio, só a chamada sem argumentos (tabela
completa) trouxe o valor. A partir do caminho, `ffprobe -show_entries
format_tags` lê `com.apple.quicktime.model` (ex.: "iPhone 12 mini") e
`com.apple.quicktime.software` (versão do iOS). **Limite confirmado**: o
iPhone não grava nos metadados qual lente física foi usada (grande angular
vs. ultra grande angular) — só o modelo do aparelho.

## `StartRendering` só produz 1 frame — bug grave, causa e contorno encontrados (09/08/2026)

Pedido do Nuno: tudo o que sai do Resolve deve ser realmente **renderizado
pelo Resolve** (`AddRenderJob`/`StartRendering`), não gerado por fora com
ffmpeg/numpy a fingir. Isto expôs um bug sério, nunca antes exercitado
nesta versão (ver secção "Por descobrir" acima, agora resolvida).

**Sintoma**: uma timeline com N clips (imagens ou vídeo) rendered sempre
para um ficheiro de **1 frame só** (~0.08s), independentemente do preset
de render, do `SelectAllFrames = true`, ou de marcas de entrada/saída.

**Causas reais, isoladas por eliminação (duas, empilhadas)**:

1. **Imagens fixas nunca renderizam a duração completa.** Um `.jpg`
   importado e colocado na timeline (mesmo com `end - start = 120`
   frames, confirmado via `GetItemListInTrack`) renderiza sempre 1 frame.
   Um clip de **vídeo real** (mesmo trivial — o mesmo still em loop,
   convertido com `ffmpeg -loop 1 -i still.jpg -t 5 -r 24 out.mp4`) com a
   mesma duração renderiza corretamente. Contorno: nunca colocar imagens
   na timeline para renderizar — converter primeiro em vídeo curto.

2. **`place_clip` (ops.place_clip / `MediaPool.AppendToTimeline` com
   `recordFrame`/`startFrame`/`endFrame` explícitos) deixa a timeline num
   estado que o motor de render não reconhece corretamente** — mesmo com
   um único clip de vídeo real, full duration confirmada via
   `GetItemListInTrack`, o render continuava a sair com 1 frame.
   `append_clips` (`MediaPool.AppendToTimeline({clip})`, sem argumentos de
   posição, chamado uma vez por clip) com o **mesmo clip** renderizou
   corretamente à primeira. Não percebido o porquê exato (provavelmente
   estado interno de "current timecode"/"selected range" que só o
   `AppendToTimeline` simples atualiza correctamente nesta versão) — mas
   o contorno é 100% reprodutível: **nunca usar `place_clip` numa timeline
   que vai ser renderizada nesta versão; usar sempre `append_clips`**,
   mesmo que isso signifique chamá-lo N vezes em vez de posicionar por
   frame.

**Also confirmado, pelo caminho**: `SetMarkInOut` não existe nesta versão
(já sabíamos), e `Timeline:GetEndFrame()` está **avariado** — devolve
sempre o mesmo valor que `GetStartFrame()` (86400), mesmo depois de marcar
entrada/saída pela UI com sucesso. Não confiar neste getter para verificar
extensão da timeline; usar antes `#tl:GetItemListInTrack(...)` ou o campo
de duração no cabeçalho da página Edit.

Depois de aplicado o contorno (vídeo real + `append_clips` × N + `SetCDL`
real por clip + `StartRendering`), o render de teste com 6 presets saiu
com 720 frames exatos (30s a 24fps) — confirmado com `ffprobe` e
inspeção visual de um frame de cada segmento.

Ferramenta nova: `render_graded_reel.py` — orquestra este fluxo inteiro
(ffmpeg still→vídeo, importar, timeline, `append_clips` × N, `SetCDL`
real por clip via `resolve_eval`, `StartRendering`, esperar), para não
repetir esta descoberta à mão da próxima vez.

**Onde procurar na UI, para a próxima vez** (o Nuno lembrava-se de já ter
visto isto antes): página Deliver ▸ painel "Render Settings" ▸ separador
"Video" ▸ descer até ao fundo de tudo ▸ secção colapsada **"Advanced
Settings"** (seta ">" ao lado do nome, fácil de não ver). Lá dentro, perto
do fim, há **"Use optimized media"** e **"Use render cached images"** —
ambas desligadas por omissão nesta versão. Não foram a causa deste bug
em concreto (a causa real foi `place_clip` vs `append_clips`, ver acima),
mas são o sítio certo a verificar primeiro da próxima vez que um render
sair curto ou com só 1 frame — sobretudo "Use render cached images", que
por nome é exactamente o tipo de coisa que produziria um frame só em vez
da sequência toda se achasse (erradamente) que já tinha isso em cache.

## Legendas: "Burn into video" existe, mas não há forma de criar as legendas por código (09/08/2026)

Seguindo a pista do Nuno sobre a secção "Advanced Settings", encontrei
também **"Subtitle Settings"** (mesma zona, também colapsada) — tem
"Export Subtitle" ▸ Format ▸ **"Burn into video"** (as outras opções são
"As a separate file" e "As embedded captions"). Isto é real e existe.

**Mas**: esta opção só queima o conteúdo que já estiver numa **pista de
legendas** da timeline — e não há nenhuma forma, nesta versão nem em
nenhuma outra pela API oficial, de **criar** esse conteúdo por código.
Confirmado no `resolve_scripting_api.txt`: o único método que gera
legendas é `Timeline.CreateSubtitlesFromAudio` (transcrição automática de
áudio falado, precisa de existir voz na timeline) — não serve para texto
arbitrário como "colorista -- filme (ano)". Não há `ImportSubtitle` nem
equivalente para carregar um `.srt` por script; testei
`AddItemListToMediaPool({"ficheiro.srt"})` e devolveu vazio — não é
reconhecido como media importável por esta via.

**Conclusão**: legendas de texto livre (não transcrição de voz) continuam
a ser um limite genuíno da API nesta versão, no mesmo grupo que "Fusion
text generators não são scriptáveis" (ver README.md). Os caminhos que
restam, por ordem de preferência: (1) escrever à mão na pista de
legendas dentro do Resolve, uma vez, e depois usar "Burn into video" para
reaproveitar em todos os renders seguintes; (2) continuar a compor o
texto por fora com ffmpeg/PIL sobre o ficheiro já renderizado pelo
Resolve (a cor continua a ser 100% real, só o texto é acrescentado depois
— é o que `preset_reel.py` já fazia, mas agora aplicável ao ficheiro do
Resolve em vez de ao numpy).

## `SetClipProperty("Clip Name", ...)` muda a UI mas NÃO o que `GetName()` devolve (09/08/2026)

Descoberta a más horas, durante uma limpeza do Media Pool: renomeei dois
clips com `SetClipProperty("Clip Name", "01 - ...")` (devolveu `true`,
sucesso), e a interface do Resolve mostrou mesmo o nome novo. Mas um
script a seguir que filtrava clips por `c:GetName() == "01 - ..."` não
apanhou nada — porque **`GetName()` continua a devolver o "File Name"
original** (`IMG_0255.MOV`), não o "Clip Name" que se acabou de mudar.
São duas propriedades diferentes que a UI mistura ao mostrar só uma
coluna, mas a API trata em separado.

**Consequência real**: um script de limpeza que fazia "apaga tudo menos
estes dois nomes" apanhou os dois clips reais (`IMG_0255.MOV` /
`IMG_0256.MOV`) por engano, porque o filtro comparava contra o nome novo
e `GetName()` devolvia o antigo. Nada se perdeu de verdade — os
ficheiros-fonte continuam intactos em disco — mas deu trabalho a
reimportar e a perceber o porquê.

**Regra a partir de agora**: depois de `SetClipProperty("Clip Name", X)`,
para filtrar/encontrar esse clip outra vez usar
`c:GetClipProperty()["Clip Name"]`, nunca `c:GetName()`.

## Velocidade variável e síntese de áudio: nem a API nem o Fairlight scriptável dão isto (09/08/2026)

Pedido do Nuno: rampa de velocidade contínua e linear (0.5× a 2×) num
clip, mais um som de batimento cardíaco sintetizado que acelera em
sincronia. Confirmado antes de começar: `resolve_scripting_api.txt` não
tem nenhum método para mudar a velocidade de um clip (nada em
Speed/Retime/TimeRemap) nem para gerar/sintetizar áudio — mesma
categoria de limite que "inverter um clip" (ver acima). O Fairlight tem
estas capacidades **na interface**, mas não estão expostas por script
nesta versão.

**Contorno usado — os dois com a mesma matemática**:

- `speed_ramp.py` — para vídeo: a velocidade varia como
  `speed(t) = a + (b-a)*t/T` (linear no tempo de origem `t`, de `a` a
  `b` ao longo da duração `T`). O tempo de saída para cada frame de
  origem tem uma forma fechada (integral de `1/speed`):
  `output_time(t) = (1/k) * ln(1 + (k/a)*t)`, com `k=(b-a)/T`. Isto vai
  direto para o filtro `setpts` do ffmpeg, seguido de `fps=` para
  forçar uma cadência de saída constante (retém frames na parte lenta,
  descarta na parte rápida — normal para uma rampa sem interpolação
  ótica; há uma flag `--interpolate` com `minterpolate` para suavizar,
  mas é muito mais lento a renderizar nesta máquina).

- `heartbeat_ramp.py` — para áudio: sintetiza um "tum-tá" (duas
  sinusoides curtas com envelope de ataque rápido/decaimento
  exponencial) a um BPM constante, depois aplica a **mesma fórmula**
  `output_time(t)`, mas invertida e reamostrada ponto a ponto com
  `np.interp` em vez de reter/descartar amostras — áudio precisa de uma
  variação contínua e suave, ao contrário do vídeo onde saltar frames é
  aceitável.

Testado com os valores reais desta sessão: origem 49.04s, rampa 0.5×→2×,
deu 45.29s no vídeo e 45.32s no áudio — 30ms de diferença, dentro do
erro de arredondamento de um frame, sincronização boa o suficiente para
não se notar.

## Refatoração: ferramentas genéricas, não amarradas a um clip/som específico (09/08/2026)

Pedido do Nuno: cada ferramenta nova tem de servir para qualquer
imagem/som, não só para o caso concreto do dia. Duas mudanças:

- `heartbeat_ramp.py` foi dividido em dois: `sound_library/synth_heartbeat.py`
  (só sintetiza, tempo constante) e `audio_speed_ramp.py` (genérico,
  aplica a mesma rampa a qualquer ficheiro de áudio). Antes estava tudo
  junto num script só para batimento cardíaco — agora a rampa serve
  para qualquer som que se queira acelerar/desacelerar.
- Nova pasta `sound_library/`, com convenção própria (`synth_<nome>.py`,
  nomes em inglês, catálogo em `library.json`) — ver
  `sound_library/README.md`. Todos os sons sintetizados de futuro
  entram ali, catalogados, para não se perder o que já existe.

## Ponto de fecho de loop encontrado por comparação de imagem, não a olho (09/08/2026)

Para o "02 - Volta 360" (filmado à mão, não fecha o círculo
perfeitamente): em vez de adivinhar visualmente onde início e fim batem
certo, `find_loop_point.py` compara miniaturas em escala de cinzentos
(diferença média absoluta) do frame 0 contra amostras ao longo do
clip inteiro — não só perto do fim, porque uma rotação à mão pode
oscilar e passar perto da orientação inicial mais do que uma vez.
Encontrou t=32.96s com diferença muito baixa (13.91 em 0-255), bem
melhor do que o fim real do clip (t=49s), que mostrava um enquadramento
completamente diferente.

Com esse ponto, `crossfade_loop.py` corta `[0, loop_point]` e mistura os
últimos ~0.8s desse troço com os primeiros ~0.8s (filtro `xfade` do
ffmpeg) — quando se repete a unidade duas vezes seguidas, a costura fica
mesmo invisível (confirmado a olho, frame a frame, à volta do ponto de
junção).

## Som "baixo" não era falta de ganho — era grave a mais para colunas de portátil (09/08/2026)

O Nuno reportou o batimento cardíaco a soar baixo, e pediu para
investigar normalização de loudness (LUFS) tipo streaming. Medido com
`ffmpeg -af loudnorm` (padrão ITU-R BS.1770): **-18.13 LUFS integrados,
pico a -0.86 dBFS** — o pico já estava perto do máximo, não havia
margem de ganho nenhuma para "subir o volume" sem cortar. Tentei
normalizar para -14 LUFS (padrão atual do YouTube/Spotify) e o
algoritmo mal conseguiu mexer (-18.13 → -18.59) exatamente por causa
disso.

**Causa real**: as batidas usavam só frequências graves (55Hz "lub",
42Hz "dub"). Colunas de portátil sem subwoofer reproduzem mal ou nada
abaixo de ~100-150Hz — o som estava "alto" no papel (perto de 0dBFS) e
quase inaudível na prática. Não é um problema de loudness, é conteúdo
espectral errado para o hardware de saída.

**Correção**: `sound_library/synth_heartbeat.py` ganhou uma componente
de "click" — um transiente curto e mais agudo (~220-280Hz, decaimento
~12ms) sobreposto ao ataque de cada thump grave, o mesmo truque usado
em mistura para bombos/kicks se fazerem ouvir em colunas pequenas. O
grave de fundo mantém-se (bom em auscultadores/subwoofer), o click é
o que garante que se ouve em qualquer coluna.

**Nota geral sobre "guerra do loudness"**: os masters comerciais não
normalizados têm mesmo vindo a ficar mais "altos" ao longo dos anos
(hoje muitas vezes -5 a -9 LUFS), mas as plataformas de streaming
voltam a baixar isso na reprodução para um alvo estável há uns anos —
Spotify/YouTube ~-14 LUFS, Apple Music -16 LUFS. Um ficheiro a -5 LUFS
não soa mais alto no Spotify do que um a -14; só soa mais alto fora
dessas plataformas (ficheiro local, QuickTime — como estamos a rever
aqui, que não normaliza nada).

## Acelerar áudio por reamostragem sobe o tom — errado para som rítmico (09/08/2026)

O Nuno reparou: o batimento cardíaco, ao acelerar, estava a ficar
agudo — "efeito esquilo". Causa: `audio_speed_ramp.py` faz o correto
para uma onda contínua (esticar/comprimir no tempo por reamostragem,
`np.interp`), mas isso muda sempre o tom quando a duração muda — é
física básica de áudio, não um bug de implementação. Para um som com
batidas discretas (não uma onda sustida), esticar a gravação está
errado: um coração a acelerar não muda de timbre, só bate mais depressa.

**Correção**: `sound_library/synth_heartbeat.py` passou a ter um modo
"ramped" que não estica onda nenhuma — em vez disso, volta a **sintetizar
cada batida do zero, sempre com o mesmo tom**, e usa a mesma fórmula
fechada de `speed_ramp.py`/`audio_speed_ramp.py`
(`t_out = (1/k)*ln(1+(k/a)*t)`) só para calcular **quando** cada batida
deve soar. O espaçamento entre batidas encolhe (acelera), o som de cada
batida em si nunca muda.

**Regra geral daqui para a frente**: `audio_speed_ramp.py` (reamostragem)
serve para sons contínuos/sustidos onde mudar o tom é aceitável ou
até desejável (drones, ruído ambiente). Para qualquer som com eventos
discretos e repetidos (batidas, passos, cliques), a forma certa é
re-disparar o som original em novos instantes, não esticar a gravação.

## Reactor já estava instalado — só num sítio diferente do esperado (09/08/2026)

Procurámos o Reactor (gestor de pacotes do Fusion) em
`~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/`
(pasta por-utilizador) e estava tudo vazio — conclusão errada de que
nada tinha sido instalado. **O Reactor instala-se num sítio diferente
no Mac**: `/Library/Application Support/Blackmagic Design/DaVinci
Resolve/Fusion/Reactor/` (pasta de sistema, `/Library`, não
`~/Library`). Aí sim, estava uma instalação completa e a funcionar,
sincronizada em novembro de 2025 — exatamente o que o Nuno se lembrava
de ter tentado instalar. Não falhou; só ficou num sítio que não
verificámos à primeira.

**Confirmado que a nossa ponte tem acesso aos mesmos globals que a
Consola do Fusion usaria** (`fu`, `app`, `bmd` — todos presentes e
funcionais via `resolve_eval`). Isto abre a porta a correr scripts do
ecossistema Fusion/Reactor pela ponte em vez de precisar da Consola
(que está bloqueada nesta versão gratuita) — testado com
`app:GetPrefs(...)` para ler os PathMaps sem abrir UI nenhuma.

**Cuidado com `app:GetPrefs()`**: se a chave não existir, a chamada não
devolve `nil`, devolve **zero valores** — `tostring(app:GetPrefs(chave))`
rebenta com "bad argument #1 to 'tostring' (value expected)". Envolver
sempre num `pcall` e tratar "sem valores" como caso à parte.

**PathMaps confirmados corretos** para o Reactor já instalado:
`Global.Paths.Map.Reactor:` aponta para a pasta certa,
`Global.Paths.Map.UserPaths:` já inclui `Reactor:Deploy`, e
`Global.Paths.Map.Scripts:` já inclui `Reactor:System/Scripts` — ou
seja, o Fusion já deve estar a reconhecer tudo o que lá está instalado
sem mais nenhuma ação. Catálogo do que foi encontrado:
`fusion_library/reactor_packages.json`.

## Cliques na barra de separadores da página Fusion (y≈132) às vezes abrem o menu errado no topo (09/08/2026)

Tentativa de navegar por computer-use até ao separador "Effects
Library" da página Fusion (coordenadas aproximadas 257,132) abriu
repetidamente o menu "Edit" da barra de menus (topo, y=12) em vez de
mudar de separador — reprodutível várias vezes, mesmo depois de
confirmar por screenshot que não havia nenhum menu aberto antes do
clique. Não se percebeu a causa exata (suspeita: algum estado de foco
de menu preso). **Contorno**: não confiar cegamente na navegação visual
para confirmar o que está instalado no Fusion — a inspeção direta do
sistema de ficheiros + `app:GetPrefs()` via `resolve_eval` deu
informação mais fiável e mais rápida do que lutar com a UI.

## Localização do Reactor confirmada correta; catálogo ≠ instalado (09/08/2026)

Duas confirmações a pedido do Nuno:

1. **O sítio onde o Reactor ficou instalado está certo.** Comparado
   diretamente com o texto oficial do instalador
   (`Reactor-Installer.lua`, secção "Mac Reactor Path" para Resolve):
   `/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Reactor/`
   — é exatamente o caminho documentado. Não foi instalado mal.

2. **"Instalado" ≠ "catalogado".** A pasta `Atoms/` tem **676** ficheiros
   `.atom` — isto é o catálogo inteiro do Reactor sincronizado
   localmente (a montra completa, para navegar), não o que está
   realmente a funcionar. O que está mesmo instalado/ativo é só o que
   está em `Deploy/` — na prática, ~10-15 itens (ver
   `fusion_library/reactor_packages.json`). Isto é o comportamento
   normal do Reactor, não uma instalação incompleta: sincroniza tudo
   para se poder escolher, instala só o que se pedir.

## Preview da timeline preto: reiniciar o Resolve nem sempre resolve (10/08/2026)

A regra já documentada em memória ("se o preview ficar preto, reiniciar
o Resolve resolve") **nem sempre é verdade**. Caso concreto: depois de
colocar um clip com zoom+rotação contínuos (efeito "batida do coração")
na timeline "02 Volta 360 - Rerberg Mirror GRADE" do projeto "Curta Foz",
o preview ficou preto. Reiniciar o Resolve por completo (quit + reabrir,
~2 minutos de arranque neste hardware) **não resolveu desta vez**.

O que já foi excluído como causa:
- **Não é o material** — o mesmo clip reproduz perfeitamente sozinho,
  aberto diretamente da Media Pool (fora da timeline).
- **Não é o Modo Proxy** — estava em "Off" (devia estar sempre em
  "Quarter Resolution", ver regra padrão), corrigido, preview continuou
  preto.
- O timecode do player **não avança** ao clicar em play — sugere que o
  problema pode não ser só "não desenha o frame", mas algo mais preso na
  renderização daquele ponto específico da timeline.

**Ainda por testar** (próxima sessão, se o problema persistir):
Preferências do Resolve → processamento de GPU/memória, limpar o Render
Cache (`Playback > Delete Render Cache`), ou testar se o preview volta
a funcionar num timecode diferente da timeline (pode ser um problema
localizado só naquele clip específico, não da timeline toda).

## Preview preto: solução real encontrada pelo Nuno (11/08/2026)

Depois de o reinício completo do Resolve não ter resolvido (ver secção
anterior), o Nuno resolveu sozinho, à mão, sem precisar de reiniciar
nada:

1. Apagou a timeline com o clip problemático.
2. Criou/abriu uma timeline nova.
3. Colou os clips todos em sequência, um a seguir ao outro (sem gaps).
4. Colocou o cursor no início e deu play.

O preview voltou a funcionar perfeitamente. **Conclusão prática**: o
bug não é (só) do Modo Proxy nem da cache de render — parece estar
ligado ao estado específico daquela timeline (possivelmente algo preso
num gap ou numa posição específica do cursor, não ao clip em si, já
que o material sempre reproduziu bem isolado). Da próxima vez que o
preview ficar preto, tentar isto **antes** de reiniciar o Resolve por
completo — é mais rápido e resolveu quando o resto falhou:
apagar/recriar a timeline com os mesmos clips coladas em sequência.

Nota: ao fazer isto, os clips com efeitos já aplicados (ex.: o clip
"03 Rampa velocidade + batimento") podem não vir automaticamente para
a timeline nova — confirmar sempre se o que se queria manter está lá
depois deste processo.

## speed_ramp.py: usar --interpolate para acelerações fortes (12/08/2026)

Sem `--interpolate`, o `speed_ramp.py` só deixa cair frames para simular
velocidade mais rápida (`fps=` conforma o output, sem gerar frames
novos). Isto é suficiente para ramps suaves (ex.: 0.5x -> 2x), mas para
acelerações fortes (ex.: 1x -> 7x, usado na "olhadela rápida" para o
hotel) fica visivelmente aos saltos/engasgado -- o Nuno descreveu como
"muito estranho", "foste buscar mais um bocado do filme" (a queda de
frames lê-se quase como um corte descontínuo, não como movimento
acelerado).

**Regra prática**: sempre que o rácio de velocidade final for alto
(a partir de uns 3-4x), usar sempre `--interpolate` (mais lento a
renderizar, ~40s para um clip de poucos segundos, mas o resultado é
suave). Para ramps suaves e rácios baixos, a versão sem interpolação
já chega e é muito mais rápida.

## Apagar timelines: sem API nesta versão, confirmado (12/08/2026)

`MediaPool:DeleteTimelines({tl1, tl2})` não existe nesta versão
(`attempt to call method 'DeleteTimelines' (a nil value)`). Já se sabia
que `delete_timeline` não funcionava (ver nota mais antiga sobre
`create_timeline` funcionar mas `delete_timeline` não); esta é a
confirmação do nome exato do método que falha, para não se voltar a
tentar. Único caminho: à mão na interface — Media Pool → botão direito
no ícone da timeline (aparece listada como um clip especial, ícone de
filme com timecode) → "Remove Timeline..." → confirmar "Remove".

**Truque para o Nuno identificar qual timeline apagar sem ler o nome
(14/08/2026)**: o Nuno tem dificuldade em ler texto pequeno no Media
Pool. `set_current_timeline(name)` continua a funcionar e a UI marca
visualmente qual timeline está "atual" (o ícone fica realçado/com
marcador vermelho num canto). Usar isso como ponteiro: marcar uma
timeline como atual por API, dizer-lhe "apaga a que está marcada agora",
esperar confirmação, marcar a seguinte. Ferramenta:
`timeline_delete_helper.py --prefix _teste_` -- percorre as timelines
descartáveis uma a uma desta forma, sem ele ter de ler nome nenhum.

## Timeline:GetMarkInOut() não existe nesta versão (13/08/2026)

Confirmado: `Timeline:GetMarkInOut()` (par In/Out, a barra cinzenta na
régua da timeline) não existe no 16.2.8 --
`attempt to call method 'GetMarkInOut' (a nil value)`. Só o
`Timeline:GetMarkers()` (marcadores coloridos tipo bandeira) está
disponível, e esse sim funciona -- mas devolveu 0 resultados numa
timeline onde o Nuno tinha colocado um marcador vermelho visível no
ecrã, o que sugere que também pode haver um problema a ler marcadores
nesta timeline específica (ainda por investigar, não confirmar já como
limitação geral).

**Prática recomendada enquanto isto não está resolvido**: para o Nuno
indicar uma posição exata na timeline, pedir-lhe um screenshot com o
cursor nessa posição e ler o timecode grande por cima da régua
(ex.: "01:00:47:00") -- é fiável e não depende de nenhuma API em falta.

## ERRO GRAVE (13/08/2026): AppendToTimeline sem parâmetros explícitos partiu a timeline

Contexto: substituir um clip de vídeo mais curto por um mais longo,
que ficava sobreposto aos clips seguintes na mesma posição.

**O que correu mal, passo a passo**:
1. Chamei `MediaPool:AppendToTimeline({target})` (forma simples, sem
   `trackIndex`/`mediaType`/`recordFrame`) para tentar colocar um clip
   de vídeo. Devolveu `true`, mas **não colocou nada na pista de
   vídeo** — em vez disso, anexou só a componente de **áudio** do
   clip à pista de áudio 1 (a mesma pista onde já estavam os gritos),
   **a seguir aos clips que lá já estavam**, empurrando a posição de
   tudo o resto nessa pista.
2. Repeti a chamada com clips diferentes a tentar perceber o problema,
   cada tentativa a sujar mais a pista de áudio 1 com fragmentos de
   áudio indesejados e a empurrar os gritos para posições erradas.
3. Entretanto tinha apagado TODOS os clips de vídeo da timeline
   (`Timeline:DeleteClips(vitems)`) para "limpar espaço" antes de
   recolocar -- isto **apagou também as alterações manuais do Nuno**
   feitas à mão no Inspector (zoom/keyframes num clip, corte/trim
   noutro), que não tinham sido guardadas/lidas por mim antes de
   apagar. **Não há undo pela API** -- isto foi uma perda real e
   irreversível de trabalho do Nuno.

**Causa raiz**: `AppendToTimeline` sem os campos `mediaType`/
`trackIndex`/`recordFrame` explícitos no dicionário de cada item tem
comportamento não fiável nesta versão -- nunca usar a forma simples
`{target}` para vídeo. A ferramenta MCP `place_clip` (que já define
estes campos) é o caminho correto e testado -- ver exemplos mais
acima neste ficheiro.

**Regras para nunca repetir isto**:
- **Nunca chamar `AppendToTimeline` sem `mediaType` explícito** (1 =
  vídeo, 2 = áudio) e sem `trackIndex`/`recordFrame`. Usar sempre a
  tool `place_clip`, não `resolve_eval` improvisado para isto.
- **Antes de apagar clips de uma timeline com `DeleteClips`, se há
  qualquer hipótese de o Nuno ter feito ajustes manuais no Inspector
  (zoom, trim, keyframes)**, perguntar primeiro em vez de assumir que
  é seguro apagar e recolocar. Nada disto é recuperável pela API.
- **Se uma colocação nova ficar sobreposta a clips existentes** (clip
  mais longo do que o que substitui), não apagar tudo às cegas --
  perguntar ao Nuno como quer resolver a sobreposição, já que ele
  pode ter trabalho manual nos clips à volta que não é visível pela
  API.

## Undo/Redo: sem método na API, resolvido com AppleScript (13/08/2026)

Confirmado: nenhuma versão da API do Resolve (nem a 16.2.8, nem a mais
recente documentada em `docs_original/`) expõe Undo/Redo por scripting.
É mesmo só interface (Cmd+Z / Cmd+Shift+Z).

**Resolvido sem computer-use**: `resolve_undo.py`/`resolve_redo.py`
enviam a tecla por AppleScript (`osascript` + `System Events keystroke`)
-- cego, sem screenshot, sem visão, custo de tokens desprezável
comparado com computer-use. Usado com sucesso 13/08/2026 para recuperar
trabalho manual do Nuno (zoom/keyframes, trim) que tinha sido apagado
por um erro meu (`Timeline:DeleteClips` em bloco -- ver entrada
"ERRO GRAVE" acima) sem alternativa nenhuma pela API.

**Requisito de sistema**: `System Events` precisa de permissão de
Acessibilidade (Definições do Sistema → Privacidade e Segurança →
Acessibilidade) para o processo que corre o script -- sem isto,
`osascript` falha com "não tem autorização para enviar toques em
teclas" (erro 1002). Concedido manualmente pelo Nuno nesta sessão,
para o processo "Claude" (havia dois listados, um já ligado e outro
não -- ligou os dois).

**Cuidado ao usar**: é um instrumento cego -- não sabe QUAL ação vai
desfazer, só "recua N passos" no histórico atual do Resolve. Ir um
passo de cada vez e confirmar o estado pela ponte entre cada um,
nunca disparar muitos de uma vez às cegas.

## `colorSpaceOutputToneMapping` não é alterável por API + material HLG novo do iPhone (14/08/2026)

O material mais recente do Nuno (iPhone, modo "HDR Vídeo") vem tagged
`color_transfer=arib-std-b67` (HLG) sobre `bt2020nc`, 10-bit -- diferente
do material mais antigo (H.264, `bt709`, 8-bit). O Resolve 16.2.8
**reconhece isto automaticamente** (`get_clip_property` devolve
`"Input Color Space": "Rec.2100 HLG"` sem intervenção manual), e o
projeto está em `colorScienceMode = davinciYRGBColorManaged` -- ou
seja, a transformação de espaço de cor HLG->Rec.709 já acontece.

**O que falta e não dá por API**: `colorSpaceOutputToneMapping` está a
`"none"` e **nenhum valor testado foi aceite** via
`Project:SetSetting("colorSpaceOutputToneMapping", v)` -- testados
"DaVinci", "Simple", "Saturation Compression", "Highlight Compression",
"Luminance", "Off", "None", "SDR", "HDR to SDR", todos devolveram
`false`. Sem tone mapping, os brilhos do HLG (que pode ir a ~12x o
branco de referência) cortam a direito em vez de comprimir suavemente
-- é isto que faz os brancos "rebentarem" quando se importa este
material novo, não é só o CDL/wheels errados.

**Contorno construído**: `hlg_to_sdr_normalize.py` (novo, em
`blackbridge/`) -- converte o clip para Rec.709 SDR normal
*antes* de entrar no Resolve, usando uma LUT 3D gerada em Python (EOTF
inverso HLG -> tonemap Reinhard -> OETF Rec.709), aplicada via
`ffmpeg -vf lut3d=...` (este Mac não tem `zscale`/`libplacebo`
compilado no ffmpeg do Homebrew, por isso nada de `zscale`/`tonemap`
nativo do ffmpeg). Depois de normalizado, o clip responde à mesma CDL
(`color_presets.py`, preset `georgy_rerberg_mirror`) tal como o
material antigo -- não devia ser preciso voltar a mexer nas wheels à
mão por clip.

**Limitação conhecida da ferramenta**: só corrige a curva de
transferência (tom), não faz remapeamento de gamute BT.2020->BT.709 --
aceitável para o tipo de material deste projeto (exteriores,
vegetação, asfalto), não é colorimetricamente exato.

## `Timeline:GetCurrentVideoItem()` não fiável logo após `set_current_timeline`; `DeleteRenderJob` não existe (14/08/2026)

- `ops.set_cdl` (via `color_presets.py`) assume `tl():GetCurrentVideoItem()`
  para saber a que clip aplicar -- falhou com "no current video item"
  numa timeline recém-criada por API (`create_timeline` +
  `set_current_timeline`), mesmo com um único clip lá dentro. Contorno:
  ir buscar o item diretamente por `tl:GetItemListInTrack("video", 1)[1]`
  e chamar `item:SetCDL(...)` nesse objeto, sem passar pelo conceito de
  "current video item".
- `project:DeleteRenderJob(job_id)` **não existe** nesta versão
  (`attempt to call method 'DeleteRenderJob' (a nil value)`) --
  `ops.delete_render_job` no Lua vai falhar sempre. Jobs antigos na fila
  não podem ser removidos individualmente por API.
- **`StartRendering()` sem argumentos renderiza a fila toda**, incluindo
  jobs antigos/obsoletos que não se conseguem apagar. Para renderizar só
  um job específico: `project:StartRendering(job_id)` **com o id como
  número simples** (ex.: `StartRendering(3)`), não como string nem como
  tabela (`StartRendering("3")` e `StartRendering({"3"})` foram testados
  primeiro e devolveram `false`). Confirmado a funcionar: render de 24s
  saiu completo (não caiu no bug do "1 frame só", já documentado acima --
  a combinação `append_clips` + vídeo real + CDL real continua a
  aplicar-se).

## `AddRenderJob` deriva MarkIn/MarkOut de um estado "item atual" instável -- quase causou sobrescrita de ficheiro (14/08/2026)

Em timelines de teste com **vários clips** (não um só), `project:AddRenderJob()`
tenta adivinhar o intervalo a renderizar a partir de algum estado interno de
"item/seleção atual" -- funciona bem **só** imediatamente a seguir a
`item:SetCDL(...)`, sem nenhuma chamada pelo meio. Confirmado a funcionar
duas vezes seguidas assim (`SetCDL` no item N -> `AddRenderJob()` logo a
seguir -> `MarkIn`/`MarkOut` corretos para esse item). Mas:

- Chamar `project:SetRenderSettings({MarkIn=..., MarkOut=...})` **não
  fiável** -- às vezes devolve `false` e não aplica nada, às vezes devolve
  `true` mas só a chave `CustomName` pega (não `MarkIn`/`MarkOut`).
- Depois de um `StartRendering()` completar, ou de várias chamadas
  `resolve_eval` entre o `SetCDL` e o `AddRenderJob`, o estado "atual"
  degrada -- `AddRenderJob()` seguinte veio com `MarkIn == MarkOut` (0
  frames) ou, pior, **com o intervalo de um item anterior mas o nome de
  ficheiro de outro job antigo reaproveitado**.
- **Quase incidente real**: um job saiu com `OutputFilename` igual a um
  render já feito e guardado (`15_estrada_reta_mirror_graded.mp4`), mas
  com `MarkIn`/`MarkOut` de um clip completamente diferente (63s em vez de
  140s) -- ao renderizar, **sobrescreveu o ficheiro certo no disco** antes
  de eu reparar. Recuperado porque o intermediário SDR normalizado ainda
  existia e deu para re-renderizar o job original (que continuava
  corretamente configurado na fila) -- mas podia não ter sido recuperável.

**Regra a partir de agora**: para qualquer timeline de teste com mais de um
clip, não confiar em `AddRenderJob()` a adivinhar o intervalo certo depois
da primeira vez. Path seguro e testado: criar uma timeline descartável
**só com o clip a renderizar** (`create_timeline` + `append_clips` de um
único clip), aplicar a CDL, e `AddRenderJob()` imediatamente a seguir --
nesse caso o intervalo é sempre a timeline inteira (`86400` até ao fim),
sem ambiguidade nenhuma. Confirmar sempre `OutputFilename` E
`MarkIn`/`MarkOut` do job antes de disparar `StartRendering`, nunca
disparar às cegas quando já houver mais de um job na fila.

## Processar áudio de um clip (EQ/preset/gain) por código -- não existe, confirmado a fundo (16/08/2026)

Buraco completo, não parcial -- testado em três frentes diferentes antes
de desistir, a pedido do Nuno ("regista para ninguém ter de testar outra
vez"):

1. **`ApplyFairlightPresetToCurrentTimeline(name)` / `GetFairlightPresets()`**
   (`Project`) -- existem na documentação (`resolve_scripting_api.txt`),
   mas são de uma versão mais recente do Resolve. Testado ao vivo contra
   esta 16.2.8: `proj.ApplyFairlightPresetToCurrentTimeline` e
   `proj.GetFairlightPresets` são ambos `nil`. Não existem nesta versão.
2. **Procura no documento inteiro** por `EQ`, `equalizer`, `compressor`,
   `AudioFX`, `InsertFx`, `Plugin`, `Preset` associados a áudio --
   zero resultados relevantes em qualquer versão documentada (não é só
   limite da 16.2.8, é um buraco na API de scripting do Resolve como um
   todo, em todas as versões cobertas pela doc).
3. **`TimelineItem:GetProperty`/`SetProperty`** -- testado ao vivo num
   item real de uma timeline (`GetProperty("Volume")`,
   `SetProperty("Volume", ...)`, também tentado com `Pan`, `Pitch`, `EQ`,
   `Gain`, `AudioGain`, `ClipVolume`): **os métodos `GetProperty` e
   `SetProperty` nem sequer existem no objeto `TimelineItem` desta
   versão** (`nil` ao chamar). Nem as propriedades mais básicas de áudio
   (volume, pan, pitch) são scriptáveis aqui, não só EQ/presets
   complexos. (Nota: `ops.set_item_property` no `resolve_bridge.lua`
   assume que `SetProperty` existe -- fica confirmado que essa op falha
   sempre nesta versão para propriedades de áudio; não gastar tempo a
   tentar usá-la para isto.)

## Fila de render acumula jobs entre sessões, sem forma de limpar por código (16/08/2026)

`DeleteRenderJob` **não existe** nesta versão (`nil` ao testar) -- mesma
categoria de buraco que `SetProperty`/`ApplyFairlightPresetToCurrentTimeline`.
A fila (`GetRenderJobList`) acumula jobs de sessões antigas, de projetos e
timelines diferentes, e nada os remove automaticamente -- chegou a 11 jobs
nesta sessão, todos de trabalho anterior, bloqueando novos renders (o motor
processa a fila em ordem, por isso jobs antigos com caminhos/timelines que já
não existem ficam à frente dos novos). **Só o utilizador consegue limpar,
na página Deliver (selecionar, Remove).** Ver `check_render_queue.py` --
correr sempre antes de enfileirar um render novo; avisa se a fila estiver
com 10+ jobs (11 é o máximo observado na prática, não documentado como
limite oficial).

## Regra permanente: ffmpeg é último recurso, não primeira escolha (16/08/2026)

O Nuno foi explícito: o objetivo do BlackBridge é trabalhar **dentro** do
Resolve, como uma pessoa trabalharia -- ffmpeg por fora só quando
genuinamente não há outra via (confirmado e testado, não suposição). A
ordem correta continua a ser a do `CLAUDE.md` (API original → nova tool →
computer-use como último recurso absoluto), mas dentro de "nova tool":
preferir sempre que a tool opere através do próprio Resolve
(`resolve_eval`, `SetCDL`, render pelo motor do Resolve) antes de recorrer
a processar o ficheiro por fora com ffmpeg. `apply_cdl_video.py` (LUT 3D
via ffmpeg) foi construído como contorno de emergência para a fila de
render bloqueada acima -- não é o caminho preferido, é o que sobrou depois
de confirmado que o caminho nativo estava mesmo bloqueado nesse momento.

**Conclusão**: não há forma de processar áudio de um clip (volume, pan,
pitch, EQ, compressor, presets do Fairlight) por código nesta versão,
nem parcial nem completa. A solução ficou ser processamento externo --
ver `preset_clip_audio.py` (aplica presets de `audio_presets.py` a
qualquer clip, vídeo ou áudio, num comando só) -- que produz o resultado
sonoro equivalente, mas como ficheiro novo, não como efeito não-destrutivo
dentro do Resolve. Isto é o teto real desta máquina, não falta de
tentativa.

## Reverb/delay no Fairlight: confirmado que ffmpeg por fora é a ÚNICA solução (22/08/2026)

Pedido concreto: aplicar reverb + delay pesados aos dois sons dos gritos
(`scream_hotel_window.wav`, `scream_hotel_window_distante.wav`) para a
sequência de sonho. Não há atalho nenhum aqui -- é exatamente o buraco já
documentado acima ("Processar áudio de um clip... não existe, confirmado
a fundo"), reconfirmado na prática: sem `SetProperty`/`GetProperty` em
`TimelineItem`, sem presets do Fairlight por API, não há absolutamente
nenhuma via nativa para reverb/delay nesta versão. **ffmpeg por fora é a
única solução que existe, não uma entre várias** -- registar isto sempre
que o tema voltar, para não se gastar tempo a reprocurar um caminho nativo
que já se sabe não existir.

Ferramenta nova: `dream_reverb.py` -- como não há `afreeverb` neste build
de ffmpeg, o reverb é simulado com uma "nuvem" densa de `aecho` (vários
delays curtos em paralelo) encadeada com uma segunda `aecho` de cauda
longa, e um `lowpass` no fim para dar o ar "abafado/debaixo de água" que
se quer num sonho. Dois presets (`mild`/`heavy`). Resultado sai sempre
como ficheiro novo em `~/Downloads` (nunca em `/tmp`/scratchpad, regra já
conhecida), pronto para o Nuno arrastar para a timeline à mão -- nunca
importado automaticamente para o Media Pool sem ele pedir.

## Fusion: o bug de "valores não pegam" tem workaround real -- editar o `.comp` em disco (22/08/2026)

Contexto: já estava documentado (ver nota mais recente no histórico desta
sessão, no worktree da transição drone) que atribuir valores escalares
via API ao vivo (`tool.Delay = 8`, `merge.Blend = 0.35`) não tem efeito
nenhum no render final, apesar do grafo de nós ficar bem montado
(`AddTool`, ligar `Input`s). Hoje encontrámos a causa provável e um
contorno que **funciona de facto**, confirmado visualmente pelo Nuno no
Inspector da página Fusion (Merge1 a mostrar `Blend = 0.35` a pegar, e a
imagem no visor com o duplo-exposição/fantasma esperado do eco temporal).

**O que muda**: em vez de atribuir o valor ao objeto Lua ao vivo
(`tool.Delay = 8`), gerar/editar o **ficheiro `.comp` em disco** (texto
simples, sintaxe de tabela Lua -- ver estrutura completa mais abaixo) e
carregá-lo com `TimelineItem:ImportFusionComp(path)`. Passos confirmados
a funcionar, por ordem:

1. `item:AddFusionComp()` -- cria a composição vazia (`MediaIn1 ->
   MediaOut1`), como já se sabia que funcionava.
2. `comp:AddTool("TimeSpeed", -1, -1)` / `comp:AddTool("Merge", -1, -1)`
   + ligar `Input`s (`ts.Input = mediaIn`, `merge.Background = mediaIn`,
   `merge.Foreground = ts`, `mediaOut.Input = merge`) -- construir o
   grafo ao vivo continua fiável, isso nunca foi o problema.
3. `item:ExportFusionComp(path, 1)` -- exporta a composição atual para
   texto. **Não** tentar atribuir os valores escalares aqui ainda.
4. Editar o ficheiro de texto exportado à mão/por script, acrescentando
   a linha do valor dentro do bloco `Inputs = { ... }` da ferramenta
   certa, ex.:
   ```
   TimeSpeed1 = TimeSpeed {
       Inputs = {
           Delay = Input { Value = 8, },
           Input = Input { SourceOp = "MediaIn1", Source = "Output", },
       },
   },
   ```
   e o mesmo para `Blend = Input { Value = 0.35, },` dentro de `Merge1`.
5. `item:ImportFusionComp(path)` -- recarrega a composição editada para
   o mesmo item da timeline.
6. Confirmado por round-trip (`ExportFusionComp` outra vez a seguir):
   os valores `Delay=8`/`Blend=0.35` **persistem** desta vez -- ao
   contrário da escrita ao vivo, que nunca aparecia na releitura.
7. Confirmado visualmente por render + Inspector: o efeito aparece mesmo
   no vídeo final, não é só o texto do ficheiro a mudar.

**Porquê isto funciona e a escrita ao vivo não**: hipótese (não
confirmada a fundo) -- a escrita `tool.Param = valor` pode estar a cair
num objeto proxy que não propaga para o motor de render sem um passo de
"commit"/refresh que a API desta versão não expõe, enquanto
`ImportFusionComp` faz o Resolve reconstruir a composição inteira a
partir do zero a partir do texto, o que força esse commit por
construção.

**Cuidados a ter, aprendidos ao testar** (para não repetir os mesmos
erros):
- A indentação do ficheiro `.comp` exportado é com **tabs**, não 4
  espaços -- editar por substituição de string exata, não confiar em
  reindentar à mão.
- `AddRenderJob()`/`StartRendering()` sem um id numérico real (`true` em
  vez de um número) **renderiza a fila toda**, incluindo jobs antigos de
  timelines já apagadas -- por pouco não sobrescreveu ficheiros em
  `~/Downloads` com nomes iguais aos de clips originais (`1234.mp4`,
  `sonho1.mp4`). Confirmar sempre o id do job antes de `StartRendering`,
  igual à regra já documentada mais acima para `AddRenderJob`.
- Timeline de teste descartável, um único clip -- mesmo padrão seguro já
  usado noutros testes de render.

**Veredito atualizado para o BlackBridge**: Fusion **é** controlável por
código com efeito real nesta versão, incluindo valores de parâmetros --
só não pelo caminho óbvio (atribuição direta ao vivo). O caminho fiável é
sempre: montar o grafo ao vivo -> exportar -> editar o texto -> reimportar
-> (opcional) exportar de novo para confirmar. Ainda por fazer: uma
ferramenta genérica (`fusion_set_param.py` ou semelhante) que empacote
estes 5 passos para qualquer par ferramenta/parâmetro, em vez de repetir
o processo à mão sempre que for preciso.

## Colar clips no fim de uma timeline sem mexer no resto: confirmado outra vez, mais um bug pequeno encontrado (22/08/2026)

Pedido concreto: juntar o render do nó Fusion complexo
(`greenhill_fusion_complex_v1.mov`) ao fim da `Filme_Principal`, sem tocar
em nada dos 14 clips já lá. Confirma-se de novo a regra já documentada
acima ("ERRO GRAVE... AppendToTimeline sem parâmetros explícitos"): a
forma segura é sempre `MediaPool:AppendToTimeline({{ mediaPoolItem = c,
recordFrame = X, trackIndex = 1, mediaType = 1 }})`, nunca a forma
simples `{clip}`. Usado assim, resultou perfeito -- os 14 clips
anteriores ficaram bit a bit iguais, o novo entrou exatamente a seguir ao
último (`recordFrame` = fim do último clip), sem sobreposição.

**Bug pequeno encontrado na tool `place_clip`/op `append_clip_range`**:
o `find_clip(name)` usado por essa op só procura na pasta raiz (Master)
do Media Pool, não recursivamente -- se o clip estiver dentro de uma bin
(ex.: `GreenHill_Cortes`), a tool falha com "clip not found" mesmo o
clip existindo. Contornado desta vez com uma busca recursiva ad-hoc por
`resolve_eval`, igual à usada em `list_bin_media`/`move_clip_to_bin`
(ver entrada de 22/08 mais acima). **Por corrigir na próxima sessão**:
trocar o `find_clip` usado em `ops.append_clip_range` (e possivelmente
outras ops que ainda usam a versão só-raiz, ex. `ops.rename_clip`,
`ops.get_clip_property`, `ops.delete_clips`) pela versão recursiva
`find_clip_anywhere` já existente no ficheiro, para não repetir este
contorno manual sempre que o clip não estiver na Master.

## `grain.py`: dois bugs reais encontrados e corrigidos (27/08/2026)

**Bug 1 -- gerador de ruído infinito nunca termina sozinho**: usar
`color=gray:size=...` como fonte da textura de grão cria um stream
**infinito** (sem duração própria). Sem `-shortest` como opção de saída
do ffmpeg, o `blend` continua a produzir frames enquanto o gerador
infinito "viver" -- ou seja, para sempre, mesmo depois do vídeo real já
ter acabado. Isto travou a máquina a sério (ventoinhas no máximo,
processo a mais de 700% CPU, gerou um ficheiro de mais de 10GB para um
clip de 4 segundos) antes de ser detetado e morto à mão. **Sempre que
um filtro usar uma fonte gerada (`color=`, `testsrc=`, etc.) ao lado de
um input real, `-shortest` é obrigatório**, não opcional -- adicionar
por hábito, não só quando dá para reparar que faltou.

**Bug 2 -- o truque de "encolher e ampliar com vizinho mais próximo"
(bom para névoa) faz blocos quadrados no grão, não textura**: a mesma
técnica usada em `night_flashlight.py`/`ground_fog.py` para gerar
manchas grandes e suaves (gerar pequeno, ampliar com `flags=neighbor`)
resultou, aplicada ao grão, num efeito visivelmente artificial -- "não
parece película nenhuma", nas palavras do Nuno. Confirmado ao comparar
lado a lado com uma imagem real de grão 35mm ampliado (textura fina,
sub-pixel, sem nenhuma estrutura de bloco visível). **Corrigido**:
gerar o ruído já à resolução final (sem encolher/ampliar) e controlar o
tamanho do grão com um `gblur` ligeiro (sigma baixo, 0 a ~0.7) em vez do
truque de escala -- fica fino e orgânico em vez de blocado, para
qualquer tamanho de "grão" pedido.

**Lição geral**: o mesmo truque de otimização não serve para tudo --
névoa e grão parecem parecidos ("textura de ruído difusa por cima da
imagem") mas o resultado visual aceitável é muito diferente (manchas
grandes e suaves vs. pontos finíssimos e sem estrutura), por isso vale
sempre a pena confirmar contra uma referência real antes de assumir que
uma técnica que resultou noutro contexto serve outra vez sem alteração.

## FASE 0 — mapa completo das capacidades de TIMELINE por API (29/08/2026)

Sondagem read-only sistemática (`_phase0_probe.py` / `_phase0_probe2.py`)
contra o Resolve real, na timeline `Homem_Livro_Cafe`, clip `IMG_0464.MOV`.
Objetivo: parar de descobrir os limites da timeline aos poucos e ter a
lista definitiva. `getmetatable(obj).__index` é userdata nesta versão — não
dá para enumerar métodos, só sondar nomes conhecidos um a um.

### Ao nível do TimelineItem (clip já na timeline)

**NÃO EXISTEM (nunca mais tentar):**
- `SetProperty` / `GetProperty` — **não existem de todo.** Isto fecha a
  questão do "Inspector por API": ZoomX/ZoomY/Pan/Tilt/RotationAngle/
  AnchorPoint/Pitch/Yaw/Crop*/Opacity/CompositeMode/DynamicZoomEase/
  Distortion/Scaling — **nada disto é acessível**. O painel Transform do
  Inspector é genuinamente inalcançável por código nesta versão.
- `GetTransform` / `SetTransform` — não existem.
- `SetStart` / `SetEnd` / `SetLeftOffset` / `SetRightOffset` — não existem.
  **Não há como aparar / fazer slip / roll / redimensionar um clip que já
  está na timeline.** (Os *getters* `GetLeftOffset`/`GetRightOffset` esses
  existem e funcionam.)
- `GetNumNodes` ao nível do item — não existe (⇒ o op `get_num_nodes` da
  ponte, que faz `GetCurrentVideoItem():GetNumNodes()`, está partido).
- `GetSourceStartFrame`/`GetSourceEndFrame`/`GetSourceStartTime`/
  `GetSourceEndTime` / `GetSourceMediaHandles` / `GetLinkedItems` — não existem.

**EXISTEM e funcionam:**
- Leituras de posição: `GetName`, `GetStart`, `GetEnd`, `GetDuration`,
  `GetLeftOffset`, `GetRightOffset`.
- **Fusion por clip**: `AddFusionComp`, `ImportFusionComp`, `ExportFusionComp`,
  `GetFusionCompByIndex`, `GetFusionCompNameList`, `GetFusionCompCount`
  (=0 no clip testado). **É a ÚNICA alavanca por API para efeito visual /
  movimento / zoom por clip.**
- Takes: `AddTake`, `GetTakesCount`, `SelectTakeByIndex`, `FinalizeTake`.
- Versões de cor: `AddVersion`, `GetVersionNameList`, `LoadVersionByName`,
  `RenameVersionByName`, `DeleteVersionByName`, `GetCurrentVersion` (este
  último afinal devolveu nil — confirmar).
- Cor: `SetCDL`, `SetLUT`, `CopyGrades`.
- `SetClipEnabled` / `GetClipEnabled` — ligar/desligar um clip.
- `SetClipColor`, `AddFlag`/`GetFlagList`/`ClearFlags`, `AddMarker`/`GetMarkers`.

### Ao nível da Timeline

**NÃO EXISTEM:**
- `Export` — **não existe.** Nem `project:Export`, nem `ExportAAF`, nem
  `ExportCurrentFrameAsStill`. ⇒ o op `export_timeline` da ponte
  (`t:Export(path, tipo)`) está partido. Exportar FCPXML/AAF/EDL só pela
  UI (File ▸ Export ▸ Timeline). *Importar* esse sim funciona
  (`MediaPool:ImportTimelineFromFile`), portanto o round-trip
  "exporta FCPXML → edita XML em Python → reimporta" só é possível com o
  passo de exportação feito à mão pelo Nuno.
- `SetCurrentTimecode` / `GetStartTimecode` / `SetStartTimecode` — não
  existem (mover o playhead por API continua impossível). **`GetCurrentTimecode`
  esse EXISTE** (devolveu "01:01:20:06") — dá para *ler* o playhead.
- `GetSetting` / `SetSetting` — não existem (confirma nota anterior).
- `InsertTitleIntoTimeline`, `InsertFusionTitleIntoTimeline`,
  `InsertGeneratorIntoTimeline`, `InsertFusionGeneratorIntoTimeline` —
  **nenhum existe.** ⇒ os ops `insert_title` / `insert_fusion_title` /
  `insert_generator` / `insert_fusion_generator` da ponte estão TODOS
  partidos nesta versão.
- `CreateCompoundClip`, `CreateFusionClip` — não existem.
- `DuplicateTimeline`, `GetUniqueId` — não existem (confirma).
- `GetMarkInOut` / `SetMarkInOut` / `ClearMarkInOut` — não existem (confirma).
- `GetTrackEnable` — não existe (só o setter `SetTrackEnable`).

**EXISTEM e funcionam:**
- `AddTrack`, `DeleteTrack`, `SetTrackEnable`, `SetTrackName`, `GetTrackName`,
  `GetTrackCount`, `GetItemListInTrack`, `GetItemsInTrack`.
- `SetTrackLock` / `GetIsTrackLocked` (nomes reais — NÃO `SetTrackLockState`).
- `AddMarker`, `GetMarkers`.
- `GetCurrentClipThumbnailImage` (visão), `ApplyGradeFromDRX`, `SetClipsLinked`.

### Conclusão prática — o que a BlackBridge PODE fazer a uma timeline

1. Colar clips no fim (`AppendToTimeline`), com in/out + `recordFrame` +
   `trackIndex` (mas `recordFrame` em zona ocupada corrompe — nota antiga).
2. Adicionar/remover/renomear/ativar/bloquear pistas.
3. Adicionar/ler/apagar marcadores.
4. Ligar/desligar clips individuais.
5. Aplicar CDL/LUT/grade .drx por clip; gerir versões de cor.
6. **Adicionar/importar/exportar uma composição Fusion por clip** — única
   via por API para efeito visual/zoom por clip.
7. Gerir takes por clip.
8. *Ler* (não pôr) timecode do playhead, posições/durações/offsets de clips.
9. Importar uma timeline de um ficheiro FCPXML/AAF/EDL/OTIO em disco.

### O que NÃO dá por API ao vivo (só UI ou round-trip por ficheiro)

- Mover o playhead.
- Inserir seja o que for numa posição específica (títulos, geradores, clips
  a meio da timeline).
- Aparar / slip / slide / roll / redimensionar clips já colocados.
- Transform / zoom / pan / crop / opacidade / composite — tudo o que está
  no painel Transform do Inspector.
- Criar compound clips ou Fusion clips.
- Duplicar ou apagar timelines.
- Exportar uma timeline para ficheiro.

### Rota para os zooms (ex.: homem do café) — a decidir na Fase 1

- **A) Comp Fusion por clip** (`AddFusionComp` / `ImportFusionComp`): um nó
  Transform a fazer o push-in. Dúvida: a nota de 27/08 diz que a ligação a
  splines de animação desaparece ao reimportar — falta testar se um
  Transform com Size animado se comporta melhor que o caso da máscara de
  névoa. Valores estáticos sobrevivem; keyframes talvez não.
- **B) "Cozer" o zoom num ficheiro novo** (ffmpeg / `organic_zoom.py`) e
  pôr esse na timeline — foi exatamente o que era o `IMG_0464_ease.mov`.
  Robusto e reproduzível, mas é render achatado, não ajustável depois no
  Resolve. Regra do projeto: ffmpeg é último recurso — testar a via A a
  sério primeiro.

## FASE 1 — zoom animado por expressão Fusion sobrevive ao round-trip (29/08/2026)

Objetivo: validar a Rota 2a da `ESTRATEGIA_TIMELINE.md` — um nó Transform
dentro de um comp Fusion, com o zoom feito por **expressão** (string) em vez
de keyframes/spline, sobrevive a `AddFusionComp` → `ExportFusionComp` →
`ImportFusionComp`? (A falha de 27/08 foi com modificadores de spline.)

Script: `_phase1_fusion_expr.py`. Testado no clip `IMG_0464.MOV` da timeline
`Homem_Livro_Cafe`.

### Falhas pelo caminho (e como se resolveram)

1. **1ª tentativa criava uma timeline `_teste_fase1` a partir do clip** e
   falhava com "IMG_0464.MOV nao esta no root do Media Pool". Causa: o
   helper `find_clip` da ponte (`resolve_bridge.lua`) só percorre
   `GetRootFolder():GetClipList()` — não é recursivo, e o clip está numa
   bin. **Resolução**: não criar timeline nova; correr o teste diretamente
   no item que já está na timeline (`GetItemListInTrack("video",1)[1]`),
   que dá o TimelineItem sem precisar de procurar no Media Pool.
   → TODO: dar à ponte um `find_clip` recursivo (há `find_folder`
   recursivo, falta o de clips).

2. **Rotina de limpeza tinha erro de sintaxe Lua**
   (`it:GetFusionCompNameList and ...` — não se pode encadear `and` a
   seguir a uma chamada de método assim). Sem impacto no resultado, só
   deixou o comp de teste por remover até ser tratado à parte.

3. **`it:DeleteFusionCompByName("Composition 1")` devolve `false`** e não
   remove nada. `DeleteFusionCompByIndex` / `DeleteFusionComp` /
   `RenameFusionComp` / `RenameFusionCompByKeyName` **não existem** ao
   nível do item nesta versão. Parece não haver forma de apagar o último
   (único) comp de um clip por API. **Resolução prática**: neutralizar o
   comp para passthrough — apagar o(s) nó(s) de efeito e religar
   `MediaIn1 → MediaOut1` direto (`tool:Delete()` + `mo:ConnectInput`).
   O contentor "Composition 1" continua no clip (ícone de Fusion visível)
   mas sem efeito nenhum. Remoção total do comp só pela UI (página Fusion,
   botão direito no nó → Delete; ou botão direito no clip na Edit).

### Resultado — FUNCIONA

- `it:AddFusionComp()` devolve um `Composition` vivo (userdata).
- Comp novo já traz `MediaIn1` e `MediaOut1`. `fcomp:AddTool("Transform",
  x, y)` cria o nó (nome automático `Transform1`).
  `tool:ConnectInput("Input", outro)` liga.
- **Expressão**: `xf.Size:SetExpression("1.0 + (time/300)*0.25")` —
  `GetExpression()` devolve a string logo a seguir.
- `it:ExportFusionComp(path, 0)` escreve um `.comp` (~10 KB) que contém
  literalmente `Size = Input { Expression = "1.0 + (time/300)*0.25", }`.
- **`it:ImportFusionComp(path)` traz tudo de volta e a expressão continua
  intacta**: `GetExpression()` pós-reimport → `"1.0 + (time/300)*0.25"`.
  Lista de nós preservada: `MediaIn1`, `Transform1`, `MediaOut1`.

Nota: `xf:GetInput("Size")` devolve `0` quando há expressão — é esperado
(o valor estático é ignorado enquanto a expressão manda). Ler o valor real
implica avaliar o comp num frame.

### Por confirmar (Fase 2, não bloqueia)

Que a expressão **renderiza mesmo** movimento na timeline (não só que
persiste nos dados). Verificar avaliando o Transform em frames diferentes
ou renderizando 2-3 frames do clip.

### Conclusão para a estratégia

Rota 2a **validada como via principal** para zoom/pan/reenquadramento
animado por clip: 100% autónoma (sem ffmpeg, sem passo manual do Nuno),
ajustável mudando um número na expressão. É assim que se vai refazer o
`IMG_0464_ease.mov` (Fase 2).

## FASE 2 — op `apply_fusion_zoom` (zoom/pan animado por clip, autónomo) (29/08/2026)

### Verificação prévia: a expressão RENDERIZA movimento

`xf:GetInput("Size", t)` (com argumento de tempo) avalia a expressão nesse
frame. Amostragem de uma rampa smoothstep 1.0→1.6 em 300 frames:
`t=0 → 1.0`, `t=75 → 1.094`, `t=150 → 1.30`, `t=225 → 1.506`, `t=300 → 1.6`.
Easing confirmado (lento a entrar, lento a sair). A expressão é avaliada
pelo motor do Fusion, não é só texto guardado.

### A op

`resolve_bridge.lua` → `ops.apply_fusion_zoom` (+ tool MCP `apply_fusion_zoom`
em `server.py`). Mete um nó `Transform` num comp Fusion do clip, com
`Transform.Size` (e opcionalmente `Transform.Center` X/Y) animado por
**expressão** — sobrevive ao round-trip export/import, ao contrário de
keyframes/splines nesta versão.

Args: `clip_name` (procura em todas as pistas de vídeo) **ou**
`track_type`/`track_index`/`item_index`; `from` (1.0), `to` (1.3),
`ease` (`smooth` default | `linear` | `in` | `out`), `start_frame` (0),
`duration` (default = comprimento do clip), `center_from`/`center_to`
(`{x=..,y=..}`, 0..1, para pan durante o zoom).

Construção interna:
- `it:GetFusionCompCount()>0` → reutiliza `GetFusionCompByIndex(1)`; senão
  `it:AddFusionComp()`.
- `fc:Lock()`; apaga `Transform1` anterior se existir (re-aplicável);
  `fc:AddTool("Transform", ...)`; liga `MediaIn1 → Transform1 → MediaOut1`.
- `xf.Size:SetExpression(<rampa>)`. `fc:Unlock()`.
- Rampa: `x = max(0,min(1,(time-S)/D))`, depois
  smooth `x*x*(3-2*x)` | in `x*x` | out `1-(1-x)*(1-x)` | linear `x`.
  `Size = from + (to-from)*ease(x)`.

### Refazer o `IMG_0464_ease.mov` — FEITO por esta via

Em vez de um ficheiro renderizado (o `_ease.mov` que se perdeu na limpeza
de cache), o zoom passou a viver no próprio clip `IMG_0464.MOV` da timeline
`Homem_Livro_Cafe`:
- push-in suave `from=1.0 to=1.18`, `ease=smooth`, ao longo dos 495 frames
  do clip. Amostras: `1.0 → 1.028 → 1.090 → 1.152 → 1.18`.
- Expressão gravada no Size:
  `1 + (1.18-1)*(max(0,min(1,(time-0)/495))*max(0,min(1,(time-0)/495))*(3-2*max(0,min(1,(time-0)/495))))`
- **Ajustar a força**: mudar só o `1.18` (o `to`). Reaplicar a op
  sobrepõe o Transform anterior, não acumula.
- Nada de ffmpeg, nada de ficheiro externo, nada de passo manual do Nuno.
  O `IMG_0464_ease.mov` offline na timeline pode agora ser removido — o
  efeito está no clip original.

### Pendências / limites conhecidos

- Não há como **apagar** o contentor do comp por API (só passthrough ou
  UI) — ver FASE 1.
- Pan (`Transform.Center` por expressão de componente `.X`/`.Y`) está no
  código mas ainda **não testado** — a próxima vez que se precisar de pan,
  confirmar que `xf.Center.X:SetExpression(...)` pega nesta versão.
- Falta ver o resultado a mexer no preview (o Nuno confirma a olho).

## FASE 2 (cont.) — dolly virtual por Point() e reconstrução do café (29/08/2026)

### Center animado: sub-chaves .X/.Y NÃO existem; usar Point()

`xf.Center.X:SetExpression(...)` / `xf.Center.Y` → `attempt to index field
'X' (a nil value)`. Nesta versão o Center é um input de ponto sem
sub-chaves acessíveis. **Solução**: uma expressão única no próprio Center
com o construtor `Point()`:
`xf.Center:SetExpression("Point(<x_expr>, <y_expr>)")`.
Confirmado: avalia por frame (`GetInput("Center", t)` → `{x,y,0}`) **e**
sobrevive ao round-trip `ExportFusionComp`/`ImportFusionComp` — tanto o
`Point()` do Center como a expressão do Size ficam intactos.

Convenção da janela visível sobre a fonte (Transform Center):
`X > 0.5` → janela para a esquerda; `Y > 0.5` → janela para baixo.

### `AddFusionComp()`: handle imediato dá MediaOut1 nil

Logo a seguir a `local fc = it:AddFusionComp()`, `fc:FindTool("MediaOut1")`
devolveu `nil` (embora `fc:GetToolList()` mostrasse MediaIn1/MediaOut1).
`it:GetFusionCompByIndex(1)` dá um handle que funciona. **Regra**: depois de
`AddFusionComp`, voltar a buscar o comp por `GetFusionCompByIndex` antes de
mexer nele.

### Não há como escolher nem apagar o comp ativo

Um clip pode acumular vários comps ("Composition 1", "Composition 2", ...).
`DeleteFusionCompByName` devolve `false`; `LoadFusionComp` /
`GetFusionCompName` / `SetFusionComp` **não existem**. Não se sabe por API
qual comp o Resolve renderiza. **Workaround**: escrever o MESMO movimento em
TODOS os comps do clip (`for i=1,GetFusionCompCount()`), assim qualquer que
seja o ativo mostra o efeito. Remover comps a mais só pela UI.

### Reconstrução dos dois planos do café (o trabalho perdido de ontem)

Contexto: os dois clips com movimento de ontem eram ficheiros renderizados
(`IMG_0464_ease.mov`, `IMG_0465_vertical2.mov`) que se perderam na limpeza
de cache. Nunca houve receita escrita. Refeitos como comps Fusion nos
**originais** (que estão online na `Homem_Livro_Cafe`):

- **Constrangimento**: `IMG_0464.MOV` / `IMG_0465.MOV` são **1920x1080**
  numa timeline **1920x1080** — zero margem de zoom sem amolecer. Por isso
  "o máximo que dava" era mesmo pouco. Zooms mantidos <= ~1.32.
- **IMG_0464** (frontal, homem à esq., mão na cabeça; mesa com objetos ao
  centro-baixo): push-in `size 1.15 → 1.32` + dolly vertical da cabeça
  para a mesa, `Center (0.60,0.40) → (0.53,0.66)`, ease smooth, sem hold.
- **IMG_0465** (perfil, homem à dir., pensa e depois escreve no livro ao
  centro-baixo): **sem zoom visível** — `size` fixo `1.30` — + dolly da
  cara para o livro, `Center (0.42,0.42) → (0.52,0.62)`, `hold = 0.35`
  (fica parado o primeiro terço, depois move). Escrito nos 2 comps do clip.
- Os 2 renders offline (`IMG_0464_ease.mov`, `IMG_0465_vertical2.mov`)
  ficaram **desativados** (`SetClipEnabled(false)`) na timeline — o Nuno
  apaga-os à mão se aprovar os novos. Projeto gravado (`save_project`).
- **Ajuste por voz**: mudar `size_to` (força do zoom), os pontos de
  `center_from`/`center_to` (enquadramento), `hold` (quando arranca o
  movimento). Reaplicar sobrepõe.

### Op atualizada

`ops.apply_fusion_zoom` reescrita: `ramp_expr` com `hold`, Center por
`Point()`, escreve em todos os comps, re-busca o handle do comp. Tool MCP
`apply_fusion_zoom` com args `size_from/size_to/ease/duration/hold/
center_from/center_to`. Requer reiniciar a ponte para ficar ativa.

## FASE 2 (cont. 2) — reconstruir a timeline A/B e o gap que a API não fecha (29/08/2026)

O Nuno confirmou que **o zoom exagerado (2.5x) por comp Fusion aparece
mesmo no visor** — a Rota 2 renderiza, o problema anterior era estar a ver
o clip errado + movimento subtil. Pediu a timeline `Homem_Livro_Cafe` como
A/B: `original 1 → com movimento 1 → original 2 → com movimento 2`.

### Erros pelo caminho

1. **Apliquei os comps nos clips ORIGINAIS do Nuno na timeline**, não em
   cópias. Erro de método. Repostos por neutralização (apagar Transform1,
   religar MediaIn1→MediaOut1, export+reimport). **Regra**: testes de efeito
   vão sempre para clips-cópia ou timeline duplicada, nunca nos originais.

2. **`AppendToTimeline` com `startFrame/endFrame` explícitos cortou os clips
   a 0.8×** (495→396, 468→374). A fonte é 24fps numa timeline 30fps
   (`MEDIA_SRC_FRAME_RATE=24`, mas `GetClipProperty("FPS")` diz 30). Os
   originais do Nuno afinal usavam o **clip inteiro** (sem in/out) — anexar
   sem `startFrame/endFrame` devolve o comprimento certo (495/468).

3. **`AppendToTimeline` tem "marca de água": anexa sempre depois da posição
   final MAIS ALTA que a timeline já teve, mesmo depois de `DeleteClips`.**
   Cada ciclo apagar+anexar empurrou o início ~1500 frames para a frente.
   `recordFrame` explícito numa timeline recém-esvaziada **falhou
   silenciosamente** (anexou 0 clips). Resultado: os 4 clips ficaram certos
   e contíguos, mas com um **gap de 3466 frames no início** que **não há
   como fechar por API** (não há "close gap"/ripple-delete de gap). O Nuno
   fecha à mão: clicar no espaço vazio no início da pista → Delete.

4. **`it:AddFusionComp()` devolve um handle cujo `FindTool("MediaIn1")` é
   nil** logo a seguir. Solução: após `AddFusionComp`, esperar ~0.5s e
   re-buscar sempre por `GetFusionCompByIndex(c)` com retry até
   `FindTool("MediaIn1"/"MediaOut1")` devolver não-nil (até ~15 tentativas
   com sleep 0.3s). Ligar com `xf.Input:ConnectTo(mi.Output)` /
   `mo.Input:ConnectTo(xf.Output)` (não `ConnectInput`).

### Passo que faltava e agora está confirmado: commit por export+reimport

Construir o comp ao vivo (AddTool + ConnectTo + SetExpression) **não chega**
para o Resolve renderizar — é preciso `it:ExportFusionComp(P,0)` seguido de
`it:ImportFusionComp(P)` logo a seguir, no mesmo item. Isto bate certo com
a descoberta de 22/08 (edição de `.comp` + reimport). A op
`apply_fusion_zoom` tem de fazer sempre este commit no fim.

### Estado final da timeline

`Homem_Livro_Cafe`, 4 clips contíguos: `IMG_0464.MOV` (limpo) →
`IMG_0464.MOV` (zoom 1.15→1.32 + dolly cabeça→mesa) → `IMG_0465.MOV`
(limpo) → `IMG_0465.MOV` (size 1.30 fixo + dolly cara→livro, hold 35%).
Gap de 3466 frames no início por fechar à mão. Projeto gravado.

## FASE 2 (cont. 3) — plano cortado ao meio, sem repetição (29/08/2026)

Estrutura pedida pelo Nuno para a `Homem_Livro_Cafe`: cada plano cortado
ao meio — 1ª metade normal, 2ª metade com o zoom — para a sequência não
repetir o plano inteiro duas vezes.

- 4 clips: IMG_0464 [0..309 src] limpo · IMG_0464 [310..618 src] zoom ·
  IMG_0465 [0..292 src] limpo · IMG_0465 [293..584 src] zoom.
  Fonte 24fps→timeline 30fps: `endFrame` em frames de fonte, dur de saída
  ≈ nº-frames-fonte × 0.8. Metades → dur 248/247/234/233.
- **`mediaType=1` no clipInfo do `AppendToTimeline` NÃO é respeitado** —
  vieram 4 clips de áudio na mesma. Apagar sempre o áudio a seguir
  (`GetItemListInTrack("audio",ti)` + `DeleteClips`).
- **Gap no início**: desta vez `leading_gap=0`. O Nuno tinha feito
  Shift+Delete ao gap anterior; isso mais o rebuild limpo deixou os clips
  no início. (A "marca de água" do AppendToTimeline continua a ser risco;
  se voltar a haver gap, ripple-delete à mão resolve.)
- Zoom das 2ªs metades começa em Size 1.0 / Center 0.5,0.5 = igual ao fim
  da 1ª metade → corte sem salto, depois puxa. Item 2: 1.0→2.1 + dolly
  para a mesa. Item 4: 1.0→1.7 + dolly para o livro.

## FASE 2 (cont. 4) — transições: sem API, e o hack Fusion não presta (29/08/2026)

Pedido: cross dissolve nos 3 cortes da `Homem_Livro_Cafe`.

- **Nenhuma API de transição existe na 16.2.8**: `AddTransition`,
  `AddFusionTransition`, `InsertTransition`, `SetTransition`,
  `CreateTransition`, `AddDissolve` — todos inexistentes, ao nível da
  timeline e do item.
- **Hack tentado**: overlay do clip de entrada numa pista V2, com um comp
  Fusion `Background(alpha 0) → Merge → MediaOut`, `Merge.Blend` animado
  por expressão `max(0,min(1,time/D))`. A rampa avalia bem (0→1) e
  sobrevive ao export/reimport. **MAS falhou na prática**: (a)
  `AppendToTimeline` com `mediaType=1` volta a trazer áudio; (b) o
  alinhamento por frame não bate certo — o overlay não apanha o frame
  exato do corte (conform 24→30 fps torna o posicionamento em frames
  impreciso); (c) preciso limpar nós órfãos (`Merge2` de tentativas
  anteriores ficou no caminho até ao `MediaOut1`). Resultado visual mau.
  **Abandonado.** O Nuno tira os 3 clips da V2 à mão.
- **Conclusão**: transições fazem-se com **Cmd+T** (definir Cross Dissolve
  como transição padrão uma vez; clicar no corte; Cmd+T). É trivial e
  fica bem. O hack Fusion não vale a pena. Alternativa pesada: render +
  dissolve por ffmpeg + reimportar — só se estiver tudo bloqueado para
  entrega, porque achata tudo e perde o setup ajustável.

### Handles (cabeça/cauda) — o que são e porque limitam transições

- Ao pôr um clip na timeline usa-se só um pedaço do que foi gravado. Os
  frames gravados **antes** do ponto de entrada = **handle de cabeça**;
  os frames **depois** do ponto de saída = **handle de cauda**. Ficam no
  ficheiro, em reserva.
- Um cross dissolve dura (ex.: 0.5s). Durante esse tempo os **dois** clips
  têm de aparecer ao mesmo tempo. Logo o clip que sai tem de continuar a
  tocar **para lá** do corte (precisa de handle de cauda) e/ou o que entra
  tem de começar **antes** do corte (precisa de handle de cabeça).
- Alinhamento: **centrado** (metade antes, metade depois — precisa de
  cauda no que sai + cabeça no que entra); **acaba no corte** (tudo antes
  — precisa de cabeça grande no que entra); **começa no corte** (tudo
  depois — precisa de cauda grande no que sai).
- **Encurtar** = puxar a aresta do clip para dentro, perdendo um bocado
  da imagem mostrada, para criar o handle que falta.
- Na `Homem_Livro_Cafe`: clips 1 e 3 (1ªs metades) começam no 1º frame do
  plano → **cabeça zero**. Clips 2 e 4 têm cabeça (~8s) e cauda (~9s).
  ⇒ cortes 1→2 e 3→4 aceitam cross dissolve centrado sem problema;
  corte 2→3 (mudança de plano) só "começa no corte" ou encurtar o clip 3.

## ROTA 1 construída — `place_on_ghost_track` (29/08/2026)

Op nova (`resolve_bridge.lua` + tool MCP): coloca um título/cartão/insert
num frame EXATO da timeline, contornando "não há insert a meio / não há
mover playhead". `AppendToTimeline` com `recordFrame` numa **posição
livre** funciona; uma pista de vídeo nova está sempre livre.

Comportamento: resolve o media pool item (importa `file_path` ou procura
`clip_name` recursivo) → cria pista de vídeo nova no topo (ou usa
`track_index`) → calcula o frame (ou usa `record_frame`) → **verifica que
a posição está livre nessa pista** (senão erro, não corrompe) → coloca →
limpa áudio ligado que escape → relata onde ficou de facto.

Testado em timeline descartável `_teste_rota1`: pista V2 "Titulos" criada,
PNG importado, colocado exatamente no frame pedido (S+100). **`duration`
não funciona para stills** — o Resolve usa a duração-padrão de still do
projeto (deu 120f). Para cartões de duração exata, gerar como `.mov`
curto (as tools de créditos já fazem isso). Também corrigido:
`append_clip_range` passou a usar `find_clip_anywhere` (recursivo).

Pendente: apagar a timeline `_teste_rota1` à mão (sem API).

## ROTA 3 construída — round-trip FCPXML (`timeline_xml.py`) (29/08/2026)

Edição estrutural da timeline (aparar/ripple/apagar a meio/reordenar/
transform) por FCPXML, contornando "a API ao vivo recusa tudo isto".

**Fluxo:** o Nuno exporta uma vez (File ▸ Export ▸ Export AAF, XML... ▸
FCPXML 1.9 — o Resolve acrescenta " (Resolve)" ao nome) → `timeline_xml.py`
lê/edita/escreve → `bridge_client.call("import_timeline", file_path=...)`
traz uma timeline NOVA ao lado da original (não lhe toca). `import_timeline`
= `MediaPool:ImportTimelineFromFile`, confirmado a funcionar de verdade.

**Formato real (Resolve 16.2.8, FCPXML 1.9):**
- `<sequence format="rX" tcStart="3600/1s">` — rX (`<format frameDuration>`)
  dá o **fps da timeline**. A `Homem_Livro_Cafe` é **24fps** (media
  IMG_0464/0465 é 30fps) — era daí o fator 0.8 (24/30) que lixou os
  cálculos de frames a sessão toda.
- `<spine>` com `<clip>` e `<transition>` em ordem.
- `<clip offset=.. duration=.. start=..>`: offset = posição na timeline,
  start = ponto de entrada na fonte, duration = duração na timeline.
  Filhos: `<adjust-transform scale anchor position>` (transform ESTÁTICO)
  e `<video ref="rN" ..>`.
- `<transition duration="1/1s" offset=..>` — centrada no corte, **não
  ocupa tempo próprio no spine** (fica encostada ao cut).
- Tempos racionais `"N/Ds"` (segundos). Denominador da timeline (/24)
  != da media (/30).
- **`ET.parse` engole `<!DOCTYPE fcpxml>` na leitura, mas `tree.write`
  não o escreve** — `TimelineXML.save()` prepend à mão a declaração XML
  + `<!DOCTYPE fcpxml>`, senão o Resolve rejeita.

**Ripple por ORDEM no spine, não por tempo** — senão a transição
encostada ao corte que se apara não acompanha (fica "solta" 0.5s à
frente). `_shift_from(spine_pos, delta)`.

**Operações do módulo:** `trim_head` / `trim_tail` / `set_duration` /
`delete_clip` (remove também a transição adjacente) / `set_transform`
(estático — para zoom/dolly animado usar `apply_fusion_zoom`) / `rename`
(muda o nome do project/event → a timeline importada não colide).

**Testado end-to-end:** `trim_tail(0, 48)` num export real → import →
timeline nova `RT_trim` com o clip 0 a 175f (era 223), cross dissolves
preservados, tudo rippled certo. `delete_clip(2)` → 4 clips/3 transições
→ 3 clips/2 transições, rippled certo.

Pendente: apagar a timeline de teste `RT_trim` à mão.

## Op nova: `read_timeline` — mapa completo da timeline numa chamada (29/08/2026)

`ops.read_timeline` (+ tool MCP) devolve TODA a timeline atual: cada pista
de vídeo E áudio, com cada item {nome, start/end (frames), dur, src_in/out
(`GetLeftOffset`/`GetRightOffset`), `enabled`, `is_transition`
(=`GetMediaPoolItem()==nil`), nº de comps Fusion, cor}, mais os marcadores
e o lock de cada pista. Com `relative_tc` (default) cada item traz também
`start_s`/`end_s` em segundos desde o início da timeline — **passar o fps
real** (`fps=24` para as Cut/Homem, media iPhone é 30; `GetSetting` de fps
não existe). Substitui as leituras ad-hoc por `resolve_eval` que se faziam
a cada vez. Usar sempre que for preciso saber o estado do todo (ex.: o Nuno
edita sozinho e a seguir relê-se para ver o que mudou).

Nota de implementação: transições aparecem em `GetItemListInTrack` como
itens sem media pool item; `GetLeftOffset`/`GetRightOffset` podem devolver
nil nelas.

## timeline_xml.py expandido — modelo de LANES + reordenar blocos (29/08/2026)

Descoberto ao ler o export real da `Cut 3`: o FCPXML do Resolve é estilo
Final Cut X, com **lanes**.

- `<spine>` = a **storyline principal** (a pista V1): lista ordenada de
  `<clip>` / `<asset-clip>` / `<transition>` / `<gap>`.
- Tudo o que está noutra pista (V2, V3, áudios) é um **filho aninhado**
  dentro do clip da V1 que atravessa, com atributo `lane` (1,2.. = vídeo
  acima; 6,7,8.. = áudio). O `offset` do filho é **relativo ao `start` do
  pai**.
- `<transition>` encosta ao corte (`offset = corte - dur/2`), não ocupa
  tempo próprio. `<gap>` ocupa tempo.
- Consequência ENORME: **mover um clip da storyline principal (mudar só o
  `offset`, não o `start`) arrasta todos os filhos conectados** — títulos,
  som, split edits J/L — com a sincronia intacta. É o "mover a cena em
  bloco" de graça.

`timeline_xml.py` ganhou:
- `blocks` / `summary()` — a storyline numerada, com os filhos conectados
  de cada bloco.
- `move_range(first, last, before)` / `move_block(idx, before)` — reordena
  os spine children e **recalcula todos os offsets** (`_recompute`);
  filhos não se tocam. `before = len(blocos)` põe no fim.
- `delete_range(first, last)`.
- `trim_head`/`trim_tail`/`set_duration`/`set_transform` passaram a
  reconhecer `<asset-clip>` além de `<clip>`.

Testado end-to-end na `Cut 3`: mover o par `selecao_greenhill` para logo a
seguir ao `boca_tracked` → save → `import_timeline` → `Cut3_reorder_test`
com o Green Hill no sítio novo e a respiração da rapariga (`445294...wav`)
a acompanhar em A2, sincronia certa. Storyline contínua, sem gaps/overlaps.

Baixas confirmadas: comps Fusion não vão (reaplicar `apply_fusion_zoom`).
Transições nas pontas de um intervalo movido podem ficar órfãs — escolher
o intervalo pelos números do `summary()` para as incluir/excluir.

---

## Fusion comp via script NAO renderiza (16.2.8 Free) -- 02/09/2026

`TimelineItem:AddFusionComp()` cria o comp e aceita tudo: `AddTool("Dent")`,
`ConnectInput`, `SetInput`, keyframes via `tool.Input[frame]=v` depois de
ligar um `BezierSpline`. Verificado pela API: 4 nos (`MediaIn1 -> Dent1 ->
Dent2 -> MediaOut1`), ligacoes corretas, `MediaOut1` a receber de `Dent2`,
Strength com valor. **Mas nao passa imagem nenhuma:** os visores da pagina
Fusion ficam pretos (carregar 1/2 num no nao mostra nada), e a pagina Edit
mostra o clip intacto. `MediaIn1` sem `ClipID`/`Filename` (e' implicito no
Resolve) e nao ha forma exposta de o forcar; `mi:GetOutput()` devolve nil
no contexto da bridge.

Conclusao: **distorcao/Fusion faz-se a` cozinhar no render** (ffmpeg), como
o grading e os retimes. Ver `jump_scare.py` -- o warp da cara (barrel
`lenscorrection` k1~0.42 + zoom-crop) e' baked no segmento do rush.
Mesma classe que "sem SetSpeed" e "sem DeleteRenderJob".

## Fusion comp via bridge: RENDER e KEYFRAMES -- 02/09/2026

Correcao a` nota anterior: **o Fusion comp via bridge FUNCIONA.** O que
faltava:

1. **Depois de construir/editar o comp:** `pm:SaveProject()` **e**
   `comp:Render({})`. Sem isto a pagina Edit fica preta / nao atualiza
   (fica cache antiga). Chamar so um dos dois nao chega. Mesmo assim
   as vezes a Edit so refresca a` segunda edicao -- o utilizador viu
   depois de umas quantas.

2. **Keyframes:** `tool.Input = fc:BezierSpline({})` e depois
   `tool.Input[frame] = valor` FUNCIONA para inputs **escalares**
   (Dent.Strength, Transform.Angle, Transform.Size). NAO funciona para
   inputs **Point** (Transform.Center) -- `Center[f] = {x,y}` fica
   estatico no ultimo valor. Point precisa de Path/XYPath ou expressao.

3. **BezierSpline com poucas chaves faz OVERSHOOT** (dispara acima do
   alvo entre keyframes). Solucao: chaves densas (uma por frame na zona
   da rampa) ou ancora a 0 antes do arranque.

4. `tool:GetInput("Nome", frame)` devolve ZERO valores (nao nil) quando
   o input tem uma spline ligada -> `tostring()` rebenta. Ler as chaves
   pela spline tool (`fc:FindTool("Shake1Size1")`), nao pelo GetInput.

5. **Suspeita em aberto:** keyframes densos (332) em `Transform.Size`
   fizeram a imagem "desaparecer" na Edit. Reverter = bypass do
   Transform (`MediaOut1:ConnectInput("Input", Dent1)`). O
   `_jumpscare_fx.comp` guarda o pacote completo (Dent + Shake) para
   re-importar com `it:ImportFusionComp()`.

Export/import de comp (`it:ExportFusionComp(path,0)` / `ImportFusionComp`)
funciona e serve de backup + de forma de mover o FX para outro clip.

## Transform Fusion ANIMADO via script apaga o render -- 02/09/2026

Um `Dent` ESTATICO (ou com spline so na Strength, 2 chaves no fim)
renderiza bem na Edit. Mas assim que se poe um `Transform` com
keyframes (`Angle` OU `Size`, densos OU esparsos) na cadeia, a imagem
**desaparece na pagina Edit** (fica preta). Testado duas vezes.
Bypass do Transform (`MediaOut1:ConnectInput("Input", Dent1)`) traz a
imagem de volta na hora.

Conclusao: **shake/camera-move faz-se cozido no render**, nao no Fusion.
`jump_scare.py --shake-from 0.93 --shake-px 30` -> crop-jitter em
escala crescente (`crop` com expressoes em `n` + `random`), reposto a
1920x1080. Auto-contido: o v5 tem rampa de velocidade + grading +
warp nos ultimos frames + shake, sem precisar de Fusion comp nenhum.

## Fusion comp via bridge: refresh da Edit NAO e' fiavel para iterar -- 02/09/2026

Construir UM comp estatico e ver uma vez: ok (com SaveProject+Render, e
as vezes so a` 2a edicao). **Iterar** (mudar valores/nos varias vezes e
ver cada versao) nao funciona: a pagina Edit fica com a versao antiga em
cache. `SaveProject`, `comp:Render({})`, `SetClipEnabled(false/true)`,
`OpenPage` -- nenhum forca o refresh de forma fiavel. So um flush manual
de cache / re-seleccao do clip.

Alem disso: `ReplaceClip` e `RelinkClips` **nao existem** na 16.2.8 ->
se um ficheiro for sobrescrito com o Resolve aberto, fica "Media
Offline" e o relink e' manual (clique direito > Relink Selected Clips).
REGRA: nunca sobrescrever um ficheiro em uso; sempre nome novo.

Conclusao pratica: para trabalho visual iterativo (grades, luz, warp,
shake) -> **cozer no render** (jump_scare.py: --shake-from, --no-warp,
--lynch-light). O Fusion via bridge fica para 1 efeito estatico
build-and-forget, nao para afinar.

## Consolidado 02/09/2026 — métodos ausentes, media pool, filas, tools novas

**Métodos que NÃO existem na 16.2.8 (confirmado a bater na parede):**
- `Timeline:DuplicateTimeline(name)` — e a op `duplicate_timeline` do
  server também rebenta nisto. Duplicar timeline é manual (clique
  direito no Media Pool > Duplicate Timeline) ou via round-trip FCPXML.
- `Timeline:Export(path, tipo)` e as constantes `resolve.EXPORT_*` —
  todas `nil`. Não dá para exportar timeline por script.
- `MediaPool:ImportMedia({paths})` — usar a op `import_media` da bridge
  (que por baixo faz `AddItemListToMediaPool`).
- `MediaPoolItem:ReplaceClip(path)` e `MediaPool:RelinkClips(...)` — não
  existem. Ficheiro sobrescrito com o Resolve aberto => "Media Offline"
  e relink é manual. **Regra: nunca sobrescrever um ficheiro em uso —
  sempre nome novo** (SHAKE.mov -> SHAKE2.mov -> SHAKE3.mov).
- `TimelineItem:GetNumNodes()` / API de nós da página Color — não há.
  Para "reset de grade" via bridge: `it:SetCDL({Slope="1 1 1",
  Offset="0 0 0", Power="1 1 1", Saturation="1"})` + `it:SetLUT(1,"")`.
  Nós arbitrários (Corrector 1 com Sat/Hue) ficam para reset manual.
- `MediaPool:DeleteRenderJob` — já sabido; a op do server também rebenta.

**Media pool É totalmente scriptável (achado positivo):** `AddSubFolder`,
`MoveClips`, `MoveFolders`, `DeleteFolders`, `SetCurrentFolder` funcionam.
Reorganizei a árvore toda (6 bins topo, ~200 clips movidos, 7 bins
vazias apagadas) sem partir uma única timeline — a referência do
TimelineItem viaja com o MediaPoolItem.

**`AppendToTimeline` fica "envenenado" depois de `tl:DeleteClips()`** na
mesma timeline: as chamadas seguintes devolvem `true` e não colocam
nada. Timeline acabada de criar aceita; uma já mexida por DeleteClips,
não. `place_audio` (mecanismo diferente) continua a funcionar.

**`import_media` da bridge devolve `imported: 0` de forma intermitente**
(Resolve ocupado?). Repetir — chegou a precisar de 4 tentativas.

**`render_to_file` + `start_render` dispara a FILA TODA**, incluindo
jobs velhos parados. Renderizou uma Cut 3 antiga por engano. Não usar
para probes; para ver um frame, o único caminho fiável é grab manual.

**`timeline_xml.py` — `ref-clip`:** o Resolve exporta clips compostos e
graded como `<ref-clip>` no spine. Faltava em `_TIME_KINDS`/`_CLIP_KINDS`
-> o `_recompute` saltava-os e baralhava todos os offsets. Corrigido.

**Tools novas desta sessão:**
- `jump_scare.py` — plano de aproximação -> jump scare à Inland Empire.
  Rampa de velocidade (speed_ramp math), grading frio, warp de barril
  opcional (`--no-warp`), shake cozido crescente (`--shake-from`,
  `--shake-px`), freeze curto (`--settle`), follow-spot à Lynch
  (`--lynch-light`). Tudo baked porque Fusion animado não renderiza.
- `atualizar_lista_protegidos.py` + `arquivar_downloads.sh` — automação
  de arquivo do ~/Downloads (ver memória do projeto).

## ERRO (02/09/2026): substituir clip a meio da timeline via API corrompe áudio vizinho, e o undo não recupera

Objetivo: trocar `IMG_0374_mirror.mov` (grade antigo) por `IMG_0374_match.mov`
(grade novo) na `Cut 5` V1, mesmo corte (fonte 383→1056, record 92132).

O que se tentou e o que aconteceu:
1. `delete_timeline_clip("IMG_0374_mirror.mov", V1)` → deixou gap 92132–93928
   (não faz ripple — confirmado, `IMG_0467_mirror` ficou em 93928).
2. `place_clip`/`append_clip_range` com `record_frame=92132` no gap → devolveu
   `{appended:1}` mas **não colocou nada** (marca-de-água do AppendToTimeline:
   só aceita record_frame >= fim do conteúdo da timeline; gap a meio é ignorado,
   já documentado acima na secção de 08/08).
3. **Efeito colateral não documentado até agora:** essa chamada falhada
   **encurtou a aresta direita de um clip de áudio vizinho** — 2.º
   `IMG_0488_mirror.mov` em A1 passou de `end 92805 / RightOffset 1573`
   (dur 626) para `end 92467 / RightOffset 1235` (dur 287). ~339 frames de
   cauda perdidos.
4. `resolve_undo.py` corrido 4× no total **não repôs** o clip de áudio (o
   vídeo V1 sim, voltou ao estado original; o áudio não). Ou o Cmd+Z do
   script não está a chegar à página Edit, ou a truncagem via AppendToTimeline
   não é undo-able.
5. `place_on_ghost_track` numa pista V4 vazia com `record_frame=92132` +
   ficheiro pré-cortado ao frame → mesma marca-de-água, não colocou, e o
   áudio de A1 continuou/ficou truncado.

**Regras a partir daqui:**
- **Nunca** usar `place_clip`/`append_clip_range`/`place_on_ghost_track` com
  `record_frame` que caia ANTES do fim do conteúdo da timeline. Mesmo numa
  pista vazia, mesmo só vídeo: pode truncar clips de áudio noutras pistas na
  vizinhança do frame pedido, silenciosamente e sem undo.
- Substituir um clip a meio da timeline nesta versão **não tem via API
  segura**. Ou se faz à mão na UI (drag/trim), ou se reconstrói a secção toda
  numa timeline nova.
- Recuperação da truncagem: estender a aresta direita do 2.º
  `IMG_0488_mirror.mov` em A1 de `end 92467` para `end 92805`
  (RightOffset 1235 → 1573). Espaço livre até 93885, não colide.

---

## 03/09/2026 — `place_clip` de clip A/V vs. `.wav` puro; `media_type` ignorado

Contexto: colocar 2 clips graded de nevoeiro (`.mov`, vídeo+áudio, 29.97fps)
no fim da Cut 5, a seguir ao jump scare, e depois o som original deles.

Observado:
1. **`place_clip(media_type=1)` ("só vídeo") traz o áudio ligado na mesma.**
   O vídeo caiu certo em V1, mas o áudio do clip apareceu também em A1 (o
   `_recompute`/overwrite deixou só o bocado entre o fim do `hum` e o início
   do `lagoon_ambience` no caso do 1.º clip; o 2.º, onde A1 estava livre,
   entrou inteiro). Confirma a nota antiga: `mediaType=1` não é fiável nesta
   versão. → a seguir a QUALQUER `place_clip` de um `.mov`, ler A1..An na
   zona e apagar o áudio ligado pelo nome do clip.
2. **`place_clip(media_type=2)` de um clip A/V faz *insert edit* com ripple.**
   Chamar com `media_type=2` para "só o áudio" de um `.mov`:
   - criou uma **pista de vídeo nova (V6)** com uma CÓPIA do clip;
   - **empurrou** o vídeo de nevoeiro em V1 ~139 frames para a frente
     (abriu gap depois do SHAKE3);
   - **cortou** o `lagoon_ambience` de A1 em dois e enfiou lá 53 frames de
     áudio do nevoeiro (insert, não overwrite).
   Nunca usar `media_type=2` num clip que tem vídeo.
3. **`place_clip` de um `.wav` puro (com `start_frame`/`end_frame`/`record_frame`)
   funciona limpo** — overwrite no sítio, sem ripple, sem pista fantasma.
   Testado a repor `lagoon_ambience.wav` em A1 em dois sítios: perfeito.
4. **`delete_timeline_clip(name=...)` apaga TODAS as ocorrências desse nome
   nessa pista.** Pedir para apagar `lagoon_ambience.wav` da A1 apagou as 3
   (incluindo a de abertura). Filtrar antes, ou aceitar apagar tudo e repor.

**Receita segura para "clip novo + som original dele" a meio/fim de uma
timeline editada:**
- `place_clip(media_type=1)` do `.mov` em V (aceita que pode sujar A1).
- Ler as pistas de áudio na zona; `delete_timeline_clip` do áudio ligado
  pelo nome do `.mov`.
- `ffmpeg -vn -acodec pcm_s16le -ar 48000` → `nome_som_original.wav`;
  `import_media`; `place_clip(media_type=2)` do **.wav** numa pista de
  áudio livre, com `record_frame` alinhado ao vídeo.
- Nunca `place_clip(media_type=2)` diretamente sobre o `.mov`.

Estado final Cut 5 após limpeza: V1 …SHAKE3 (92805–93163) → `nevoeiro_ruina…`
(93163–94668) → `nevoeiro_caminho…` (94668–95512); som original dos dois em
A6; todas as camadas do jump scare (hum A1, bassimat A2, stinger piano A2,
prankmaster A3) intactas nas posições originais.

---

# Relink de media offline no Resolve 21 Free / Linux (07/09/2026)

Contexto: depois da migração Mac→Linux a `Cut 5` ficou com "Media Offline".
Duas causas somadas, e um muro no fim.

## Causa 1 — caminhos mortos
O `Project.db` apontava para `~/mac-migracao/data/Downloads/...`, pasta
apagada numa limpeza de disco. Ficheiros existem em `~/DISCO/mac-migracao/data`,
`~/Footage_Foz` e `~/Footage_Foz_dnxhr`.

## Causa 2 — H.264/HEVC não descodifica
O **Resolve Linux Free não lê H.264/HEVC**. Vários clips apontavam para
`.mp4`/`.MOV` H.264 que **existem em disco** mas dão "Media Offline" na
mesma. Só servem as versões **DNxHR** (`~/Footage_Foz_dnxhr/`, gerado por
`~/Footage_Foz_dnxhr_transcode.sh`). Um `os.path.exists()` não chega para
decidir "offline" — é preciso `ffprobe` ao codec.

## O que FUNCIONA
- **`MediaPoolItem.ReplaceClip(caminho_absoluto)`** num clip de media real
  (`Type='Video'`/`'Audio'`) → devolve `True`, troca a media na hora.
  Confirmado pela ponte (07/09) com `03_marco_selvaggi.mov` → DNxHR.
- **Reescrever `Sm2TiItem.MediaFilePath`** no `Project.db` (Resolve fechado,
  `relink_media.py`) → corrige o *conform* da timeline para media simples.

## O que NÃO funciona
- **`MediaPool.RelinkClips([items], pasta)` pela ponte → devolve sempre `False`.**
  O marshalling de lista-de-handles está correto (o `_encode/_decode` da
  ponte trata listas), por isso é limitação do Resolve (Free) ou exige
  seleção na UI. Não insistir por aqui.
- **`ReplaceClip` num Compound Clip → `False`.** Compound clips não têm
  ficheiro (`File Path == ''`, `Type='Compound'`); a media vive na sequência
  interna e não há método de API (Free) para lá chegar.
- **Editar o `Project.db` NÃO religa o Media Pool.** O caminho do item de
  Media Pool está num **blob** (`Sm2MpMedia.FieldsBlob`/`MediaMetadata`),
  não em coluna de texto. `BtPathInfo.Path`/`OriginalPath` existem mas a
  tabela está **vazia**. Só `Sm2TiItem.MediaFilePath` é texto plano — e só
  afeta o conform, não o estado offline do pool.
- `RelinkClips`/`ReplaceClip` **não casam por stem** — nome exato, com
  extensão e maiúsculas. `IMG_0449.MOV` (pool) ≠ `IMG_0449.mov` (DNxHR).
  Daí `~/Footage_Foz_relink/` com hardlinks já com o nome exato esperado.

## Muro: Compound Clips
Na `Cut 5` sobraram 5 itens offline, **todos `Type='Compound'`**:
`hotel_decelerate_v1.mp4`, `IMG_0449.MOV`, `IMG_0451.MOV`, `sonho1.mp4`,
`Secondary Storyline`. A media interna já está corrigida no `.db`, mas o
compound não refresca sozinho e a API (Free) não lhe toca. Vias:
1. Media Pool → selecionar os compounds offline → botão direito →
   **Relink Clips** apontando a `~/Footage_Foz_relink` + `~/Footage_Foz_dnxhr`.
2. Ou botão direito no compound → **Decompose in Place** (volta aos clips
   componentes, que já estão religados) — perde-se o "empacotamento" mas
   não a edição.
3. Ou abrir o compound (duplo-clique → edita a sequência interna) e religar
   lá dentro os clips um a um (aí são `Type='Video'`, `ReplaceClip` pega).

## Ferramentas novas (07/09/2026)
- `blackbridge/relink_live.py` — relink pela ponte, Resolve aberto,
  `ReplaceClip` clip-a-clip contra `~/Footage_Foz_relink/`. Resolve media
  simples; **não** resolve compounds (limite acima).
- `blackbridge/blackbridge_relink_v2.py` — mesma lógica mas para
  correr por Workspace ▸ Scripts (objetos locais). Idem quanto a compounds.
- `~/Footage_Foz_relink/` — hardlinks das versões boas (DNxHR/ProRes) já
  com o nome EXATO que o Media Pool espera (`.mp4`/`.MOV` incluídos).

## Erro a evitar no relink por nome (08/09/2026)
Havia DOIS ficheiros com o mesmo nome em pastas diferentes:
`03_marco_selvaggi.mov` / `04_ryan_kessler.mov` existiam tanto em
`~/Footage_Foz_dnxhr/04_outros/` (transcode ERRADO, DNxHR 3.0s, os dois
com bytes idênticos — sinal de fonte trocada) como em
`~/DISCO/mac-migracao/data/Downloads/credits_final/` (os CERTOS, ProRes
6.92s — os cartões de crédito iniciais a sério). O relink por índice de
nome apanhou os errados. Lição: quando o `.db` original tinha um caminho
concreto (`.../credits_final/...`), **preferir a mesma pasta-mãe** na
pasta de backup em vez de qualquer match de nome. Corrigido por
`ReplaceClip` ao vivo para os `credits_final/*.mov` (ProRes lê no Free,
sem transcode); `~/Footage_Foz_relink/` e o `.db` atualizados; os DNxHR
errados apagados de `04_outros/`.
