"""Corpus determinism tests for langsec-diff-fuzz-pack.

The pack has no seed CLI flag: the corpus is corpus/seeds.ndjson and the only generator is the
orchestrator's deterministic bit-flip stream (random.Random(0xA0D) over the seed list). "Same seed"
here means the same input corpus plus the same flip count; "different seed" means a different input
corpus or flip count. Everything runs the real orchestrator module / emitter script, no doubles.

The full orchestrator run needs node, go and cargo; it skips loudly (with a reason) when any is absent.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parents[1]
DRIVERS = PACK / "drivers"
SEEDS = PACK / "corpus" / "seeds.ndjson"

# Manifest: class name -> ordinal, as declared in emit_regression_vectors.py header.
CLASS_ORDINALS = {
    "duplicate-key": 0,
    "big-int": 1,
    "lone-surrogate": 2,
    "trailing-comma": 3,
    "BOM": 4,
    "comment": 5,
    "NaN": 6,
    "deep-nesting": 7,
}
# Classes declared to be (possibly) malformed under strict JSON; every other class must parse.
MALFORMED_CLASSES = {"trailing-comma", "BOM", "comment", "NaN", "lone-surrogate"}


def _load_orchestrator():
    spec = importlib.util.spec_from_file_location("diff_orchestrator_under_test", DRIVERS / "diff_orchestrator.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ORCH = _load_orchestrator()


def read_seeds(path: Path = SEEDS) -> list:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def write_flip_corpus(seeds: list, count: int, out: Path) -> bytes:
    rows = seeds + ORCH.flips(seeds, count)
    data = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode("utf-8")
    out.write_bytes(data)
    return data


def test_flips_same_input_byte_identical(tmp_path):
    seeds = read_seeds()
    a = write_flip_corpus(seeds, 4, tmp_path / "a.ndjson")
    b = write_flip_corpus(seeds, 4, tmp_path / "b.ndjson")
    assert a == b
    assert (tmp_path / "a.ndjson").read_bytes() == (tmp_path / "b.ndjson").read_bytes()
    assert len(ORCH.flips(seeds, 4)) == 4 * sum(1 for s in seeds if bytes.fromhex(s["hex"]))


def test_flips_different_input_differs(tmp_path):
    seeds = read_seeds()
    base = write_flip_corpus(seeds, 4, tmp_path / "a.ndjson")
    other_count = write_flip_corpus(seeds, 5, tmp_path / "b.ndjson")
    other_corpus = write_flip_corpus(list(reversed(seeds)), 4, tmp_path / "c.ndjson")
    assert base != other_count
    assert base != other_corpus


def test_flips_are_single_bit_mutations_of_their_seed():
    seeds = {s["id"]: s for s in read_seeds()}
    for flip in ORCH.flips(list(seeds.values()), 3):
        parent = seeds[flip["id"].split("~f")[0]]
        assert flip["class"] == parent["class"] and flip["classOrdinal"] == parent["classOrdinal"]
        a, b = bytes.fromhex(parent["hex"]), bytes.fromhex(flip["hex"])
        assert len(a) == len(b)
        assert sum(bin(x ^ y).count("1") for x, y in zip(a, b)) == 1


def test_emitter_output_byte_identical_across_runs(tmp_path):
    seeds = read_seeds()
    recs = [
        dict(s, parserA="a", parserB="b", verdict="accept/refuse", mask=i % 32, parserCount=5)
        for i, s in enumerate(seeds + ORCH.flips(seeds, 2))
    ]
    src = tmp_path / "d.ndjson"
    src.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in recs))
    dirs = []
    for name in ("v1", "v2"):
        d = tmp_path / name
        proc = subprocess.run(
            [sys.executable, str(DRIVERS / "emit_regression_vectors.py"), "--in", str(src), "--out-dir", str(d)],
            capture_output=True, text=True, cwd=PACK, timeout=60,
        )
        assert proc.returncode == 0, proc.stderr
        dirs.append(d)
    snap = [{f.name: f.read_bytes() for f in d.glob("*.aod")} for d in dirs]
    assert snap[0] and snap[0] == snap[1]


def test_every_seed_is_json_or_declared_malformed():
    seeds = read_seeds()
    assert seeds
    ids = [s["id"] for s in seeds]
    assert len(ids) == len(set(ids))
    for s in seeds:
        assert s["class"] in CLASS_ORDINALS, s["id"]
        assert s["classOrdinal"] == CLASS_ORDINALS[s["class"]], s["id"]
        raw = bytes.fromhex(s["hex"])
        try:
            json.loads(raw.decode("utf-8"), parse_constant=_reject_constant)
            parsed = True
        except (UnicodeDecodeError, ValueError):
            parsed = False
        assert parsed or s["class"] in MALFORMED_CLASSES, "%s (%s) fails strict JSON but class is not declared malformed" % (s["id"], s["class"])


def _reject_constant(name):
    raise ValueError("non-JSON constant " + name)


def test_orchestrator_rejects_nothing_in_shipped_corpus():
    ORCH.validate_seeds(read_seeds())  # raises SystemExit(3) on any malformed seed


@pytest.mark.skipif(
    not all(shutil.which(t) for t in ("node", "go", "cargo")),
    reason="LOUD_SKIP: full orchestrator run needs node, go and cargo on PATH",
)
def test_orchestrator_full_run_byte_identical_and_differs_by_flips(tmp_path):
    def run(out: Path, flips: int):
        proc = subprocess.run(
            [sys.executable, str(DRIVERS / "diff_orchestrator.py"), "--out", str(out), "--flips", str(flips)],
            capture_output=True, text=True, cwd=PACK, timeout=900,
        )
        assert proc.returncode == 0, proc.stderr
        return out.read_bytes()

    a = run(tmp_path / "a.ndjson", 2)
    b = run(tmp_path / "b.ndjson", 2)
    c = run(tmp_path / "c.ndjson", 0)
    assert a == b
    assert a != c
