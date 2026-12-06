"""Chicago tests: route_table.json semantics vs ontology.ttl and the fmam opcode enum."""
import json
import re
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")

PACK = Path(__file__).resolve().parent.parent
ONTOLOGY = PACK / "ontology.ttl"
ROUTE_JSON = PACK / "data" / "route_table.json"
FMAM_ABI = Path("/Users/sac/fmam/crates/fmam-abi/src/lib.rs")
SYNC_CMD = f"cd {PACK} && ggen sync run"
CBS = rdflib.Namespace("https://fmam.dev/ns/cloud-bi-shim#")
METHODS = {"GET", "HEAD", "POST", "PUT", "DELETE", "PATCH"}
OPHEX_RE = re.compile(r"^0x[0-9A-F]{4}$")


@pytest.fixture(scope="module")
def routes():
    if not ROUTE_JSON.is_file():
        pytest.fail(f"synced output missing: {ROUTE_JSON}; run `{SYNC_CMD}`")
    rs = json.loads(ROUTE_JSON.read_text())["routes"]
    assert rs, "route table is empty"
    return rs


@pytest.fixture(scope="module")
def graph():
    g = rdflib.Graph()
    g.parse(ONTOLOGY, format="turtle")
    return g


@pytest.fixture(scope="module")
def opcodes():
    if not FMAM_ABI.is_file():
        pytest.fail(f"LOUD_SKIP: fmam ABI source not present at {FMAM_ABI}; "
                    "opHex cannot be verified against the opcode enum")
    ops = set()
    for m in re.finditer(r"^\s*\w+\s*=\s*0x([0-9A-Fa-f]{4})\s*,", FMAM_ABI.read_text(), re.M):
        code = m.group(1).upper()
        # exclude RefusalCode statuses (0x0000 and 0xE5xx); remaining are FmamOp ids
        if code == "0000" or code.startswith("E5"):
            continue
        ops.add("0x" + code)
    assert "0x0201" in ops, "opcode enum parse failed to find DataDuckdbQuery"
    return ops


def test_method_and_path_shape(routes):
    for r in routes:
        assert r["method"] in METHODS, r["id"]
        assert r["path"].startswith("/"), r["id"]


def test_no_duplicate_method_path(routes):
    pairs = [(r["method"], r["path"]) for r in routes]
    assert len(pairs) == len(set(pairs))


def test_target_kind_in_ontology_set(routes, graph):
    allowed = {str(k) for k in graph.objects(None, CBS.targetKind)}
    assert allowed, "ontology declares no targetKind values"
    for r in routes:
        assert r["target"]["kind"] in allowed, r["id"]


def test_head_count_matches_ontology(routes, graph):
    onto_head = [e for e in graph.subjects(rdflib.RDF.type, CBS.Endpoint)
                 if str(graph.value(e, CBS.method)) == "HEAD"]
    assert onto_head, "ontology has no HEAD endpoints (vacuous)"
    assert sum(1 for r in routes if r["method"] == "HEAD") == len(onto_head)


def test_ophex_format_and_in_opcode_enum(routes, opcodes):
    seen = 0
    for r in routes:
        op = r["target"].get("opHex")
        if not op:
            continue
        seen += 1
        assert OPHEX_RE.match(op), (r["id"], op)
        assert op in opcodes, (r["id"], op)
    assert seen > 0, "no route carries an opHex (vacuous)"
