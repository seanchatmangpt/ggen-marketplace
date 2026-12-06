"""Chicago tests over the synced policy/hypothetical_policy.json (real file, real ontology)."""
import json
import re
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parent.parent
POLICY = PACK / "policy" / "hypothetical_policy.json"
ONTOLOGY = PACK / "ontology.ttl"
ABI = Path("/Users/sac/fmam/crates/fmam-abi/src/lib.rs")
HRC = "https://fmam.dev/ns/hypothetical-rule-cartridge#"


@pytest.fixture(scope="module")
def policy():
    if not POLICY.exists():
        pytest.fail(
            f"{POLICY} missing: run `ggen sync run --skip-ea-admission` in {PACK} first"
        )
    return json.loads(POLICY.read_text())


@pytest.fixture(scope="module")
def abi_codes():
    if not ABI.exists():
        pytest.skip(f"SKIP: fmam-abi source not found at {ABI}")
    src = ABI.read_text()
    enum = re.search(r"pub enum RefusalCode\s*\{(.*?)\n\}", src, re.S)
    assert enum, "RefusalCode enum not found in fmam-abi"
    pairs = re.findall(r"^\s*(\w+)\s*=\s*(0x[0-9A-Fa-f]+)\s*,", enum.group(1), re.M)
    codes = {
        name: "0x%04X" % int(val, 16)
        for name, val in pairs
        if 0xE501 <= int(val, 16) <= 0xE50A
    }
    assert len(codes) == 10, codes
    return codes


@pytest.fixture(scope="module")
def graph():
    rdflib = pytest.importorskip("rdflib")
    g = rdflib.Graph()
    g.parse(ONTOLOGY, format="turtle")
    return g


def test_policy_is_valid_json_object(policy):
    assert isinstance(policy, dict)
    assert policy["schema"] == "hypothetical-rule-policy/1"
    assert policy["standing"] == "ILLUSTRATIVE"


def test_require_receipt_true(policy):
    assert policy["requireReceipt"] is True


def test_rules_reference_only_abi_refusal_codes(policy, abi_codes):
    by_value = {v: k for k, v in abi_codes.items()}
    assert policy["hypotheticalRules"]
    for rule in policy["hypotheticalRules"]:
        code = "0x%04X" % int(rule["refusalCode"], 16)
        assert code in by_value, rule
        assert rule["refusalName"] == by_value[code], rule


def test_counts_equal_ontology(policy, graph):
    from rdflib import RDF, URIRef

    def n(cls):
        return len(set(graph.subjects(RDF.type, URIRef(HRC + cls))))

    assert len(policy["hypotheticalRules"]) == n("Rule")
    assert len(policy["allowLists"]) == n("AllowedValue")
    ids = {r["ruleId"] for r in policy["hypotheticalRules"]}
    assert len(ids) == n("Rule")
    assert n("Cartridge") == 1
    assert policy["cartridge"]["id"] == str(
        next(graph.objects(None, URIRef(HRC + "cartridgeId")))
    )
