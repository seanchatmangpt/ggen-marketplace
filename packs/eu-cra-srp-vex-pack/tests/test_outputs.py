"""Chicago tests over the synced outputs of eu-cra-srp-vex-pack.

Outputs (per templates/*.tera frontmatter `to:`):
  vex/vex_emitter_table.json, docs/SRP_FIELD_CHECKLIST.md
Truth source: ontology.ttl (parsed with rdflib). No mocks.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib", reason="rdflib missing; cannot parse ontology/Turtle")

PACK = Path(__file__).resolve().parents[1]
ONTOLOGY = PACK / "ontology.ttl"
VEX_REL = Path("vex/vex_emitter_table.json")
CHECKLIST_REL = Path("docs/SRP_FIELD_CHECKLIST.md")
RUNNER = PACK / "runners" / "semantic_runner.py"
GATE_020 = PACK / "gates" / "020_vex_not_affected.rq"

CRS = rdflib.Namespace("https://fmam.dev/ns/eu-cra-srp-vex#")
VEX_STATES = {"not_affected", "affected", "under_investigation"}
CYCLONEDX_VEX_STATES = {
    "resolved", "resolved_with_pedigree", "exploitable", "in_triage",
    "false_positive", "not_affected",
}


def _require_outputs(root: Path) -> None:
    for rel in (VEX_REL, CHECKLIST_REL):
        if not (root / rel).is_file():
            pytest.fail(
                f"missing synced output {root / rel}; run `ggen sync` in {PACK} "
                "(ggen sync run) to manufacture it"
            )


@pytest.fixture(scope="module")
def graph():
    g = rdflib.Graph()
    g.parse(ONTOLOGY, format="turtle")
    return g


@pytest.fixture(scope="module")
def truth(graph):
    fields = []
    for f in graph.subjects(rdflib.RDF.type, CRS.SrpField):
        fields.append((
            str(graph.value(f, CRS.fieldName)),
            graph.value(f, CRS.required).toPython(),
        ))
    stages = [str(graph.value(s, CRS.stageName)) for s in graph.subjects(rdflib.RDF.type, CRS.ReportStage)]
    vex = {}
    for v in graph.subjects(rdflib.RDF.type, CRS.VexStatement):
        b = graph.value(v, CRS.forBit)
        vex[str(graph.value(v, CRS.vexId))] = {
            "status": str(graph.value(v, CRS.status)),
            "cwe": int(graph.value(b, CRS.cwe)),
            "bit": int(graph.value(b, CRS.bit)),
            "mask": int(graph.value(v, CRS.cweUnlockMask)),
            "justification": str(graph.value(v, CRS.justification) or ""),
        }
    return {"fields": fields, "stages": stages, "vex": vex}


def check_outputs(root: Path, truth) -> list[str]:
    """Return list of violations for the outputs under root (empty == clean)."""
    problems: list[str] = []
    try:
        doc = json.loads((root / VEX_REL).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"vex json unparseable: {e}"]
    md = (root / CHECKLIST_REL).read_text(encoding="utf-8")
    for name, _ in truth["fields"]:
        if not re.search(rf"^- \[ \] {re.escape(name)} ", md, flags=re.M):
            problems.append(f"checklist missing field label {name}")
    for stage in truth["stages"]:
        if stage not in md:
            problems.append(f"checklist missing stage {stage}")
    ids = {v.get("id") for v in doc.get("vulnerabilities", [])}
    for vid in truth["vex"]:
        if vid not in ids:
            problems.append(f"vex missing statement {vid}")
    return problems


def test_outputs_exist_and_json_parses():
    _require_outputs(PACK)
    doc = json.loads((PACK / VEX_REL).read_text(encoding="utf-8"))
    assert doc["bomFormat"] == "CycloneDX"
    assert isinstance(doc["vulnerabilities"], list)
    assert doc["vulnerabilities"], "vulnerabilities list is empty (vacuous)"


def test_ontology_and_witnesses_parse_as_turtle():
    g = rdflib.Graph()
    g.parse(ONTOLOGY, format="turtle")
    assert len(g) > 0
    for w in sorted((PACK / "witnesses").rglob("*.ttl")):
        rdflib.Graph().parse(w, format="turtle")


def test_required_labels_all_present(truth):
    _require_outputs(PACK)
    assert check_outputs(PACK, truth) == []


def test_vex_status_in_closed_vocabulary(truth):
    _require_outputs(PACK)
    doc = json.loads((PACK / VEX_REL).read_text(encoding="utf-8"))
    assert doc["vulnerabilities"], "vulnerabilities list is empty (vacuous)"
    for v in doc["vulnerabilities"]:
        state = v["analysis"]["state"]
        # ontology vocabulary (crs:status) is the authority the emitter copies.
        assert state in VEX_STATES, f"{v['id']}: {state!r}"
        if state == "not_affected":
            assert v["analysis"]["justification"], f"{v['id']} not_affected without justification"


def test_counts_and_values_equal_ontology(truth):
    _require_outputs(PACK)
    doc = json.loads((PACK / VEX_REL).read_text(encoding="utf-8"))
    out = {v["id"]: v for v in doc["vulnerabilities"]}
    assert len(doc["vulnerabilities"]) == len(truth["vex"]) == len(out)
    assert set(out) == set(truth["vex"])
    for vid, t in truth["vex"].items():
        o = out[vid]
        props = {p["name"]: p["value"] for p in o["properties"]}
        assert o["analysis"]["state"] == t["status"]
        assert o["cwes"] == [t["cwe"]]
        assert props["fmam:cwe_bit"] == str(t["bit"])
        assert props["fmam:cwe_unlock_mask"] == str(t["mask"])
    md = (PACK / CHECKLIST_REL).read_text(encoding="utf-8")
    assert len(re.findall(r"^- \[ \] ", md, flags=re.M)) == len(truth["fields"])


def test_checklist_required_marker_matches_ontology(truth):
    _require_outputs(PACK)
    md = (PACK / CHECKLIST_REL).read_text(encoding="utf-8")
    for name, required in truth["fields"]:
        want = "(required)" if required else "(optional)"
        assert f"- [ ] {name} {want}" in md, (
            f"{name}: ontology required={required} but checklist lacks {want}; "
            "fix templates/docs/SRP_FIELD_CHECKLIST.md.tera then re-run ggen sync"
        )


def test_mutation_deleting_label_is_detected(tmp_path, truth):
    _require_outputs(PACK)
    root = tmp_path / "pack"
    for rel in (VEX_REL, CHECKLIST_REL):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PACK / rel, root / rel)
    assert check_outputs(root, truth) == []
    victim = next(n for n, req in truth["fields"] if req)
    p = root / CHECKLIST_REL
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    anchor = re.compile(rf"^- \[ \] {re.escape(victim)} ")
    kept = [ln for ln in lines if not anchor.match(ln)]
    assert len(kept) == len(lines) - 1, "expected exactly one checklist line for victim"
    p.write_text("".join(kept), encoding="utf-8")
    assert any(victim in m for m in check_outputs(root, truth))


def _run_runner(witness: Path, expectation: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(RUNNER), "--gate", str(GATE_020),
         "--witness", str(witness), "--expectation", expectation],
        capture_output=True, text=True, timeout=120,
    )


def test_runner_refuses_ontology_with_justification_deleted(tmp_path):
    """Pack's own gate: baseline ontology does not fire gate 020; mutated one does."""
    base = _run_runner(ONTOLOGY, "fail")
    assert base.returncode == 2, base.stderr  # REFUSED_EXPECTED_GATE_DID_NOT_FIRE
    assert "REFUSED_EXPECTED_GATE_DID_NOT_FIRE" in base.stderr

    mutated = tmp_path / "ontology_mutated.ttl"
    text = ONTOLOGY.read_text(encoding="utf-8")
    needle = '    crs:justification "protected_by_mitigating_control" ;\n'
    assert needle in text
    mutated.write_text(text.replace(needle, "", 1), encoding="utf-8")
    hit = _run_runner(mutated, "fail")
    assert hit.returncode == 0, hit.stderr
    assert json.loads(hit.stdout)["observed"] == "fail"
    assert json.loads(hit.stdout)["rows"] >= 1
