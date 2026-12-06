"""Chicago-style tests: real subprocess runs of runners/falsify_rules.py on temp copies."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

PACK = Path(__file__).resolve().parents[1]
RUNNER = PACK / "runners" / "falsify_rules.py"
RULES = PACK / "rules" / "antibody_rules.ttl"
CORPUS = PACK / "corpus" / "valid"

AB002_PATTERN = '"^(?:[0-9a-f]{2})*?(ff){16,}"'


def run(rules, corpus):
    p = subprocess.run(
        [sys.executable, str(RUNNER), "--rules", str(rules), "--corpus", str(corpus)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    return p.returncode, p.stdout, p.stderr


def refusal(stderr):
    return json.loads(stderr.strip().splitlines()[-1])


def make_workspace(tmp_path, rules_text=None):
    corpus = tmp_path / "corpus"
    shutil.copytree(CORPUS, corpus)
    rules = tmp_path / "antibody_rules.ttl"
    rules.write_text(RULES.read_text(encoding="utf-8") if rules_text is None else rules_text,
                     encoding="utf-8")
    return rules, corpus


def test_pristine_rules_clean(tmp_path):
    rules, corpus = make_workspace(tmp_path)
    rc, out, err = run(rules, corpus)
    assert rc == 0, err
    report = json.loads(out)
    assert report["false_positives"] == 0
    assert [r["rule"] for r in report["rules"]] == ["AB-001", "AB-002"]


def test_extra_rule_segment_refused(tmp_path):
    text = RULES.read_text(encoding="utf-8") + (
        "# --- RULE AB-999 cluster=rogue ---\n"
        'ab:x sh:pattern "^zz" .\n'
    )
    rules, corpus = make_workspace(tmp_path, text)
    rc, _, err = run(rules, corpus)
    assert rc == 2
    r = refusal(err)
    assert r["refusal"] == "REFUSED_UNEXPECTED_RULE"
    assert "AB-999" in r["detail"]


def test_duplicate_pattern_in_segment_refused(tmp_path):
    text = RULES.read_text(encoding="utf-8")
    marker = "# --- RULE AB-002"
    head, tail = text.split(marker, 1)
    head += '  ab:extra sh:pattern "^aa" .\n'
    rules, corpus = make_workspace(tmp_path, head + marker + tail)
    rc, _, err = run(rules, corpus)
    assert rc == 2
    r = refusal(err)
    assert r["refusal"] == "REFUSED_PATTERN_COUNT"
    assert r["detail"].startswith("AB-001")


def test_match_all_rule_is_false_positive(tmp_path):
    text = RULES.read_text(encoding="utf-8")
    assert AB002_PATTERN in text
    rules, corpus = make_workspace(tmp_path, text.replace(AB002_PATTERN, '".*"'))
    rc, out, _ = run(rules, corpus)
    assert rc == 1
    report = json.loads(out)
    ab2 = next(r for r in report["rules"] if r["rule"] == "AB-002")
    assert ab2["false_positives"] >= 1
    assert any(h.endswith("001_hello.txt") for h in ab2["hits"])
    assert any(h.endswith("002_json.txt") for h in ab2["hits"])


def test_empty_corpus_refused(tmp_path):
    rules, _ = make_workspace(tmp_path)
    empty = tmp_path / "empty"
    empty.mkdir()
    rc, _, err = run(rules, empty)
    assert rc == 2
    assert refusal(err)["refusal"] == "REFUSED_EMPTY_CORPUS"


def test_oversize_rule_refused(tmp_path):
    text = RULES.read_text(encoding="utf-8").rstrip("\n") + "\n" + "# pad\n" * 250
    rules, corpus = make_workspace(tmp_path, text)
    rc, _, err = run(rules, corpus)
    assert rc == 2
    r = refusal(err)
    assert r["refusal"] == "REFUSED_RULE_OVER_SIZE"
    size = int(re.search(r"size=(\d+)", r["detail"]).group(1))
    assert size > 1024


def test_near_miss_vs_byte_aligned_ff_run():
    ab002 = re.compile(json.loads(AB002_PATTERN))
    near_miss = (b"\x0f" + b"\xff" * 15 + b"\xf0").hex()
    aligned = (b"\xff" * 16).hex()
    assert not ab002.search(near_miss)
    assert ab002.search(aligned)


def test_aligned_ff_run_in_corpus_is_caught_by_runner(tmp_path):
    rules, corpus = make_workspace(tmp_path)
    (corpus / "hostile.bin").write_bytes(b"\xff" * 16)
    rc, out, _ = run(rules, corpus)
    assert rc == 1
    ab2 = next(r for r in json.loads(out)["rules"] if r["rule"] == "AB-002")
    assert any(h.endswith("hostile.bin") for h in ab2["hits"])
    assert not any("nearMissHex" in h for h in ab2["hits"])
