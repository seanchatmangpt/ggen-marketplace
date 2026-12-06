#!/usr/bin/env python3
"""Gate-witness runner (sibling of interchangeable-parts-qualification-pack/runners).

Adapted for this pack: witnesses here are deliberately partial graphs (a lone Regulation, a
lone SwitchCharge), so cross-gate expectations do not hold (gate 040 fires on any graph with
no clock). The court is per-gate: a pass witness yields zero rows from its own gate, a fail
witness yields at least one row from its own gate. Shapes live in ontology.ttl; they are not
applied to witnesses because pass witnesses are intentionally incomplete.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rdflib import Graph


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
        data = Graph()
        data.parse(witness_path, format="turtle")
        rows = list(data.query(gate_path.read_text(encoding="utf-8")))
    except Exception as error:  # fail closed on any parse/query error
        print(json.dumps({"refusal": "REFUSED_STRUCTURAL", "error": str(error)}), file=sys.stderr)
        return 3

    gate = gate_path.stem
    if args.expectation == "pass":
        if rows:
            print(json.dumps({"refusal": "REFUSED_GATE_ROWS_ON_PASS", "gate": gate, "rows": len(rows)}),
                  file=sys.stderr)
            return 2
        print(json.dumps({"observed": "pass", "gate": gate, "rows": 0}))
        return 0

    if not rows:
        print(json.dumps({"refusal": "REFUSED_EXPECTED_GATE_DID_NOT_FIRE", "gate": gate}), file=sys.stderr)
        return 2
    print(json.dumps({"observed": "fail", "gate": gate, "rows": len(rows)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
