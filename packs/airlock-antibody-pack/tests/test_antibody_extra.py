"""Chicago-style extra tests: real runners/falsify_rules.py subprocess on mutated corpus copies.

Mutations (1-byte flip, truncation) are derived from 20 deterministic seeds. Assertions are on
the final classification (exit code + report/refusal content), never on call counts.
"""
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parents[1]
RUNNER = PACK / "runners" / "falsify_rules.py"
RULES = PACK / "rules" / "antibody_rules.ttl"
CORPUS = PACK / "corpus" / "valid"
SEEDS = list(range(20))


def classify(rules, corpus):
    p = subprocess.run(
        [sys.executable, str(RUNNER), "--rules", str(rules), "--corpus", str(corpus)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if p.returncode == 2:
        body = json.loads(p.stderr.strip().splitlines()[-1])
        return (2, body["refusal"], None)
    report = json.loads(p.stdout)
    hits = sorted(
        (r["rule"], Path(h).name) for r in report["rules"] for h in r["hits"]
    )
    return (p.returncode, report["false_positives"], hits)


def workspace(tmp_path):
    corpus = tmp_path / "corpus"
    shutil.copytree(CORPUS, corpus)
    rules = tmp_path / "antibody_rules.ttl"
    rules.write_text(RULES.read_text(encoding="utf-8"), encoding="utf-8")
    return rules, corpus


def corpus_files():
    files = sorted(p for p in CORPUS.rglob("*") if p.is_file())
    assert files, "real corpus is empty: cannot run mutation tests"
    return files


def test_unmutated_corpus_file_yields_zero_findings(tmp_path):
    rules, corpus = workspace(tmp_path)
    for f in corpus_files():
        solo = tmp_path / ("solo_" + f.stem)
        solo.mkdir()
        shutil.copy(f, solo / f.name)
        rc, fps, hits = classify(rules, solo)
        assert (rc, fps, hits) == (0, 0, []), f.name


@pytest.mark.parametrize("seed", SEEDS)
def test_byte_flip_classification_stable(tmp_path, seed):
    rng = random.Random(seed)
    rules, corpus = workspace(tmp_path)
    target = corpus / rng.choice(corpus_files()).name
    data = bytearray(target.read_bytes())
    assert data, target.name
    data[rng.randrange(len(data))] ^= 1 << rng.randrange(8)
    target.write_bytes(bytes(data))
    first = classify(rules, corpus)
    second = classify(rules, corpus)
    assert first == second
    assert first[0] in (0, 1, 2)


@pytest.mark.parametrize("seed", SEEDS)
def test_truncation_classification_stable(tmp_path, seed):
    rng = random.Random(1000 + seed)
    rules, corpus = workspace(tmp_path)
    target = corpus / rng.choice(corpus_files()).name
    data = target.read_bytes()
    target.write_bytes(data[: rng.randrange(len(data))])
    first = classify(rules, corpus)
    second = classify(rules, corpus)
    assert first == second
    assert first[0] in (0, 1, 2)
    # a prefix of a valid non-hostile file cannot create an aligned ff-run
    assert first[0] == 0, first
