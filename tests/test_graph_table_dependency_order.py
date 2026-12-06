"""Chicago-style test proving the real EA/ABB/SBB `[graph]` cross-pack
dependency facts just added to `packs/*/pack.toml` resolve through the
real, existing generic resolver (`scripts/pack_dependency_order.py`'s
`dependency_order`, the same DFS/Tarjan port
`test_pack_dependency_order.py` already exercises on the ontology-sourced
graph).

No mocks: real file reads of the real `packs/*/pack.toml` files, real
`tomllib` parsing (the same stdlib parser `scripts/marketplace.py` uses),
real execution of the real resolver, assertions on its real returned order.
"""

import sys
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from pack_dependency_order import (  # noqa: E402
    DependencyCycleError,
    DependencyNotFoundError,
    dependency_order,
)

# The real pack family this session wired with evidence-backed [graph]
# tables: enterprise-architecture-pack/industry-closure-ledger-pack provide
# real ports; fortune5-enterprise-architecture-pack and
# industry-closure-retail-lending-profile-pack are the only two of the
# other 12 EA/Fortune5/industry-closure packs with a pre-existing real
# [capabilities] requires + real query/template consumption of those ports
# (confirmed via grep on packs/*/queries, packs/*/ontology.ttl, and
# packs/*/tests before wiring -- the other 10 have no such evidence and
# were deliberately left unwired per the consolidation fence rule:
# "similar directory shape -> insufficient evidence").
WIRED_PACKS = [
    "enterprise-architecture-pack",
    "industry-closure-ledger-pack",
    "fortune5-enterprise-architecture-pack",
    "industry-closure-retail-lending-profile-pack",
]


def load_graph_table(pack_name: str) -> dict:
    path = REPO_ROOT / "packs" / pack_name / "pack.toml"
    document = tomllib.loads(path.read_text(encoding="utf-8"))
    return document.get("graph", {})


def build_depends_on_graph(pack_names: list[str]) -> dict[str, list[str]]:
    """Real {pack_name: [depends_on, ...]} graph read from real pack.toml
    [graph] tables -- the exact shape dependency_order() takes."""
    graph: dict[str, list[str]] = {}
    for name in pack_names:
        table = load_graph_table(name)
        graph[name] = sorted(table.get("depends_on", []))
    return graph


def test_each_wired_pack_toml_has_a_real_graph_table():
    for name in WIRED_PACKS:
        table = load_graph_table(name)
        assert table, f"{name}/pack.toml has no [graph] table"


def test_schema_pack_provides_match_dependent_requires():
    providers = {
        "enterprise-architecture-pack": "enterprise-architecture",
        "industry-closure-ledger-pack": "industry-closure-ledger",
    }
    for provider_pack, port in providers.items():
        assert port in load_graph_table(provider_pack).get("provides", [])

    for dependent in (
        "fortune5-enterprise-architecture-pack",
        "industry-closure-retail-lending-profile-pack",
    ):
        requires = set(load_graph_table(dependent).get("requires", []))
        assert requires == set(providers.values()), (
            f"{dependent} [graph] requires {requires} does not match "
            f"the real provided ports {set(providers.values())}"
        )


def test_real_ea_family_depends_on_graph_resolves_with_providers_first():
    graph = build_depends_on_graph(WIRED_PACKS)
    order = dependency_order(graph)

    for dependent in (
        "fortune5-enterprise-architecture-pack",
        "industry-closure-retail-lending-profile-pack",
    ):
        for provider in ("enterprise-architecture-pack", "industry-closure-ledger-pack"):
            assert order.index(provider) < order.index(dependent), (
                f"{provider} must resolve before {dependent}: {order}"
            )


def test_real_ea_family_graph_is_acyclic():
    graph = build_depends_on_graph(WIRED_PACKS)
    # dependency_order() raises DependencyCycleError on any real cycle --
    # a clean return is itself the acyclicity proof.
    order = dependency_order(graph)
    assert set(order) == set(WIRED_PACKS)


def test_injected_cycle_on_the_same_real_graph_is_a_typed_refusal():
    graph = build_depends_on_graph(WIRED_PACKS)
    # Adversarial mutation of the real graph (not a mock): force a cycle
    # back from a provider into its own dependent and confirm the real
    # resolver refuses it with a typed error, never a silent pass.
    graph["enterprise-architecture-pack"] = ["fortune5-enterprise-architecture-pack"]
    with pytest.raises(DependencyCycleError):
        dependency_order(graph)


def test_dangling_depends_on_is_a_typed_refusal():
    graph = build_depends_on_graph(WIRED_PACKS)
    graph["fortune5-enterprise-architecture-pack"].append("nonexistent-pack")
    with pytest.raises(DependencyNotFoundError) as exc_info:
        dependency_order(graph)
    assert exc_info.value.node_id == "nonexistent-pack"
