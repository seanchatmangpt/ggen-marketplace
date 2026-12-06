"""Chicago semantics tests: SRP stage hours, VEX justifications, checklist counts/order.

Truth source: ontology.ttl (rdflib). Subjects: synced vex/vex_emitter_table.json and
docs/SRP_FIELD_CHECKLIST.md. No mocks.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib", reason="rdflib missing; cannot parse ontology/Turtle")

PACK = Path(__file__).resolve().parents[1]
ONTOLOGY = PACK / "ontology.ttl"
VEX = PACK / "vex" / "vex_emitter_table.json"
CHECKLIST = PACK / "docs" / "SRP_FIELD_CHECKLIST.md"
CRS = rdflib.Namespace("https://fmam.dev/ns/eu-cra-srp-vex#")

# CycloneDX 1.6 vulnerability analysis.justification closed set (CSAF flag labels map onto it).
CDX_JUSTIFICATIONS = {
    "code_not_present", "code_not_reachable", "requires_configuration",
    "requires_dependency", "requires_environment", "protected_by_compiler",
    "protected_at_runtime", "protected_at_perimeter", "protected_by_mitigating_control",
}


@pytest.fixture(scope="module")
def graph():
    g = rdflib.Graph()
    g.parse(ONTOLOGY, format="turtle")
    return g


@pytest.fixture(scope="module")
def stages(graph):
    rows = []
    for s in graph.subjects(rdflib.RDF.type, CRS.ReportStage):
        rows.append({
            "order": int(graph.value(s, CRS.stageOrder)),
            "name": str(graph.value(s, CRS.stageName)),
            "kind": str(graph.value(s, CRS.stageKind)),
            "hours": int(graph.value(s, CRS.deadlineHours)),
        })
    return sorted(rows, key=lambda r: r["order"])


@pytest.fixture(scope="module")
def fields(graph):
    """Ontology fields ordered by (stage order, field order)."""
    rows = []
    for f in graph.subjects(rdflib.RDF.type, CRS.SrpField):
        st = graph.value(f, CRS.inStage)
        rows.append({
            "stage": int(graph.value(st, CRS.stageOrder)),
            "order": int(graph.value(f, CRS.fieldOrder)),
            "name": str(graph.value(f, CRS.fieldName)),
            "required": graph.value(f, CRS.required).toPython(),
        })
    return sorted(rows, key=lambda r: (r["stage"], r["order"]))


def _checklist_lines():
    if not CHECKLIST.is_file():
        pytest.fail(f"missing synced output {CHECKLIST}; run ggen sync in {PACK}")
    return re.findall(r"^- \[ \] (\S+)(?: \((required|optional)\))?\s*$",
                      CHECKLIST.read_text(encoding="utf-8"), flags=re.M)


def _checklist_stage_hours():
    md = CHECKLIST.read_text(encoding="utf-8")
    rows = re.findall(r"^\| (\d+) \| (.+?) \| (\w+) \| (\d+) \|", md, flags=re.M)
    return [(int(o), n, k, int(h)) for o, n, k, h, in rows]


def test_early_warning_24h_and_notification_72h(stages):
    by_kind = {s["kind"]: s["hours"] for s in stages if s["kind"] != "final_report"}
    assert by_kind["early_warning"] == 24
    assert by_kind["notification"] == 72


def test_stage_hours_strictly_increasing_in_order(stages):
    assert [s["order"] for s in stages] == list(range(1, len(stages) + 1))
    hours = [s["hours"] for s in stages]
    assert all(a < b for a, b in zip(hours, hours[1:])), hours
    assert len(stages) >= 3, stages
    assert all(s["kind"] == "final_report" for s in stages[2:])


def test_checklist_stage_table_equals_ontology(stages):
    if not CHECKLIST.is_file():
        pytest.fail(f"missing synced output {CHECKLIST}")
    got = _checklist_stage_hours()
    want = [(s["order"], s["name"], s["kind"], s["hours"]) for s in stages]
    assert got == want


def test_not_affected_has_closed_set_justification():
    doc = json.loads(VEX.read_text(encoding="utf-8"))
    seen = 0
    for v in doc["vulnerabilities"]:
        a = v["analysis"]
        if a["state"] == "not_affected":
            seen += 1
            assert a.get("justification") in CDX_JUSTIFICATIONS, (
                f"{v['id']}: justification {a.get('justification')!r} not in CycloneDX set")
    assert seen > 0


def test_ontology_justifications_in_closed_set(graph):
    seen = 0
    for v in graph.subjects(rdflib.RDF.type, CRS.VexStatement):
        if str(graph.value(v, CRS.status)) == "not_affected":
            seen += 1
            assert str(graph.value(v, CRS.justification)) in CDX_JUSTIFICATIONS
    assert seen > 0, "ontology has no not_affected statements (vacuous)"


def test_required_optional_counts_equal_ontology(fields):
    want_req = sum(1 for f in fields if f["required"])
    want_opt = sum(1 for f in fields if not f["required"])
    lines = _checklist_lines()
    assert lines, "checklist has no '- [ ]' lines (vacuous)"
    assert want_req > 0 and want_opt > 0, (want_req, want_opt)
    got_req = sum(1 for _, m in lines if m == "required")
    got_opt = sum(1 for _, m in lines if m == "optional")
    got_names = {n for n, _ in lines}
    missing = [f["name"] for f in fields if f["name"] not in got_names]
    assert (got_req, got_opt) == (want_req, want_opt), (
        f"checklist required/optional = {got_req}/{got_opt}, ontology = {want_req}/{want_opt}; "
        f"fields missing from checklist: {missing}"
    )
    assert len(lines) == len(fields)


def test_every_checklist_line_carries_a_marker():
    unmarked = [n for n, m in _checklist_lines() if not m]
    assert unmarked == [], f"checklist lines lacking (required)/(optional): {unmarked}"


def test_checklist_field_order_equals_ontology_fieldorder(fields):
    got = [n for n, _ in _checklist_lines()]
    assert got == [f["name"] for f in fields]
