#!/usr/bin/env python3
"""Suggest which CDL presets fit a given scene, instead of the user having
to remember which of the 23 (see presets.json) leans natural vs. stylized.

Each preset carries two extra fields, hand-scored from its own
"description" field (see the scoring pass in git history for the
reasoning per preset -- these are a first-pass editorial judgment, not a
measurement, and can be refined):

- naturalism (1-10): 10 = shot to look like unenhanced natural light
  (e.g. Lubezki/The Revenant), 1 = deliberately stylized/artificial
  (e.g. Doyle/2046, Pope/The Matrix).
- style_tags: free tags like "sci-fi", "neon", "golden-hour", "cold" --
  used to exclude genres that don't fit the scene (a lagoon at 7am isn't
  a spaceship, so sci-fi-tagged presets are the first thing to drop).

Usage:
    python3 suggest_preset.py --min-naturalism 7
    python3 suggest_preset.py --min-naturalism 6 --exclude-tag sci-fi --exclude-tag stylized
    python3 suggest_preset.py --top 5
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PRESETS_FILE = Path(__file__).parent / "presets.json"


def load_presets() -> list[dict]:
    with open(PRESETS_FILE) as f:
        return json.load(f)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--min-naturalism", type=int, default=6,
                     help="drop presets scored below this (1-10, default 6)")
    ap.add_argument("--exclude-tag", action="append", default=[],
                     help="drop any preset carrying this style_tag (repeatable)")
    ap.add_argument("--top", type=int, default=8)
    args = ap.parse_args()

    presets = load_presets()
    exclude = {t.lower() for t in args.exclude_tag}

    def keep(p: dict) -> bool:
        if p.get("naturalism", 0) < args.min_naturalism:
            return False
        tags = {t.lower() for t in p.get("style_tags", [])}
        if tags & exclude:
            return False
        return True

    found = sorted((p for p in presets if keep(p)), key=lambda p: -p["naturalism"])[: args.top]

    if not found:
        print("Nenhum preset passa estes critérios -- baixa --min-naturalism ou tira algum --exclude-tag.",
              file=sys.stderr)
        return 1

    print(f"{len(found)} sugestão(ões), por ordem de naturalismo:\n")
    for p in found:
        tags = ", ".join(p.get("style_tags", []))
        print(f"  [{p['naturalism']}/10] {p['id']}")
        print(f"      {p['colorist']} -- {p['film']} ({p['year']})  [{tags}]")
        print(f"      {p['description'][:140]}...")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
