#!/usr/bin/env python3
"""Canonical pack count: the number of packs/*/pack.toml files.

Stray files and directories without pack.toml are not packs.
"""
from __future__ import annotations

import sys
from pathlib import Path


def count_packs(packs_dir: Path) -> int:
    packs_dir = Path(packs_dir)
    if not packs_dir.is_dir():
        raise FileNotFoundError(f"packs directory not found: {packs_dir}")
    return sum(1 for d in packs_dir.iterdir() if d.is_dir() and (d / "pack.toml").is_file())


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent / "packs"
    try:
        print(count_packs(root))
    except FileNotFoundError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
