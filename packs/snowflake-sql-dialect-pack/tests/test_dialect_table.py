"""Chicago tests for the synced Snowflake dialect table and rewrite-rules doc.

Reads the real files produced by `ggen sync` and the real bank_02_data.rs gate source.
Absent synced outputs FAIL (never skip) naming the sync command.
"""

import json
import re
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parent.parent
TABLE = PACK / "dialect" / "snowflake_dialect_table.json"
RULES_MD = PACK / "docs" / "REWRITE_RULES.md"
ONTOLOGY = PACK / "ontology.ttl"
GATE_SRC = Path("/Users/sac/fmam/crates/fmam-core/src/bank_02_data.rs")

SYNC_CMD = f"cd {PACK} && ggen sync"
STANDINGS = {"SUPPORTED", "REWRITE", "UNSUPPORTED"}
EXPECTED_COUNTS = {"SUPPORTED": 14, "REWRITE": 8, "UNSUPPORTED": 12}
SQD = "https://fmam.dev/ns/snowflake-sql-dialect#"


@pytest.fixture(scope="module")
def constructs():
    if not TABLE.is_file():
        pytest.fail(f"{TABLE} missing: run `{SYNC_CMD}` to generate it")
    data = json.loads(TABLE.read_text(encoding="utf-8"))
    return data["constructs"]


@pytest.fixture(scope="module")
def rules_md():
    if not RULES_MD.is_file():
        pytest.fail(f"{RULES_MD} missing: run `{SYNC_CMD}` to generate it")
    return RULES_MD.read_text(encoding="utf-8")


def _by_standing(constructs, standing):
    return [c for c in constructs if c["standing"] == standing]


def test_34_constructs_unique_ids(constructs):
    ids = [c["id"] for c in constructs]
    assert len(ids) == 34
    assert len(set(ids)) == 34


def test_each_construct_has_exactly_one_valid_standing(constructs):
    for c in constructs:
        assert isinstance(c["standing"], str), c["id"]
        assert c["standing"] in STANDINGS, (c["id"], c["standing"])


def test_standing_counts_14_8_12(constructs):
    counts = {s: len(_by_standing(constructs, s)) for s in STANDINGS}
    assert counts == EXPECTED_COUNTS


def test_rewrite_rows_have_ruleid_rw01_to_rw08(constructs):
    rows = _by_standing(constructs, "REWRITE")
    for c in rows:
        assert re.fullmatch(r"RW0[1-8]", c["ruleId"]), (c["id"], c["ruleId"])
    assert sorted(c["ruleId"] for c in rows) == [f"RW0{i}" for i in range(1, 9)]


def test_rules_md_lists_all_eight(rules_md):
    for i in range(1, 9):
        assert re.search(rf"^## RW0{i}\b", rules_md, re.M), f"RW0{i} missing in {RULES_MD}"


def test_unsupported_have_reason_and_refusal(constructs):
    for c in _by_standing(constructs, "UNSUPPORTED"):
        assert c["reason"].strip(), c["id"]
        assert c["refusalClass"].strip(), c["id"]


def test_supported_evidence_line_ranges_exist_in_gate_source(constructs):
    if not GATE_SRC.is_file():
        pytest.fail(f"gate source {GATE_SRC} missing; cannot validate evidence line ranges")
    total = len(GATE_SRC.read_text(encoding="utf-8").splitlines())
    assert total > 0
    pat = re.compile(r"(?<![\w.])(\d{2,5})(?:-(\d{2,5}))?(?![\w.])")
    for c in _by_standing(constructs, "SUPPORTED"):
        ev = c["evidence"]
        # strip quoted SQL / literals so digits inside them are not read as line numbers
        ev = re.sub(r"'[^']*'", "", ev)
        hits = pat.findall(ev)
        assert hits, f"{c['id']} evidence cites no line numbers: {c['evidence']}"
        for lo, hi in hits:
            lo_i = int(lo)
            hi_i = int(hi) if hi else lo_i
            assert 1 <= lo_i <= hi_i <= total, (c["id"], lo, hi, total)


def _row(constructs, cid):
    return next(c for c in constructs if c["id"] == cid)


def test_supported_rows_scoped_to_aleph_user(constructs):
    for c in _by_standing(constructs, "SUPPORTED"):
        assert "aleph-user" in c["evidence"], c["id"]


def test_skeptic_corrections_present(constructs):
    sc23 = _row(constructs, "SC23")
    assert "619" in sc23["reason"] and "Statement::Copy" in sc23["evidence"]
    sc32 = _row(constructs, "SC32")
    assert "409" in sc32["reason"] and "TABLE" in sc32["reason"]
    assert "unconditionally" in _row(constructs, "SC17")["evidence"]
    assert "ADMITS" in _row(constructs, "SC15")["evidence"]
    for cid in ("SC19", "SC20"):
        assert "engine function availability" in _row(constructs, cid)["evidence"], cid
    sc06 = _row(constructs, "SC06")
    assert "CROSS JOIN b (no ON" in sc06["snowflakeForm"]


def test_ontology_header_notes_scope_and_inspection_only():
    text = ONTOLOGY.read_text(encoding="utf-8")
    assert "aleph-user build only" in text
    assert "0xE507" in text
    assert "RW01, RW07 and RW08" in text


FN_DEF = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?fn\s+(\w+)")


def _gate_lines():
    if not GATE_SRC.is_file():
        pytest.fail(f"gate source {GATE_SRC} missing")
    return GATE_SRC.read_text(encoding="utf-8").splitlines()


def test_supported_evidence_token_appears_in_cited_lines(constructs):
    """CODE-READ cites must land inside the named gate fn; TEST cites must contain the
    construct's leading keyword within the cited lines."""
    lines = _gate_lines()
    fn_defs = {}
    starts = []
    for i, ln in enumerate(lines, 1):
        m = FN_DEF.match(ln)
        if m:
            fn_defs.setdefault(m.group(1), i)
            starts.append(i)
    code_pat = re.compile(r"\b(gate_\w+)\s+(\d{2,5})(?:-(\d{2,5}))?\b")
    test_pat = re.compile(r"bank_02_data\.rs:(\d{2,5})(?:-(\d{2,5}))?")
    for c in _by_standing(constructs, "SUPPORTED"):
        ev = c["evidence"]
        checked = 0
        for name, lo, hi in code_pat.findall(ev):
            lo_i, hi_i = int(lo), int(hi) if hi else int(lo)
            assert name in fn_defs, (c["id"], name, "fn not found in gate source")
            d = fn_defs[name]
            nxt = min((s for s in starts if s > d), default=len(lines) + 1)
            assert d <= lo_i <= hi_i < nxt, (c["id"], name, lo_i, hi_i, d, nxt)
            checked += 1
        keyword = re.match(r"[A-Za-z_]+", c["snowflakeForm"]).group(0).lower()
        for lo, hi in test_pat.findall(ev):
            lo_i, hi_i = int(lo), int(hi) if hi else int(lo)
            window = "\n".join(lines[lo_i - 1:hi_i]).lower()
            assert keyword in window, (c["id"], keyword, lo_i, hi_i)
            checked += 1
        assert checked, (c["id"], "no verifiable citation", ev)


def test_headless_cited_lines_exist_in_gate_source(constructs):
    """For every TEST line cited by a SUPPORTED row, the same test body must carry an
    aleph-headless guard before it (lines derived from the table, not hardcoded)."""
    lines = _gate_lines()
    test_pat = re.compile(r"bank_02_data\.rs:(\d{2,5})(?:-\d{2,5})?")
    cited = sorted({int(m) for c in _by_standing(constructs, "SUPPORTED")
                    for m in test_pat.findall(c["evidence"])})
    assert cited, "no TEST citations in SUPPORTED rows"
    for n in cited:
        assert 1 <= n <= len(lines), n
        guard = None
        for i in range(n - 1, 0, -1):
            if FN_DEF.match(lines[i - 1]):
                break
            if "aleph-headless" in lines[i - 1]:
                guard = i
                break
        assert guard is not None, f"no aleph-headless guard precedes cited line {n}"


def test_counts_equal_ontology(constructs):
    rdflib = pytest.importorskip("rdflib")
    g = rdflib.Graph()
    g.parse(str(ONTOLOGY), format="turtle")
    ns = rdflib.Namespace(SQD)
    onto = {}
    for s in g.subjects(rdflib.RDF.type, ns.SqlConstruct):
        standing = str(g.value(s, ns.standing))
        onto[standing] = onto.get(standing, 0) + 1
    table = {s: len(_by_standing(constructs, s)) for s in STANDINGS}
    assert onto == table == EXPECTED_COUNTS
    rules = {str(g.value(r, ns.ruleId)) for r in g.subjects(rdflib.RDF.type, ns.RewriteRule)}
    assert rules == {f"RW0{i}" for i in range(1, 9)}
