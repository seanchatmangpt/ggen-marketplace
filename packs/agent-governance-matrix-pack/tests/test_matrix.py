"""Chicago tests over the synced agent-governance matrix data.

Reads the real synced data/agent_governance_matrix.json and the real MCP wrapper
source; no doubles. Absence of the synced data is a FAIL, not a skip.
"""

import json
import re
from pathlib import Path
from urllib.parse import urlparse

import pytest

PACK = Path(__file__).resolve().parent.parent
DATA = PACK / "data" / "agent_governance_matrix.json"
ONTOLOGY = PACK / "ontology.ttl"

FRAMEWORKS = {
    "mcp_server", "langgraph", "n8n", "crewai",
    "agentforce", "servicenow", "bedrock_agentcore", "azure_ai_foundry",
}
CONTROLS = {
    "identity_binding", "actuation_approval",
    "airlock_strict_parse", "audit_receipt",
}
STANDINGS = {
    "UNKNOWN", "UNVERIFIED", "PARTIAL_ALIVE", "ALIVE",
    "BLOCKED", "BUILD_BROKEN", "UNSUPPORTED",
}

# Witness patterns, derived from /Users/sac/fmam/wrappers/mcp/fmam_mcp.mjs.
# Quoted lines (file line numbers at authoring time):
#   (actuation_approval dropped: line 1847 is only a description string, no enforcing code)
#   2324: function parseJsonStrictNoDuplicates(raw) {
#   2425: throw aodCodecError(STATUS.RefusedQuarantine, `duplicate JSON key "${key}"`);
#   2736: function _computeQuarantineReceiptBlake3(
WITNESSES = {
    "airlock_strict_parse": [
        r"function parseJsonStrictNoDuplicates\(",
        r"duplicate JSON key",
    ],
    "audit_receipt": [r"function _computeQuarantineReceiptBlake3\("],
}
MCP_ALIVE = {"airlock_strict_parse", "audit_receipt"}


@pytest.fixture(scope="module")
def cells():
    if not DATA.is_file():
        pytest.fail(
            f"{DATA} is absent: run `ggen sync run --skip-ea-admission` in {PACK} "
            "to sync the matrix data"
        )
    return json.loads(DATA.read_text())["cells"]


def _path(evidence):
    u = urlparse(evidence)
    assert u.scheme == "file", f"evidence must be file:// URI, got {evidence!r}"
    return Path(u.path)


def test_exactly_32_cells_each_pair_once(cells):
    assert len(cells) == 32
    pairs = [(c["frameworkId"], c["controlId"]) for c in cells]
    assert len(set(pairs)) == 32
    assert set(pairs) == {(f, k) for f in FRAMEWORKS for k in CONTROLS}


def test_standings_in_closed_vocabulary(cells):
    for c in cells:
        s = c["standing"]
        assert s in STANDINGS or s.startswith("REFUSED:"), (c["frameworkId"], c["controlId"], s)


def _ontology_cells():
    """Parse ontology.ttl cell blocks: {cell_local_name: {standing, evidence, patterns}}."""
    text = ONTOLOGY.read_text()
    out = {}
    for block in re.split(r"(?m)^(?=agm:cell_)", text)[1:]:
        block = block.split("\n\n", 1)[0]
        name = re.match(r"agm:(cell_\w+)", block).group(1)
        standing = re.search(r'agm:standing\s+"([^"]+)"', block).group(1)
        ev = re.search(r"agm:evidence\s+<([^>]+)>", block)
        pats = [
            bytes(m, "utf-8").decode("unicode_escape")
            for m in re.findall(r'agm:witnessPattern\s+"((?:[^"\\]|\\.)*)"', block)
        ]
        out[name] = {"standing": standing, "evidence": ev.group(1) if ev else None, "patterns": pats}
    return out


def test_alive_cells_have_file_evidence_and_matching_witness(cells):
    alive = [c for c in cells if c["standing"] == "ALIVE"]
    assert alive, "expected at least the MCP server ALIVE cells"
    onto = _ontology_cells()
    for c in alive:
        key = (c["frameworkId"], c["controlId"])
        assert c["evidence"], f"ALIVE cell {key} has no evidence"
        p = _path(c["evidence"])
        assert p.is_file(), f"evidence for {key} missing on disk: {p}"
        cell = onto[f"cell_{key[0]}_{key[1]}"]
        assert cell["evidence"] == c["evidence"]
        assert cell["patterns"], f"ALIVE cell {key} carries no agm:witnessPattern"
        lines = p.read_text(errors="replace").splitlines()
        for pat in cell["patterns"]:
            assert any(re.search(pat, ln) for ln in lines), (
                f"witnessPattern {pat!r} matches no line of {p} for {key}"
            )


def test_alive_set_is_exactly_mcp_server_rows(cells):
    alive = {(c["frameworkId"], c["controlId"]) for c in cells if c["standing"] == "ALIVE"}
    assert alive == {("mcp_server", k) for k in MCP_ALIVE}
    assert len(alive) == 2


def test_actuation_approval_cell_is_unverified_without_evidence(cells):
    cell = next(
        c for c in cells
        if (c["frameworkId"], c["controlId"]) == ("mcp_server", "actuation_approval")
    )
    assert cell["standing"] == "UNVERIFIED"
    assert not cell["evidence"]


def test_mcp_wrapper_lines_match_witnesses():
    p = Path("/Users/sac/fmam/wrappers/mcp/fmam_mcp.mjs")
    assert p.is_file(), f"{p} missing"
    lines = p.read_text(errors="replace").splitlines()
    for control, pats in WITNESSES.items():
        for pat in pats:
            assert any(re.search(pat, ln) for ln in lines), (control, pat)
