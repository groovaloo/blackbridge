# Sound library

Synthesized sounds for this project -- no downloaded/copyrighted samples,
everything generated from scratch (numpy, or Csound for richer synthesis --
see "Csound-based sounds" below), so it's free to use anywhere.

## Convention

- One generator script per sound: `synth_<name>.py`, English names only.
- Every script is a standalone CLI (argparse, `--out path.wav` to write a WAV)
  and importable (its core synthesis function has no side effects, so other
  tools/scripts can call it directly instead of shelling out).
- Every script is catalogued in `library.json` in this folder -- id, what it
  is, its params, and a runnable example. Check `library.json` first before
  writing a new one; extend an existing generator's params if it's close
  enough rather than duplicating it.
- Generators only *synthesize a sound at a constant/neutral state* (e.g. a
  heartbeat at a fixed BPM). Anything dynamic over time -- speeding up,
  fading, pitching -- is a separate, generic processing step applied
  afterward (see `../audio_speed_ramp.py`), so one processor works on every
  sound in the library instead of each generator reimplementing its own
  version of "make it accelerate."
- No rendered audio files are committed here -- only the generator code and
  the manifest. Regenerate on demand (`python3 synth_X.py --out /tmp/x.wav`).

## What's here

See `library.json` for the live catalog. Read it before assuming a sound
doesn't exist yet.

## Adding a new sound

1. `synth_<name>.py` in this folder, following the pattern in
   `synth_heartbeat.py` (docstring explaining the synthesis approach, a pure
   function doing the actual generation, a thin argparse CLI around it).
2. Add an entry to `library.json`: `id`, `script`, `name`, `description`,
   `tags`, `params`, `example`.
3. If it needs a project-specific discovery documented (a synthesis trick
   that took real trial and error), note it in
   `../DESCOBERTAS_16.2.8.md` like everything else in this repo.

## Csound-based sounds (10/08/2026 tools, used 12/08/2026)

Some sounds need more texture than a hand-rolled numpy sine can give
(a heartbeat that reads as an actual heart, not a beep). For those, the
one-shot hit is designed in Csound (`.csd` file, real synthesis: pitch-
envelope sweep, filtered noise burst for texture, soft saturation) and
rendered to a short WAV; the Python generator then *places* that WAV at
the right times (still fully in Python/numpy -- ramping, retriggering,
speed changes) instead of also synthesizing the waveform itself.

- `heartbeat_thump.csd` / `dub_thump.csd` — renders `lub.wav` / `dub.wav`,
  the two hits of `synth_heartbeat.py`'s heartbeat.
- **`lub.wav`/`dub.wav` are NOT committed** (same rule as any rendered
  audio in this folder) — regenerate them before using
  `synth_heartbeat.py`:
  ```
  cd sound_library
  csound heartbeat_thump.csd -o lub.wav -W -d
  csound dub_thump.csd
  ```
  `synth_heartbeat.py` falls back to the old plain-sine thump
  (`thump_fallback()`) if these two files aren't present, so it still
  runs even without Csound installed -- just with a flatter sound.
