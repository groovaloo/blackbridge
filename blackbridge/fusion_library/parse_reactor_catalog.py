#!/usr/bin/env python3
"""Parse every .atom file Reactor has already synced locally into one
structured JSON catalog -- so the whole 676-package Reactor index (name,
category, author, description, what it actually installs) is documented
in the project instead of living only as opaque files on disk.

.atom files are Lua table literals (Name/Category/Author/Version/
Description/Deploy), not JSON -- parsed here with regex rather than a
real Lua parser since the format is simple and consistent enough, and
pulling in a Lua library just for this isn't worth it.

Usage:
    python3 parse_reactor_catalog.py --out reactor_catalog_full.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ATOMS_DIR = Path(
    "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Reactor/Atoms/Reactor"
)


def strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def parse_field(content: str, field: str) -> str | None:
    m = re.search(rf'{field}\s*=\s*"([^"]*)"', content)
    if m:
        return m.group(1)
    return None


def parse_description(content: str) -> str | None:
    m = re.search(r"Description\s*=\s*\[\[(.*?)\]\]", content, re.DOTALL)
    if m:
        return strip_html(m.group(1))
    m = re.search(r'Description\s*=\s*"([^"]*)"', content)
    if m:
        return strip_html(m.group(1))
    return None


def parse_deploy(content: str) -> list[str]:
    m = re.search(r"Deploy\s*=\s*\{(.*?)\n\s*\}", content, re.DOTALL)
    if not m:
        return []
    entries = re.findall(r'"([^"]+)"', m.group(1))
    return entries


def parse_atom(path: Path) -> dict:
    content = path.read_text(errors="replace")
    return {
        "id": path.stem,
        "name": parse_field(content, "Name") or path.stem,
        "category": parse_field(content, "Category") or "",
        "author": parse_field(content, "Author") or "",
        "description": parse_description(content) or "",
        "deploy_paths": parse_deploy(content),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--atoms-dir", type=Path, default=ATOMS_DIR)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    if not args.atoms_dir.exists():
        print(f"error: {args.atoms_dir} not found", file=sys.stderr)
        return 1

    atom_files = sorted(args.atoms_dir.glob("*.atom"))
    print(f"parsing {len(atom_files)} atom files...")

    catalog = []
    errors = 0
    for f in atom_files:
        try:
            catalog.append(parse_atom(f))
        except Exception as e:
            errors += 1
            catalog.append({"id": f.stem, "name": f.stem, "category": "", "author": "",
                             "description": f"[parse error: {e}]", "deploy_paths": []})

    catalog.sort(key=lambda x: (x["category"], x["name"]))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w") as fp:
        json.dump(catalog, fp, indent=2, ensure_ascii=False)

    print(f"done: {args.out} ({len(catalog)} packages, {errors} parse errors)")
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main())
