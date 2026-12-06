"""Chicago tests over the synced procurement outputs (manifest + FAQ).

Reads real files produced by `ggen sync run`; asserts final state against the
pack ontology parsed with rdflib. No mocks.
"""
import json
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parent.parent
MARKET = PACK.parent
MANIFEST = PACK / ".well-known" / "procurement-manifest.json"
FAQ = PACK / "docs" / "PROCUREMENT_FAQ.md"
ONTOLOGY = PACK / "ontology.ttl"
REVOPS = MARKET / "revops-aleph-2027-pack"

SCHEMA = "https://schema.org/"
DCT = "http://purl.org/dc/terms/"
SKOS = "http://www.w3.org/2004/02/skos/core#"
CATEGORIES = {"SECURITY_POSTURE", "PRICING", "DEADLINE_COVERAGE", "DATA_RESIDENCY"}
SOURCE_PREFIXES = ("urn:fmam:receipt:", "urn:fmam:pack:")
HINT = "run `ggen sync run --skip-ea-admission` in packs/procurement-agent-surface-pack"


def _require(path):
    if not path.is_file():
        pytest.fail(f"{path} missing: {HINT}")


@pytest.fixture(scope="module")
def manifest():
    _require(MANIFEST)
    raw = MANIFEST.read_bytes()
    return raw, json.loads(raw)


@pytest.fixture(scope="module")
def faq():
    _require(FAQ)
    return FAQ.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def onto():
    rdflib = pytest.importorskip("rdflib", reason="rdflib required to parse ontology")
    g = rdflib.Graph()
    g.parse(str(ONTOLOGY), format="turtle")
    return g


@pytest.fixture(scope="module")
def revops_subjects():
    return _pack_subjects("revops-aleph-2027-pack")


def _pack_subjects(pack_name):
    """URI subjects of every Turtle file in a sibling pack; missing files fail loudly."""
    rdflib = pytest.importorskip("rdflib", reason="rdflib required to parse pack ontology")
    root = MARKET / pack_name
    files = sorted(root.glob("*.ttl")) + sorted((root / "offers").glob("*.ttl"))
    if not files:
        pytest.fail(f"no Turtle files for {pack_name} under {root}")
    g = rdflib.Graph()
    for f in files:
        g.parse(str(f), format="turtle")
    return {str(s) for s in set(g.subjects()) if isinstance(s, rdflib.URIRef)}


def _receipt_exists(receipt_id):
    root = Path("/Users/sac/fmam/receipts")
    if not root.is_dir():
        pytest.fail(f"receipt root {root} missing; cannot resolve urn:fmam:receipt:{receipt_id}")
    return any(root.rglob(f"{receipt_id}*"))


def test_manifest_valid_json_within_cap(manifest):
    raw, data = manifest
    assert isinstance(data, dict)
    assert len(raw) <= 10240


def test_four_categories_each_have_answer(manifest):
    _, data = manifest
    cat_of = {q["id"]: q["category"] for q in data["questions"]}
    assert set(cat_of.values()) == CATEGORIES
    answered = {cat_of[a["question"]] for a in data["answers"]}
    assert answered == CATEGORIES


def test_every_answer_source_lawful(manifest, revops_subjects):
    _, data = manifest
    assert data["answers"]
    pack_cache = {"revops-aleph-2027-pack": revops_subjects}
    for a in data["answers"]:
        s = a["source"]
        assert s.startswith(SOURCE_PREFIXES), (a["id"], s)
        if s.startswith("urn:fmam:receipt:"):
            rid = s[len("urn:fmam:receipt:"):]
            assert rid and _receipt_exists(rid), (a["id"], s, "no receipt file")
        else:
            rest = s[len("urn:fmam:pack:"):]
            pack_name, sep, local = rest.partition(":")
            assert sep and local, (a["id"], s, "pack source needs pack:subject")
            if pack_name not in pack_cache:
                pack_cache[pack_name] = _pack_subjects(pack_name)
            assert s in pack_cache[pack_name], (a["id"], s, "not a Turtle subject")


def test_counts_equal_ontology(manifest, onto):
    import rdflib

    _, data = manifest
    S = rdflib.Namespace(SCHEMA)
    ident = rdflib.URIRef(DCT + "identifier")
    onto_q = {str(onto.value(q, ident)) for q in onto.subjects(rdflib.RDF.type, S.Question)}
    onto_a = {str(onto.value(a, ident)) for a in onto.subjects(rdflib.RDF.type, S.Answer)}
    man_q = {q["id"] for q in data["questions"]}
    man_a = {a["id"] for a in data["answers"]}
    assert onto_q and onto_a
    assert len(man_q) == len(data["questions"]) and len(man_a) == len(data["answers"])
    assert man_q == onto_q, (man_q ^ onto_q)
    assert man_a == onto_a, (man_a ^ onto_a)


def test_faq_mentions_every_question(faq, onto):
    import rdflib

    S = rdflib.Namespace(SCHEMA)
    names = [str(o) for q in onto.subjects(rdflib.RDF.type, S.Question)
             for o in onto.objects(q, S.name)]
    assert names
    headings = {ln[3:].strip() for ln in faq.splitlines() if ln.startswith("## ")}
    missing = [n for n in names if n not in headings]
    assert not missing, missing
