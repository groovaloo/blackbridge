# Origem destes ficheiros

Copiados de [mateo-khalil/davinci-resolve-mcp](https://github.com/mateo-khalil/davinci-resolve-mcp)
(MIT, commit `d60b5c5`, 2026-06-20) em 06/08/2026.

Resolve o mesmo bloqueio descrito no `CLAUDE.md` da raiz deste repo — Resolve
Free bloqueia scripting externo — mas por um caminho diferente do que já
tínhamos em `src/utils/resolve_bridge*.py` (que é socket loopback em Python e
esbarra no problema do menu Scripts não detetar Python compatível na 16.2.8).

Esta ponte corre em **Lua** (o menu Scripts desta versão reconhece Lua,
confirmado) e comunica por **ficheiro**, não socket — confirma também que o
Lua do Resolve não tem LuaSocket, a dúvida que estava em aberto.

## Ficheiros

- `resolve_bridge.lua` — servidor RPC que corre dentro do Resolve (via
  Workspace ▸ Console Lua ou `dofile(...)`). Lê pedidos e escreve respostas em
  `~/.davinci-mcp-bridge/`.
- `bridge_client.py` — cliente Python que fala com essa ponte.
- `server.py` — servidor MCP (FastMCP) com ~40 operações já ligadas
  (projetos, media pool, timeline, cor). Referência de superfície de API, não
  para copiar tal e qual — o nosso `src/server.py` já cobre 336 métodos e é a
  base a manter.

## Por confirmar

- Ainda não testado contra o Resolve 16.2.8 real do Nuno (o autor original
  não diz que versão testou). Testar o `resolve_bridge.lua` primeiro, isolado,
  antes de qualquer integração.
- Ainda por decidir: adotar este ficheiro Lua tal como está como a nova
  camada de transporte, ligando-o ao `resolve_connection.py`/
  `resolve_bridge_client.py` existentes (adaptados para falar por ficheiro em
  vez de socket), em vez de reescrever o transporte do zero.

## Testado e a funcionar (06/08/2026)

Confirmado no Resolve 16.2.8 real do Nuno, versão Free:

- **Console não existe nesta versão** (é funcionalidade Studio) — não se usa
  `dofile()` via Console. Em vez disso, o `.lua` foi copiado para
  `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility/`
  e corre-se via **Área de Trabalho ▸ Scripts ▸ resolve_bridge** (menu só
  reconhece scripts nesta pasta depois de reiniciar o Resolve).
- **`bmd.wait` não existe** neste contexto (só existe dentro do Fusion
  Comp/Console) — corrigido com fallback para `os.execute("sleep ...")`.
- **`resolve:GetProductName()` falha** neste contexto ("attempt to call
  method... a nil value") — não crítico, era só uma linha de diagnóstico,
  tornada não-fatal. `resolve` chega como `userdata` válido com 70 ops
  registadas.
- Sem Console, não há forma de ver `print()` — por isso o script agora
  escreve `diag.log` e `crash.log` em `~/.davinci-mcp-bridge/` sempre que
  arranca ou falha. Manter isto — é a única forma de depurar nesta versão.
- `ping` → `pong` confirmado. `list_projects` devolveu a lista real dos 28
  projetos do Nuno. **A ligação end-to-end funciona.**

## Mais operações testadas (06/08/2026)

- `list_timelines`, `list_media`, `list_bins` — funcionam.
- `current_project`, `current_timeline` — **não implementadas** nesta ponte
  (só existem `list_projects`/`open_project` e `list_timelines`/
  `set_current_timeline`). Não é bug, é cobertura incompleta face aos 349
  métodos do `src/` original — candidatos a portar depois.
- **Bug real encontrado e corrigido:** `list_media` devolvia campos
  localizados (ex. "Type": "Vídeo + Áudio") em Latin-1, não UTF-8 — o
  Resolve devolve estas strings na codificação da língua da interface
  (Resolve está em português), e o encoder JSON do Lua passa os bytes tal
  como estão. Corrigido no `bridge_client.py`: tenta UTF-8, cai para
  Latin-1 se falhar. Não mexido no lado Lua — mais simples resolver no
  cliente.

## `set_current_timeline` / `add_marker` / `delete_marker` testados (06/08/2026)

Escrita real confirmada, não só leitura: mudámos a timeline atual, criámos
um marcador (frame 10, azul), confirmámos visualmente na UI do Resolve, e
apagámo-lo — `get_markers` voltou a `[]`. Ciclo completo escrita→leitura→
limpeza a funcionar.

## Decisão: não portar os 349 métodos à mão (06/08/2026)

O plano original (ver `CLAUDE.md` da raiz, "Próximos passos") era portar os
349 métodos do `src/` um a um para `ops.*` no Lua. **Não é preciso.** A
ponte já tem uma escotilha genérica, `ops.eval` (linha ~344 de
`resolve_bridge.lua`): aceita uma string de código Lua e corre-a com acesso
total ao objeto `resolve` vivo. Testado:

```python
c.call("eval", code="local pm = resolve:GetProjectManager(); "
                     "local p = pm:GetCurrentProject(); return p:GetName()")
# -> "“bm"
```

Isto dá acesso a **toda a API que existe nesta versão do Resolve** — sem
escrever nenhum wrapper novo. A única limitação real não é a ponte, é a
própria versão 16.2.8: métodos mais recentes simplesmente não existem aí
(confirmado: `resolve:GetVersionString()` e `resolve:GetCurrentPage()`
falham com "attempt to call method ... a nil value", tal como
`GetProductName` antes — não é bug da ponte, é ausência real na API desta
versão).

**Consequência prática:** os ~70 `ops.*` já nomeados (projetos, media,
timelines, marcadores, cor) ficam como estão — são mais rápidos de chamar e
mais legíveis. Para tudo o resto, usa-se `eval` diretamente a partir do
Python, e só se promove um pedido a `ops.*` nomeado se for repetido ou
complexo o suficiente para valer a pena. Não há "importação em massa" a
fazer — o acesso já é total.

## Bug real encontrado e corrigido: `append_clip_range`/`append_clips` rebentava com boolean (06/08/2026)

Ao montar um corte bruto (`place_clip` do MCP, que chama `ops.append_clip_range`
no Lua), a chamada falhava sempre com:

```
attempt to get length of a boolean value
```

Causa: `mp():AppendToTimeline({info})` nesta versão do Resolve (16.2.8) por
vezes devolve `true` (booleano) em vez de uma tabela de timeline items —
aparenta depender de como a API resolve o pedido internamente. O código
antigo assumia sempre tabela e fazia `#(items or {})`, que rebenta quando
`items` é o booleano `true` (é truthy, por isso `or {}` nunca entra em
jogo, e `#true` não é válido em Lua).

**Armadilha:** o `AppendToTimeline` já tinha corrido com sucesso e inserido
o clip na timeline *antes* de rebentar no cálculo do valor de retorno — ou
seja, o erro reportado ao cliente escondia um efeito colateral real já
aplicado. Ao repetir a chamada (pensando que tinha falhado), o clip ficava
duplicado na timeline. Tivemos de apagar todos os items e reconstruir a
timeline do zero.

Corrigido em `resolve_bridge.lua`, `ops.append_clip_range` e
`ops.append_clips`/`ops.append_all_to_timeline`: agora testam
`type(items) == "table"` antes de usar `#items`; se vier booleano,
devolvem `{appended = 1}` ou `{appended = 0}` em vez de rebentar.

**Lição geral para esta ponte:** qualquer `ops.*` que assuma que um método
do SDK do Resolve devolve sempre tabela deve ser tratado com desconfiança
nesta versão — o padrão "confirma `type()` antes de indexar/medir" deve
aplicar-se a qualquer chamada nova a `AppendToTimeline` ou API semelhante
que possa devolver booleano em caso de sucesso simples.

## Limitação real encontrada: trim via `AppendToTimeline` (tabela clipInfo) não funciona nesta versão (06/08/2026)

Ao testar `append_clip_range` (ver secção acima, já corrigido o crash) contra
um caso real — montar um corte bruto com 6 clips, cada um aparado ~3s no
início e no fim —, percebemos que a correção do crash não bastava: o
resultado ficava sempre **só com áudio**, pista de vídeo vazia.

Testado exaustivamente via `eval`, direto contra o objeto `resolve`, para
isolar a causa:

- `AppendToTimeline({ {mediaPoolItem=c, startFrame=90, endFrame=308} })` →
  só áudio.
- Idem com `mediaType = 1` (vídeo) explícito → só áudio na mesma.
- Idem com `trackIndex = 1` explícito → só áudio na mesma.
- `MediaPoolItem:SetMarkInOut(...)` → método não existe nesta versão.
- `MediaPoolItem:SetClipProperty("In"/"Out", frame)` → devolve `false`,
  não aplica.
- `AppendToTimeline(lista_simples_de_clips)` (sem tabela clipInfo, sem
  trim) → **funciona bem**, cria vídeo+áudio — mas só quando a timeline
  é **recém-criada** (`CreateTimelineFromClips`). Reaproveitar uma
  timeline já existente, limpar os items e voltar a fazer `append_clips`
  nela → voltou a dar só áudio, causa não identificada.

**Conclusão:** nesta versão do Resolve (16.2.8, Free), aparar clips
(in/out) via scripting **não é fiável** — nem pelo formato de tabela
clipInfo, nem por marcação prévia no MediaPoolItem. A única forma que
funciona de forma consistente é `CreateTimelineFromClips` com clips
inteiros, numa timeline nova. Trim tem de ser feito à mão na UI do
Resolve (arrastar as pontas do clip na timeline) — não vale a pena
insistir em resolver isto por scripting nesta versão.

**Efeito colateral encontrado durante os testes:** cada tentativa falhada
(mesmo devolvendo só áudio) deixa lixo acumulado nas pistas — items de
áudio órfãos sem vídeo correspondente. Ao testar isto, limpar bem (apagar
todos os items de vídeo E áudio antes de tentar de novo) é essencial, ou
os erros acumulam-se de forma confusa.

## Próximo passo

Nenhum bloqueio técnico por resolver. Trabalhar diretamente pedido a
pedido: usar os `ops.*` existentes quando servem, `eval` para o resto, e
promover a nomeado só quando compensar. Decisão em aberto, sem urgência:
ligar isto ao `resolve_connection.py`/`resolve_bridge_client.py` existentes
em `src/utils/` (que hoje falam socket, bloqueado) para que o resto do
`src/` (a camada de "compound tools" do servidor MCP) passe a usar este
transporte por ficheiro — só vale a pena quando houver necessidade real de
expor isto como ferramentas MCP formais em vez de eu correr scripts Python
ad-hoc.
