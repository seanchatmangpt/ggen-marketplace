"""Chicago tests: synced cloud-bi-shim-pack outputs vs ontology.ttl (derived via rdflib)."""
import json
import re
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")

PACK = Path(__file__).resolve().parent.parent
ONTOLOGY = PACK / "ontology.ttl"
ROUTE_JSON = PACK / "data" / "route_table.json"
DISPATCH_MD = PACK / "docs" / "DISPATCH_TABLE.md"
SYNC_CMD = f"cd {PACK} && ggen sync run"
STANDING_VOCAB = {"ALIVE", "PARTIAL_ALIVE", "PASS", "BLOCKED", "UNVERIFIED", "PARTIAL"}
CBS = rdflib.Namespace("https://fmam.dev/ns/cloud-bi-shim#")


def _require(path: Path) -> Path:
    if not path.is_file():
        pytest.fail(f"synced output missing: {path}; run `{SYNC_CMD}`")
    return path


def ontology_expectation() -> dict:
    """endpoint id -> egress bool, derived from the ontology."""
    g = rdflib.Graph()
    g.parse(ONTOLOGY, format="turtle")
    out = {}
    for e in g.subjects(rdflib.RDF.type, CBS.Endpoint):
        eid = str(g.value(e, CBS.endpointId))
        out[eid] = bool(g.value(e, CBS.egressFeeExposed).toPython())
    return out


def egress_from_table(table: dict) -> dict:
    return {r["id"]: r["egressFeeExposed"] for r in table["routes"]}


@pytest.fixture(scope="module")
def table():
    return json.loads(_require(ROUTE_JSON).read_text())


@pytest.fixture(scope="module")
def md():
    return _require(DISPATCH_MD).read_text()


def test_outputs_parse(table):
    assert isinstance(table["routes"], list) and table["routes"]
    for r in table["routes"]:
        assert isinstance(r["egressFeeExposed"], bool)
        assert r["target"]["id"] and r["target"]["kind"]


def test_egress_flag_matches_ontology_exactly(table):
    expected = ontology_expectation()
    assert expected, "ontology yielded no endpoints"
    assert any(expected.values()) and not all(expected.values())
    assert egress_from_table(table) == expected


def test_markdown_egress_matches_ontology(md):
    expected = ontology_expectation()
    section = md.split("## Routes", 1)[1].split("## Route-stub-free", 1)[0]
    header = re.search(r"^\|\s*id\s*\|(.*)\|$", section, flags=re.M)
    assert header, "routes table header row not found"
    columns = [c.strip() for c in header.group(1).split("|")]
    assert "egress" in columns, columns
    egress_idx = columns.index("egress")
    rows = re.findall(r"^\| `([^`]+)` \|(.*)\|$", section, flags=re.M)
    got = {}
    for rid, rest in rows:
        cells = [c.strip() for c in rest.split("|")]
        assert len(cells) == len(columns), (rid, cells, columns)
        got[rid] = cells[egress_idx] == "true"
    assert got == expected


def test_standing_in_closed_vocabulary(md):
    m = re.search(r"^Standing:\s*(\S+)", md, flags=re.M)
    assert m, "DISPATCH_TABLE.md carries no Standing line"
    assert m.group(1) in STANDING_VOCAB


def test_route_count_equals_ontology(table, md):
    expected = ontology_expectation()
    assert len(table["routes"]) == len(expected)
    assert {r["id"] for r in table["routes"]} == set(expected)
    section = md.split("## Routes", 1)[1].split("## Route-stub-free", 1)[0]
    assert len(re.findall(r"^\| `", section, flags=re.M)) == len(expected)


def test_head_route_count_equals_ontology(table):
    g = rdflib.Graph()
    g.parse(ONTOLOGY, format="turtle")
    onto_heads = sum(
        1 for e in g.subjects(rdflib.RDF.type, CBS.Endpoint)
        if str(g.value(e, CBS.method)) == "HEAD"
    )
    assert onto_heads > 0
    assert sum(1 for r in table["routes"] if r["method"] == "HEAD") == onto_heads


def check_table(path: Path) -> list[str]:
    """Violations of the route table file at path vs the ontology (empty == clean)."""
    expected = ontology_expectation()
    got = egress_from_table(json.loads(path.read_text()))
    problems = [f"egress mismatch {rid}: table={got.get(rid)} ontology={want}"
                for rid, want in expected.items() if got.get(rid) != want]
    problems += [f"unexpected route {rid}" for rid in got if rid not in expected]
    return problems


def test_mutation_flipped_egress_is_detected(tmp_path):
    assert check_table(_require(ROUTE_JSON)) == []  # real file is clean
    mutated = json.loads(ROUTE_JSON.read_text())
    victim = mutated["routes"][0]
    victim["egressFeeExposed"] = not victim["egressFeeExposed"]
    copy = tmp_path / "route_table.json"
    copy.write_text(json.dumps(mutated))
    problems = check_table(copy)
    assert any(victim["id"] in p for p in problems), problems
