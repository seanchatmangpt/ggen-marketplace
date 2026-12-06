"""Chicago-style court over the synced langsec-library-cage catalog.

The catalog is a ggen consequence synced into catalog/ by the coordinator.
CWE truth is parsed at test time from the real fmam-abi CWE_BIT_TABLE.
"""
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

import pytest

PACK = Path(__file__).resolve().parent.parent
CATALOG = PACK / "catalog" / "library_cage_catalog.json"
CVE_UNLOCK = Path("/Users/sac/fmam/crates/fmam-abi/src/cve_unlock.rs")
STATUSES = {"ALIVE", "PARTIAL_ALIVE", "PASS", "BLOCKED", "UNVERIFIED", "PARTIAL", "UNSUPPORTED"}


@pytest.fixture(scope="module")
def catalog():
    if not CATALOG.is_file():
        pytest.fail(
            f"catalog missing: {CATALOG}; coordinator must run the ggen sync for "
            "langsec-library-cage-pack (ggen sync run in the pack dir) to produce "
            "catalog/library_cage_catalog.json"
        )
    return json.loads(CATALOG.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def real_table():
    if not CVE_UNLOCK.is_file():
        pytest.fail(f"real CWE table source missing: {CVE_UNLOCK}")
    src = CVE_UNLOCK.read_text(encoding="utf-8")
    m = re.search(r"pub const CWE_BIT_TABLE[^=]*=\s*\[(.*?)\];", src, re.S)
    assert m, "CWE_BIT_TABLE not found in cve_unlock.rs"
    pairs = {(int(b), int(c)) for b, c in re.findall(r"\(\s*(\d+)\s*,\s*(\d+)\s*\)", m.group(1))}
    assert pairs, "CWE_BIT_TABLE parsed empty"
    return pairs


def test_catalog_is_valid_json_with_libraries(catalog):
    assert isinstance(catalog["libraries"], list) and catalog["libraries"]
    assert isinstance(catalog["libraryCweBits"], list)


def test_every_library_lists_at_least_one_cwe_bit(catalog):
    with_bits = {r["library"] for r in catalog["libraryCweBits"]}
    missing = [l["id"] for l in catalog["libraries"] if l["id"] not in with_bits]
    assert not missing, f"libraries with no CWE bit: {missing}"


def test_every_bit_cwe_pair_is_in_real_table(catalog, real_table):
    bad = [
        (r["library"], r["bit"], r["cwe"])
        for r in catalog["libraryCweBits"]
        if (r["bit"], r["cwe"]) not in real_table
    ]
    assert not bad, f"pairs absent from CWE_BIT_TABLE {sorted(real_table)}: {bad}"


def _evidence_path(iri):
    u = urlparse(iri)
    assert u.scheme == "file", f"evidence not a file:// IRI: {iri!r}"
    return Path(unquote(u.path))


def test_alive_entries_have_evidence_that_exists(catalog):
    problems = []
    for l in catalog["libraries"]:
        if l["cageStatus"] != "ALIVE":
            continue
        ev = l.get("evidence", "")
        if not ev:
            problems.append((l["id"], "ALIVE without evidence"))
            continue
        if not _evidence_path(ev).exists():
            problems.append((l["id"], f"evidence path missing: {ev}"))
    assert not problems, problems


def test_statuses_within_vocabulary(catalog):
    bad = [(l["id"], l["cageStatus"]) for l in catalog["libraries"] if l["cageStatus"] not in STATUSES]
    assert not bad, bad
