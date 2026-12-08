# Caminhos de menu conhecidos — Resolve 16.2.8 (para computer-use)

Regra: **não guardar coordenadas de píxeis** (mudam com o estado da
janela/zoom). Guardar só o caminho do menu em texto e atalhos — isso não
muda. Antes de andar a abrir menus à procura, verificar aqui primeiro.

| O que fazer | Caminho | Atalho |
|---|---|---|
| Alternar 1/2 visualizadores | Área de Trabalho ▸ Modo de Visualizador Único | — |
| Inserir na timeline (ripple) | Edição ▸ Inserir | F9 (⚠️ intercetado pelo macOS/Mission Control se a app não estiver em foco — usar sempre o clique no menu, nunca a tecla sozinha) |
| Sobrepor na timeline | Edição ▸ Sobrepor | F10 |
| Fade in até ao cursor | Aparar ▸ Fade In até Cursor de Reprodução | — |
| Fade out após o cursor | Aparar ▸ Fade Out após Cursor de Reprodução | — |
| Aumentar altura da pista | ícone "Visualização da Linha de Tempo" (extremo esquerdo da barra de ferramentas da timeline) ▸ "Tamanho da Trilha" | — |
| Ligar/desligar o Ímã (Snap) | ícone em forma de íman, barra de ferramentas da timeline | — |
| Duplicar timeline (via API) | não existe nesta versão — usar `create_timeline` para timeline de teste descartável | — |
| Ver em ecrã inteiro (Cinema Viewer) | Área de Trabalho ▸ Modo de Visualizador ▸ Visualizador de Cinema | P |
| Sair do ecrã inteiro | mesmo caminho outra vez, ou Esc | Esc |

## Notas de automação

- **F9 sozinho nunca funcionou** por automação neste Mac (é intercetado
  pelo sistema). Preferir sempre clicar no item do menu diretamente.
- Depois de `open_application("DaVinci Resolve")`, esperar um screenshot
  antes de clicar em coordenadas — a barra de menu só aparece com a app
  já em primeiro plano, caso contrário aparecem menus genéricos do
  Finder/desktop.
- Quando não souber onde está um botão só com ícone (sem texto): usar
  `zoom` numa região da barra de ferramentas antes de arriscar clicar às
  cegas.
