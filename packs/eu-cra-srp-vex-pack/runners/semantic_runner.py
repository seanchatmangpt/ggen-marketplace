#!/usr/bin/env python3
# Copied from packs/langsec-cartridge-pack/runners/semantic_runner.py (itself copied from
# packs/interchangeable-parts-qualification-pack/runners/semantic_runner.py).
# Local deltas (this pack's witnesses are single-domain fragments, one per gate stem):
#   1. only the gate named by --gate is evaluated (not every gate in gates/);
#   2. SHACL runs only when ontology/shapes.ttl exists (this pack ships a datatype-only shapes file).
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rdflib import Graph

PACK_ROOT = Path(__file__).resolve().parents[1]
GATES_DIR = PACK_ROOT / "gates"
SHAPES = PACK_ROOT / "ontology" / "shapes.ttl"
ONTOLOGY = PACK_ROOT / "ontology.ttl"


def load_graph(path: Path) -> Graph:
    graph = Graph()
    graph.parse(path, format="turtle")
    return graph


def gate_rows(gate_path: Path, data: Graph) -> list:
    return list(data.query(gate_path.read_text(encoding="utf-8")))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate", type=Path, required=True)
    parser.add_argument("--witness", type=Path, required=True)
    parser.add_argument("--expectation", choices=("pass", "fail"), required=True)
    args = parser.parse_args()

    try:
        witness_path = args.witness.resolve()
        gate_path = args.gate.resolve()
        if not witness_path.is_file() or not gate_path.is_file():
            raise FileNotFoundError("gate or witness missing")
        data = load_graph(witness_path)
        if not list(GATES_DIR.glob("*.rq")):
            raise FileNotFoundError("no semantic gates")
    except (OSError, FileNotFoundError) as error:
        print(json.dumps({"refusal": "REFUSED_STRUCTURAL", "error": str(error)}), file=sys.stderr)
        return 3

    if args.expectation == "pass":
        if SHAPES.is_file():
            from pyshacl import validate as shacl_validate

            conforms, _, _ = shacl_validate(
                data_graph=data,
                shacl_graph=str(SHAPES),
                ont_graph=str(ONTOLOGY),
                inference="none",
                advanced=True,
            )
            if not conforms:
                print(json.dumps({"refusal": "REFUSED_SHACL"}), file=sys.stderr)
                return 2
        rows = gate_rows(gate_path, data)
        if rows:
            print(json.dumps({"refusal": "REFUSED_GATE_ROWS_ON_PASS", "gates": {gate_path.stem: len(rows)}}), file=sys.stderr)
            return 2
        print(json.dumps({"observed": "pass", "gates_run": [gate_path.stem], "rows": 0}))
        return 0

    rows = gate_rows(gate_path, data)
    if not rows:
        print(json.dumps({"refusal": "REFUSED_EXPECTED_GATE_DID_NOT_FIRE", "gate": gate_path.stem}), file=sys.stderr)
        return 2
    print(json.dumps({"observed": "fail", "gate": gate_path.stem, "rows": len(rows)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
