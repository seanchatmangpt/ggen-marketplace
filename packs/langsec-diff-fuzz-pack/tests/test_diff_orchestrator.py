"""Chicago-style tests for the langsec-diff-fuzz-pack drivers, orchestrator and vector emitter.

Every test runs the real driver/orchestrator as a subprocess; nothing is mocked.
Node is required for the cross-parser tests: pytest.skip with a reason when absent.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parents[1]
DRIVERS = PACK / "drivers"
SEEDS = PACK / "corpus" / "seeds.ndjson"
NODE = shutil.which("node")

needs_node = pytest.mark.skipif(NODE is None, reason="LOUD_SKIP: node binary not on PATH")


def load_seeds() -> dict:
    out = {}
    for line in SEEDS.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            out[rec["id"]] = rec
    return out


def run_driver(argv: list, seed_ids: list) -> dict:
    seeds = load_seeds()
    payload = "".join(json.dumps({"id": i, "hex": seeds[i]["hex"]}) + "\n" for i in seed_ids)
    proc = subprocess.run(argv, input=payload, capture_output=True, text=True, cwd=PACK, timeout=60)
    assert proc.returncode == 0, proc.stderr
    rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    assert [r["id"] for r in rows] == seed_ids
    for r in rows:
        assert set(r) == {"id", "verdict", "detail"}
        assert r["verdict"] in ("accept", "refuse")
        assert isinstance(r["detail"], str)
    return {r["id"]: r["verdict"] for r in rows}


def node_verdicts(ids):
    return run_driver([NODE, str(DRIVERS / "diff_node.mjs")], ids)


def py_verdicts(ids):
    return run_driver([sys.executable, str(DRIVERS / "diff_python.py")], ids)


# (1) schema on all real seeds
@needs_node
def test_node_driver_schema_on_all_seeds():
    ids = list(load_seeds())
    assert set(node_verdicts(ids)) == set(ids)


def test_python_driver_schema_on_all_seeds():
    ids = list(load_seeds())
    assert set(py_verdicts(ids)) == set(ids)


# (2) real differentials computed by running both drivers
@needs_node
@pytest.mark.parametrize("seed_id", ["S-NAN-1", "S-BOM-1"])
def test_known_differential_seeds_disagree(seed_id):
    n = node_verdicts([seed_id])[seed_id]
    p = py_verdicts([seed_id])[seed_id]
    assert n != p, "node=%s python=%s" % (n, p)


@needs_node
def test_nan_direction():
    assert node_verdicts(["S-NAN-1"])["S-NAN-1"] == "refuse"
    assert py_verdicts(["S-NAN-1"])["S-NAN-1"] == "accept"


# (3) agreement controls (duplicate keys, big int, plain object, trailing comma)
@needs_node
@pytest.mark.parametrize("seed_id", ["S-DUP-1", "S-BIGINT-1", "S-COMMA-1", "S-COMMENT-1", "S-SURR-2"])
# S-SURR-2 ({"a":"<ED A0 80>"}): node's non-fatal TextDecoder maps the bytes to U+FFFD and accepts;
# python json.loads(bytes) decodes with 'surrogatepass' and also accepts. Both accept: agreement.
def test_agreement_seeds(seed_id):
    assert node_verdicts([seed_id])[seed_id] == py_verdicts([seed_id])[seed_id]


@needs_node
def test_plain_object_agrees_and_accepted():
    payload = json.dumps({"id": "ctl", "hex": b'{"a":1}'.hex()}) + "\n"
    out = []
    for argv in ([NODE, str(DRIVERS / "diff_node.mjs")], [sys.executable, str(DRIVERS / "diff_python.py")]):
        proc = subprocess.run(argv, input=payload, capture_output=True, text=True, cwd=PACK, timeout=60)
        assert proc.returncode == 0, proc.stderr
        out.append(json.loads(proc.stdout.splitlines()[0])["verdict"])
    assert out == ["accept", "accept"]


# (4) orchestrator typed refusals, real subprocess
def run_orch(args, path_env=None):
    env = dict(os.environ)
    if path_env is not None:
        env["PATH"] = path_env
    return subprocess.run(
        [sys.executable, str(DRIVERS / "diff_orchestrator.py")] + args,
        capture_output=True,
        text=True,
        env=env,
        cwd=PACK,
        timeout=120,
    )


def test_orchestrator_missing_seed_corpus_exits_3(tmp_path):
    proc = run_orch(["--seeds", str(tmp_path / "nope.ndjson"), "--out", str(tmp_path / "o.ndjson")])
    assert proc.returncode == 3
    assert "REFUSED:SEED_CORPUS_MISSING" in proc.stderr


def test_orchestrator_missing_driver_binary_exits_3(tmp_path):
    empty = tmp_path / "emptybin"
    empty.mkdir()
    out = tmp_path / "o.ndjson"
    proc = run_orch(["--seeds", str(SEEDS), "--out", str(out)], path_env=str(empty))
    assert proc.returncode == 3
    assert "REFUSED:DRIVER_PREREQUISITE_MISSING v8-json-parse" in proc.stderr
    assert not out.exists()


def test_orchestrator_malformed_seed_exits_3(tmp_path):
    seeds = tmp_path / "bad.ndjson"
    seeds.write_text(json.dumps({"id": "X", "class": "big-int", "classOrdinal": 1, "hex": 5}) + "\n")
    out = tmp_path / "o.ndjson"
    proc = run_orch(["--seeds", str(seeds), "--out", str(out)])
    assert proc.returncode == 3
    assert "REFUSED:MALFORMED_SEED X" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert not out.exists()


@pytest.mark.parametrize(
    "record, label",
    [
        ({"id": "ODD", "class": "c", "classOrdinal": 1, "hex": "abc"}, "ODD"),
        ({"id": "NONHEX", "class": "c", "classOrdinal": 1, "hex": "zz"}, "NONHEX"),
        ({"id": "NOHEX", "class": "c", "classOrdinal": 1}, "NOHEX"),
        ({"class": "c", "classOrdinal": 1, "hex": "00"}, "<no-id>"),
        ({"id": 7, "class": "c", "classOrdinal": 1, "hex": "00"}, "<no-id>"),
        ([1, 2], "<no-id>"),
        ("just a string", "<no-id>"),
    ],
    ids=["odd-length", "non-hex", "missing-hex", "missing-id", "non-string-id", "array-line", "string-line"],
)
def test_orchestrator_malformed_seed_variants_exit_3(tmp_path, record, label):
    seeds = tmp_path / "bad.ndjson"
    seeds.write_text(json.dumps(record) + "\n")
    out = tmp_path / "o.ndjson"
    proc = run_orch(["--seeds", str(seeds), "--out", str(out)])
    assert proc.returncode == 3, proc.stderr
    assert "REFUSED:MALFORMED_SEED " + label in proc.stderr
    assert "Traceback" not in proc.stderr
    assert not out.exists()


def test_orchestrator_malformed_seed_among_valid_exits_3_before_any_driver(tmp_path):
    seeds = tmp_path / "mixed.ndjson"
    seeds.write_text(
        json.dumps({"id": "OK", "class": "c", "classOrdinal": 1, "hex": "7b7d"}) + "\n"
        + json.dumps({"id": "BAD", "class": "c", "classOrdinal": 1, "hex": "7b7"}) + "\n"
    )
    out = tmp_path / "o.ndjson"
    proc = run_orch(["--seeds", str(seeds), "--out", str(out), "--flips", "2"])
    assert proc.returncode == 3
    assert "REFUSED:MALFORMED_SEED BAD" in proc.stderr
    assert not out.exists()


# Exit 4: seed validation guarantees drivers only ever receive well-formed hex, and both real
# drivers (diff_node.mjs, diff_python.py) catch every parse error into a refuse verdict, so no
# seed content reaches DRIVER_FAILED. The crash is reached through the environment instead: a real
# executable named `node` earlier on PATH that exits non-zero (a hand-written driver, not a mock).
@pytest.mark.skipif(os.name != "posix", reason="LOUD_SKIP: needs a POSIX shell script as crashing driver")
def test_orchestrator_driver_crash_exits_4(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    fake = bindir / "node"
    fake.write_text("#!/bin/sh\necho driver-exploded >&2\nexit 1\n")
    fake.chmod(0o755)
    seeds = tmp_path / "ok.ndjson"
    seeds.write_text(json.dumps({"id": "X", "class": "c", "classOrdinal": 1, "hex": "7b7d"}) + "\n")
    out = tmp_path / "o.ndjson"
    proc = run_orch(
        ["--seeds", str(seeds), "--out", str(out)],
        path_env=str(bindir) + os.pathsep + os.environ.get("PATH", ""),
    )
    assert proc.returncode == 4, proc.stderr
    assert "REFUSED:DRIVER_FAILED v8-json-parse rc=1" in proc.stderr
    assert "driver-exploded" in proc.stderr
    assert not out.exists()


# (5) regression vector emitter contract: only hex bytes and integers
def run_emit(src, out_dir):
    return subprocess.run(
        [sys.executable, str(DRIVERS / "emit_regression_vectors.py"), "--in", str(src), "--out-dir", str(out_dir)],
        capture_output=True,
        text=True,
        cwd=PACK,
        timeout=60,
    )


def test_emitter_missing_input_exits_3(tmp_path):
    proc = run_emit(tmp_path / "none.ndjson", tmp_path / "v")
    assert proc.returncode == 3
    assert "REFUSED:DISAGREEMENTS_MISSING" in proc.stderr


def test_emitter_vectors_are_zero_string(tmp_path):
    seeds = load_seeds()
    src = tmp_path / "d.ndjson"
    recs = []
    for sid, mask in (("S-NAN-1", 2), ("S-BOM-1", 2), ("S-SURR-2", 1)):
        s = seeds[sid]
        recs.append({"id": sid, "class": s["class"], "classOrdinal": s["classOrdinal"], "hex": s["hex"],
                     "parserA": "a", "parserB": "b", "verdict": "accept/refuse", "mask": mask, "parserCount": 5})
    # duplicate hex must collapse to one vector
    recs.append(dict(recs[0], parserB="c"))
    src.write_text("".join(json.dumps(r) + "\n" for r in recs))
    out_dir = tmp_path / "vectors"
    proc = run_emit(src, out_dir)
    assert proc.returncode == 0, proc.stderr
    files = sorted(out_dir.glob("*.aod"))
    assert len(files) == 3
    line_re = [
        re.compile(r"^AOD 1$"),
        re.compile(r"^input=[0-9a-f]+$"),
        re.compile(r"^class=[0-9]+$"),
        re.compile(r"^mask=[0-9]+$"),
        re.compile(r"^parsers=[0-9]+$"),
    ]
    inputs = set()
    for f in files:
        data = f.read_bytes()
        assert data.isascii()
        lines = data.decode("ascii").split("\n")
        assert lines[-1] == "" and len(lines) == 6
        for rx, line in zip(line_re, lines[:5]):
            assert rx.match(line), (f.name, line)
        inputs.add(lines[1][len("input="):])
    assert inputs == {seeds[s]["hex"] for s in ("S-NAN-1", "S-BOM-1", "S-SURR-2")}
