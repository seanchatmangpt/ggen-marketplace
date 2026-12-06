# Resolution of the 7 Staleness-Census ADMITTED Families (2026-11-24)

Standing: PASS. All 7 families closed as `keep-separate` (0 physical merges).
This is a complete, validated outcome of the consolidation procedure, not an
unfinished one — per `docs/how-to/consolidate-a-pack-family.md`, "a failed
pairwise edge doesn't invalidate the whole family," and a family can
genuinely close as proven non-equivalent.

## Why this round exists

The staleness census (`docs/reference/staleness-census-26.11.24.md`) flagged
7 naming-prefix groups `intent = "consolidate"` purely from
`consolidation_court.py`'s ADMITTED verdict (every pair shares ≥1 real
non-generic/non-tooling vocabulary term). That flag only *proposes* a merge —
the repo's own 10-step procedure gates physical consolidation on step 5's
real consumer-boundary check, which the court script cannot perform by
design (`consumer_boundary_check: null` always). This round completes that
check manually and resolves each family to a definitive, cited state.

## The decisive finding: `ontology_diff.common = 0` in all 7 families

Every one of the 7 families' member pairs share **zero** real ontology
classes/predicates (`ontology_diff.common`). The ADMITTED verdict came
entirely from the thinner `vocabulary_diff` signal — 1 to 10 shared local
names riding on dozens-to-hundreds of non-shared terms per pair. The court's
own history (v2→v3→v4) already had to correct this signal twice for being
too permissive: v2 counted generic RDF/RDFS/OWL boilerplate as "shared
vocabulary," v3→v4 excluded `ggen-create` tooling-scaffold vocabulary for the
same reason. This round found a live third class the exclusion lists don't
yet cover (see `stale-nist` below) and, separately, simple thin/incidental
overlap on groupings that were never domain-informed to begin with (these
were naming-prefix clusters, not curated families).

## Per-family resolution

| Family | Verdict basis | Resolution | Reason (full text in `lifecycle.toml`) |
|---|---|---|---|
| `stale-cs2` | `cs2-fleet-contract` already `requires` `cs2-canonical-pack`, explicitly generated from it | **keep-separate** | The relationship is already composed via the existing `[capabilities] requires` dependency mechanism — not evidence a physical merge is still needed. No external consumer of any member found repo-wide. |
| `stale-frontier` | 1/1 pairs, thin vocab overlap | **keep-separate** | 0 shared ontology classes; unrelated domains (option-capital gradients vs. press-release-manufacturing vocabulary); no `requires` link. |
| `stale-gh` | 1/1 pairs, largest divergence (485/116 non-shared) | **keep-separate** | Real external consumers of `gh-actions-errc-pack` (`domain-capability-pack`, `gym-upper-ontology-pack` both `require` it); both members already carry independent, earlier, differently-scoped consolidation tickets (`docs/jira/v26.8.19/08-TICKET-release-lifecycle-family-consolidation.md`, `07-TICKET-fortune5-ea-family-consolidation.md`). |
| `stale-mfw` | 1/1 pairs, thin vocab overlap | **keep-separate** | 0 shared ontology classes; unrelated bespoke systems (monorepo transition-dispatch vs. proof-carrying-plan lifecycle); no `requires` link. |
| `stale-nist` | 1/1 pairs, best raw overlap (10 shared terms) | **keep-separate** | The 10 shared terms (`Concept`, `NISTSource`, `identifier`, `prefLabel`, `reusesPack`, `sourceFragment`, `sourceKind`, `sourceUri`, `title`, `wasDerivedFrom`) are a generic NIST-crosswalk source-citation/provenance convention — `wasDerivedFrom` is the standard PROV-O predicate — confirmed present in 40+ unrelated packs repo-wide (`grep -rl wasDerivedFrom packs/*/ontology.ttl`: `arcus-pack`, `aoq-pack`, `dspy-pack`, `enterprise-architecture-pack`, and 36+ more). This is citation scaffolding, not domain overlap between cyber-resiliency (SP 800-160) and zero-trust (SP 800-207/207A). |
| `stale-process` | 1/1 pairs, shared template boilerplate | **keep-separate** | 0 shared ontology classes; shared templates are generic process-mining-domain scaffolding, not semantic overlap; unrelated source pipelines (RAG-requirements vs. POWL/OCEL conformance); no `requires` link. |
| `stale-strata` | 1/1 pairs, moderate vocab overlap | **keep-separate** | Both members' own `pack.toml` comments state the authors *deliberately* keep strata-family packs decoupled (documentation-only relationships, no `owl:imports`, no code vendoring — the "FM-PACK-018" isolation constraint), corroborated by `docs/reference/strata-family-contracts.md`. A merge would contradict a stated authorial design decision. |

## Precedent consistency

This outcome is consistent with the repo's own prior history: three existing
`cs2-*`-family `lifecycle.toml` entries (`cs2-conformance-pack`,
`cs2-exact-subject-pack`) already carry the note *"Adversarially reviewed
(0/3 lenses confirmed the flag as proposed; recorded at the weakest truthful
intent)"* — i.e. proposed cs2-family consolidations have repeatedly failed
adversarial review before. Nothing in this round contradicts that pattern.

## What changed

- 14 `lifecycle.toml` entries (7 families × 2 members) corrected from
  `intent = "consolidate"` to `intent = "keep-separate"` with `state =
  "active"` (required pairing per the registry schema) and the specific
  per-family reasons above, each still citing the original court report plus
  this document as evidence.
- **Zero pack directories deleted, merged, or renamed.**
- No `marketplace.active.toml` change.

## Verification

- `python3 scripts/marketplace.py validate` — exit 0, no `LIFECYCLE_*`
  refusals.
- `python3 scripts/marketplace.py catalog` run twice, `cmp` — byte-identical.
- `bash scripts/qualify-marketplace.sh`, `bash scripts/admit-config.sh` —
  exit 0.
- `pytest tests/test_pack_dependency_order.py
  tests/test_graph_table_dependency_order.py tests/test_staleness_census.py`
  — green, no regression.
