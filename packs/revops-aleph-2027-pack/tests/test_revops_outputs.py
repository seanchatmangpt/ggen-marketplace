"""Chicago-style checks on the synced real outputs of revops-aleph-2027-pack.

Reads the real files on disk; compares them against ontology.ttl parsed with rdflib.
Skips loudly (with a reason) when rdflib is missing; never fakes a pass.
"""
import json
import os
import re
from pathlib import Path

import pytest

try:
    import rdflib
except ImportError:
    _REASON = "rdflib is not installed; cannot parse ontology/offer Turtle"
    if os.environ.get("REQUIRE_TOOLCHAIN") == "1":
        pytest.fail("REQUIRE_TOOLCHAIN=1 but " + _REASON, pytrace=False)
    pytest.skip("SKIP: " + _REASON, allow_module_level=True)
from rdflib import Namespace, URIRef  # noqa: E402
from rdflib.namespace import RDF, DCTERMS  # noqa: E402

PACK = Path(__file__).resolve().parent.parent
SCHEMA = Namespace("https://schema.org/")
ODRL = Namespace("http://www.w3.org/ns/odrl/2/")
ROUTE_IDS = ["R1", "R2", "R3", "R4"]


@pytest.fixture(scope="module")
def ontology():
    g = rdflib.Graph()
    g.parse(PACK / "ontology.ttl", format="turtle")
    return g


@pytest.fixture(scope="module")
def ontology_deadlines(ontology):
    out = {}
    for s, ident in ontology.subject_objects(DCTERMS.identifier):
        if str(ident) in ROUTE_IDS:
            end = ontology.value(s, SCHEMA.endDate)
            assert end is not None, f"route {ident} has no schema:endDate"
            out[str(ident)] = str(end)
    return out


@pytest.fixture(scope="module")
def router():
    return json.loads((PACK / "router" / "router_table.json").read_text())


def test_router_has_exactly_four_routes(router):
    assert [r["id"] for r in router["routes"]] == ROUTE_IDS


def test_router_deadlines_match_ontology(router, ontology_deadlines):
    assert sorted(ontology_deadlines) == ROUTE_IDS
    got = {r["id"]: r["deadline"] for r in router["routes"]}
    assert got == ontology_deadlines


def test_slot_lease_hours_are_24_or_48(router, ontology):
    assert router["slotLeases"], "router slotLeases is empty"
    for lease in router["slotLeases"]:
        assert lease["hours"] in {24, 48}, lease
    # Lease hours derived from the ontology's own SlotLease subjects (schema:Reservation),
    # keyed by dcterms:identifier, via the lease_hours additionalProperty.
    onto = {}
    for s in ontology.subjects(RDF.type, SCHEMA.Reservation):
        ident = str(ontology.value(s, DCTERMS.identifier))
        for prop in ontology.objects(s, SCHEMA.additionalProperty):
            if str(ontology.value(prop, SCHEMA.propertyID)) == "lease_hours":
                onto[ident] = int(ontology.value(prop, SCHEMA.value))
    assert onto == {"SL-24": 24, "SL-48": 48}
    assert {l["id"]: l["hours"] for l in router["slotLeases"]} == onto


def test_agent_card_valid_json_under_cap_and_version_matches(ontology):
    raw = (PACK / ".well-known" / "agent-card.json").read_bytes()
    assert len(raw) < 10240
    card = json.loads(raw)
    card_node = next(ontology.subjects(DCTERMS.identifier, rdflib.Literal("agent-card")))
    onto_version = str(ontology.value(card_node, SCHEMA.softwareVersion))
    assert card["version"] == onto_version


def test_agent_card_skills_deadlines_match_ontology(ontology_deadlines):
    card = json.loads((PACK / ".well-known" / "agent-card.json").read_text())
    assert {s["id"]: s["deadline"] for s in card["skills"]} == ontology_deadlines


def test_offer_parses_with_permission_and_duty():
    g = rdflib.Graph()
    g.parse(PACK / "offers" / "macc_edp_private_offer.ttl", format="turtle")
    offers = list(g.subjects(RDF.type, ODRL.Offer))
    assert len(offers) == 1
    perms = list(g.objects(offers[0], ODRL.permission))
    assert perms, "offer has no odrl:permission"
    duties = [d for p in perms for d in g.objects(p, ODRL.duty)]
    assert duties, "permission has no odrl:duty"
    assert all((d, RDF.type, ODRL.Duty) in g for d in duties)


@pytest.mark.parametrize("route_id", ROUTE_IDS)
def test_tearsheet_exists_and_mentions_deadline(route_id, ontology_deadlines):
    path = PACK / "docs" / "tearsheets" / f"route-{route_id}.md"
    assert path.is_file(), f"missing tearsheet {path}"
    lines = path.read_text().splitlines()
    # the route id labels the H1; the date must sit on the primary "Deadline" row
    # (not the "Backstop deadline" row, not free prose).
    assert any(l.startswith("#") and route_id in l for l in lines), "H1 lacks route id"
    deadline_rows = [l for l in lines if re.match(r"^\|\s*Deadline\s*\|", l)]
    assert len(deadline_rows) == 1, deadline_rows
    assert ontology_deadlines[route_id] in deadline_rows[0], deadline_rows[0]
