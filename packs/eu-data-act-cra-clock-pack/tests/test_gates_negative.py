"""Negative falsifier tests for eu-data-act-cra-clock-pack gates.

Real collaborators only: the real gate .rq files, the real ontology.ttl, rdflib as the
SPARQL engine. Every test asserts on the exact refusal reasons (row content), never on
exit status alone. Each broken fixture is a graph a gate MUST refuse.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from rdflib import Graph

PACK = Path(__file__).resolve().parent.parent
GATES = PACK / "gates"

PRE = """
@prefix eda: <https://ggen.dev/ns/eda#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix ex: <https://example.org/t/> .
"""


def rows(gate: str, ttl: str = "", with_ontology: bool = False):
    g = Graph()
    if with_ontology:
        g.parse(PACK / "ontology.ttl", format="turtle")
    if ttl:
        g.parse(data=PRE + ttl, format="turtle")
    return list(g.query((GATES / gate).read_text(encoding="utf-8")))


def col(result, name: str) -> set[str]:
    return {str(r[name]) for r in result if r[name] is not None}


def clock(cid, unit, bound, value_lit, reg="eda:DataAct", art="Art. 25(2)(d)"):
    return f"""ex:{cid.replace('-', '_')} a eda:Clock ; eda:clockId "{cid}" ; eda:regulation {reg} ;
 eda:article "{art}" ; eda:unit "{unit}" ; eda:bound "{bound}" ; eda:value {value_lit} ;
 eda:statutoryUnit "{unit}" ; eda:statutoryBound "{bound}" ; eda:statutoryValue {value_lit} .
"""


# ---- positive control: the shipped ontology is admitted by every gate except none ----

@pytest.mark.parametrize("gate", [
    "000_forbid_private_namespaces.rq", "010_clock_not_weakened.rq",
    "020_erasure_step_required.rq", "030_zero_fee_after_cutoff.rq",
    "040_empty_clock_family.rq", "050_clock_complete.rq"])
def test_shipped_ontology_yields_zero_rows(gate):
    assert rows(gate, with_ontology=True) == []


# ---- gate 010 ----

def test_010_weakened_max_clock_refused():
    r = rows("010_clock_not_weakened.rq", clock("DA-NOTICE-MAX", "months", "max", 60))
    assert col(r, "reason") == {"WEAKENED_CLOCK"}


def test_010_min_clock_undercut_refused():
    r = rows("010_clock_not_weakened.rq", clock("DA-RETRIEVAL-MIN", "days", "min", 5))
    assert col(r, "reason") == {"WEAKENED_CLOCK"}


def test_010_bound_flip_refused():
    r = rows("010_clock_not_weakened.rq", clock("DA-NOTICE-MAX", "months", "min", 2))
    assert col(r, "reason") == {"WEAKENED_CLOCK"}


def test_010_unit_swap_refused():
    r = rows("010_clock_not_weakened.rq", clock("CRA-VULN-NOTIFICATION", "days", "max", 72))
    assert col(r, "reason") == {"WEAKENED_CLOCK"}


def test_010_unknown_clock_id_refused():
    r = rows("010_clock_not_weakened.rq", clock("NOPE-CLOCK", "days", "max", 1))
    assert col(r, "reason") == {"UNKNOWN_CLOCK_ID"}


@pytest.mark.parametrize("lit", ['"3"', '"3"^^xsd:string', '3.0', '"abc"'])
def test_010_mistyped_value_not_silently_skipped(lit):
    """A non-integer eda:value makes a numeric comparison error; it must still be refused."""
    r = rows("010_clock_not_weakened.rq", clock("DA-NOTICE-MAX", "months", "max", lit))
    assert col(r, "reason") == {"MISTYPED_VALUE"}


def test_010_stricter_clock_is_admitted():
    assert rows("010_clock_not_weakened.rq", clock("DA-NOTICE-MAX", "months", "max", 1)) == []


# ---- gate 020 ----

def test_020_process_without_erasure_refused():
    r = rows("020_erasure_step_required.rq",
             'ex:p a eda:SwitchingProcess ; eda:hasStep ex:s .\n'
             'ex:s a eda:Step ; eda:stepKind "notice" ; eda:article "Art. 25(2)(d)" .')
    assert col(r, "reason") == {"MISSING_ERASURE_STEP"}


def test_020_erasure_with_wrong_article_refused():
    r = rows("020_erasure_step_required.rq",
             'ex:p a eda:SwitchingProcess ; eda:hasStep ex:s .\n'
             'ex:s a eda:Step ; eda:stepKind "erasure" ; eda:article "Art. 1" .')
    assert col(r, "reason") == {"MISSING_ERASURE_STEP"}


def test_020_empty_graph_refused_not_vacuous():
    assert col(rows("020_erasure_step_required.rq"), "reason") == {"NO_SWITCHING_PROCESS_DECLARED"}


# ---- gate 030 ----

def test_030_nonzero_fee_after_cutoff_refused():
    r = rows("030_zero_fee_after_cutoff.rq",
             'ex:c a eda:SwitchCharge ; eda:amount "1.00"^^xsd:decimal ; '
             'eda:validFrom "2027-06-01"^^xsd:date .')
    assert col(r, "reason") == {"NONZERO_FEE_AFTER_CUTOFF"}


def test_030_incomplete_charge_refused():
    r = rows("030_zero_fee_after_cutoff.rq", 'ex:c a eda:SwitchCharge ; eda:amount "0.00"^^xsd:decimal .')
    assert col(r, "reason") == {"INCOMPLETE_CHARGE"}


@pytest.mark.parametrize("date_lit", ['"2027-06-01"', '"2027-06-01"^^xsd:string'])
def test_030_stringly_typed_date_cannot_bypass_cutoff(date_lit):
    r = rows("030_zero_fee_after_cutoff.rq",
             f'ex:c a eda:SwitchCharge ; eda:amount "99.00"^^xsd:decimal ; eda:validFrom {date_lit} .')
    assert col(r, "reason") == {"MISTYPED_CHARGE"}


def test_030_stringly_typed_amount_refused():
    r = rows("030_zero_fee_after_cutoff.rq",
             'ex:c a eda:SwitchCharge ; eda:amount "99.00" ; eda:validFrom "2027-06-01"^^xsd:date .')
    assert col(r, "reason") == {"MISTYPED_CHARGE"}


def test_030_empty_graph_refused_not_vacuous():
    assert col(rows("030_zero_fee_after_cutoff.rq"), "reason") == {"NO_SWITCH_CHARGE_DECLARED"}


# ---- gate 000 ----

def test_000_private_predicate_class_and_datatype_refused():
    r = rows("000_forbid_private_namespaces.rq",
             '@prefix priv: <https://evil.example/ns#> .\n'
             'ex:x a priv:Thing ; priv:p "a" ; eda:value "1"^^priv:dt .')
    iris = col(r, "iri")
    assert {"https://evil.example/ns#Thing", "https://evil.example/ns#p",
            "https://evil.example/ns#dt"} <= iris
    assert col(r, "violation") == {"PRIVATE_NAMESPACE"}


# ---- gate 040 ----

def test_040_regulation_without_clock_refused():
    r = rows("040_empty_clock_family.rq", 'ex:r a eda:Regulation .')
    assert col(r, "reason") == {"EMPTY_CLOCK_FAMILY", "REGULATION_WITHOUT_CLOCK"}


def test_040_empty_graph_refused():
    assert col(rows("040_empty_clock_family.rq"), "reason") == {"EMPTY_CLOCK_FAMILY"}


# ---- gate 050 ----

@pytest.mark.parametrize("prop,missing", [
    ("eda:clockId", "clockId"), ("eda:regulation", "regulation"), ("eda:article", "article"),
    ("eda:unit", "unit"), ("eda:bound", "bound"), ("eda:value", "value"),
    ("eda:statutoryUnit", "statutoryUnit"), ("eda:statutoryBound", "statutoryBound"),
    ("eda:statutoryValue", "statutoryValue")])
def test_050_each_missing_property_refused(prop, missing):
    full = {
        "eda:clockId": '"X"', "eda:regulation": "eda:DataAct", "eda:article": '"A"',
        "eda:unit": '"days"', "eda:bound": '"max"', "eda:value": "1",
        "eda:statutoryUnit": '"days"', "eda:statutoryBound": '"max"', "eda:statutoryValue": "1"}
    body = " ;\n ".join(f"{p} {v}" for p, v in full.items() if p != prop)
    r = rows("050_clock_complete.rq", f"ex:c a eda:Clock ;\n {body} .")
    assert col(r, "missing") == {missing}


# ---- SHACL identifier minCount (structural, read from the real ontology) ----

def test_shapes_require_identifiers_with_mincount():
    g = Graph()
    g.parse(PACK / "ontology.ttl", format="turtle")
    q = """
    PREFIX sh: <http://www.w3.org/ns/shacl#>
    PREFIX eda: <https://ggen.dev/ns/eda#>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    SELECT ?cls ?path WHERE {
      ?shape sh:targetClass ?cls ; sh:property ?p .
      ?p sh:path ?path ; sh:minCount ?m . FILTER(?m >= 1) }"""
    got = {(str(r["cls"]).rsplit("#", 1)[1], str(r["path"]).rsplit("#", 1)[-1]) for r in g.query(q)}
    for need in [("Clock", "clockId"), ("Regulation", "celex"), ("Step", "stepKind"),
                 ("SwitchCharge", "amount"), ("SwitchCharge", "validFrom"),
                 ("SwitchingProcess", "hasStep")]:
        assert need in got, f"missing sh:minCount>=1 on {need}"
