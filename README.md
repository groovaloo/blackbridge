# BlackBridge

Natural-language control of **DaVinci Resolve Free** by an AI agent, through MCP, plus a set of command-line video and audio tools for what Resolve's API cannot do.

Built for the case most Resolve automation skips: the **free edition, an old version (16.2.8) and an old laptop without a dedicated GPU**.

## The problem

Resolve Free blocks scripting from outside the program: a script running outside Resolve gets `nil` back, by design. Scripts started *inside* Resolve do get the live API.

## How it works

```
AI client ──MCP──> server.py ──files in ~/.davinci-mcp-bridge──> resolve_bridge.lua (inside Resolve) ──> live Resolve API
```

- `resolve_bridge.lua` runs inside Resolve (Workspace ▸ Scripts) and answers requests written as files.
- `bridge_client.py` writes a request as a Lua table, waits for the JSON answer and raises clear errors (bridge not running, operation failed).
- `server.py` exposes **71 MCP tools**: projects, media pool, timelines, markers, colour (CDL), render queue, plus `resolve_eval` for anything not wrapped yet.

## What I added

The file-based bridge comes from [mateo-khalil/davinci-resolve-mcp](https://github.com/mateo-khalil/davinci-resolve-mcp) (MIT, commit `d60b5c5`), and the first API wrapper I studied was [samuelgursky/davinci-resolve-mcp](https://github.com/samuelgursky/davinci-resolve-mcp) (MIT). On top of that, between August and September 2026:

- **Made it work on Resolve 16.2.8 Free:** about 550 lines added to the Lua bridge and the MCP server grown from about 40 to 71 tools, with fixes found in real editing sessions (accented text, null fields, appending clips).
- **Mapped what really exists:** probed 233 API methods against the live program in one batch; 111 exist on this version ([`API_MAP_16.2.8.md`](blackbridge/API_MAP_16.2.8.md)).
- **Logged every finding:** bugs, workarounds and dead ends in [`DESCOBERTAS_16.2.8.md`](blackbridge/DESCOBERTAS_16.2.8.md) (Portuguese), written so a person or an AI agent can pick up the work.
- **Built tools for the gaps**, mostly with ffmpeg and numpy: speed ramps, seamless loops, frame sampling and contact sheets (so a language model can "see" a clip), narration splitting and fitting, captions, film grain, fog, lens flares, audio clean-up presets, and 24 colour-grading presets (CDL) applied through the bridge.

## Limits

- Cannot touch Fusion text styling, Fairlight audio effects or ripple edits of existing timeline content: the Resolve API does not expose them.
- Tested on Resolve 16.2.8 Free (macOS) and partly on Resolve 21 (Linux). Paused since September 2026.
- The tools are command-line scripts that grew from one film project; most docstrings are in English, the notes are in Portuguese.

## Run

```bash
pip install -r requirements.txt   # ffmpeg must also be installed
```

1. In Resolve: Workspace ▸ Scripts ▸ `resolve_bridge` (copy `blackbridge/resolve_bridge.lua` into Resolve's Scripts folder first).
2. Register `blackbridge/server.py` as an MCP server in your AI client (stdio).

## Tests

```bash
python -m unittest discover -s tests -v
```

They run without Resolve: a fake bridge answers the client's request files, and the colour maths and presets are checked. Run on every push by GitHub Actions.

MIT licence (inherited from the upstream projects).
