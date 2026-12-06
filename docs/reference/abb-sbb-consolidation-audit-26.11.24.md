# ABB/SBB RFC + EA Family Consolidation Audit (2026-11-24)

Standing: PARTIAL_ALIVE. Real commands run this session against repo HEAD
`1c08086c8` (clean tree before this session's edits); every claim below is cited
to a file or a captured command/exit code, never rounded up.

## 1. RFC v26.9.26 (`docs/rfc/v26.9.26/abb-sbb-implementation.md`) DoD audit

The RFC file itself carries no done/pending markers — status below is
cross-checked against the real 14-pack EA/Fortune5/industry-closure family on
disk. The RFC has exactly **8** DoD items; `fortune5-enterprise-architecture-pack/
pack.toml`'s own comment cites "RFC DoD #9", which does not exist in this file —
flagged as a real discrepancy, not resolved here (unclear which side drifted;
resolving it needs the RFC's own edit history, out of this session's scope).

| # | DoD item | Status | Evidence |
|---|---|---|---|
| 1 | `enterprise-architecture-pack` projecting canonical EA vocabulary | DONE | `packs/enterprise-architecture-pack/{ontology.ttl,fixtures/,gates/}` exist; `pack.toml` description: "Projects Chatman enterprise-architecture semantics, preserves UNKNOWN, and grants no DO authority." |
| 2 | Capability maps/value streams/ABB catalogs/architecture contracts/SBB candidate profiles/transition patterns/governance rules as pack assets | PARTIAL | `fortune5-enterprise-architecture-pack/ontology.ttl` + 4 profile packs (`fortune5-data-residency-pack`, `fortune5-retention-legal-hold-pack`, `fortune5-transaction-data-law-pack`, `fortune5-object-storage-law-pack`) cover some asset classes; full enumeration against the RFC's asset list not individually verified this session — UNVERIFIED per-asset-type, not claimed complete |
| 3 | SHACL/SPARQL gates refusing vendor/product-as-ABB, Pack-as-EA, unevidenced SBB, ceiling-exceeding candidate, UNKNOWN→QUALIFIED/ALIVE | DONE (for fortune5-enterprise-architecture-pack) | `packs/fortune5-enterprise-architecture-pack/shapes/{00-metamodel-hygiene,10-sbb-realization}.shacl.ttl`; `queries/170-sbb-group-lifting.rq` (cross-referenced from `ggen`'s own `crates/ggen-abb-sbb/tests/falsifiers.rs` per `docs/reference/FORTUNE5-EA-PACK.md`) |
| 4 | ≥1 worked industry fixture, 1 ABB + ≥2 candidate SBBs | DONE | `queries/110-aws-sbb-select.rq`, `130-gcp-sbb-select.rq`, `160-azure-sbb-select.rq` — 3 real vendor candidate-SBB selection queries against one architecture surface |
| 5 | 1 positive qualified SBB + 1 typed refusal | DONE (inferred from test count) | `pytest packs/fortune5-enterprise-architecture-pack/tests/ -q` → **96 passed**, 0 failed, this session (see §3); `queries/050-stage4-qualified-no-evidence.rq`/`060-stage5-terminal.rq` name both qualified and refused-terminal stages |
| 6 | Deterministic QualificationReceipt projection, second-run byte-identity proved | PARTIAL | A qualification ladder exists (`010..100`-numbered stage queries + `tests/test_qualification_ladder.py`); no test name matching `byte_identical`/`idempotent`/`second_run` was found (`grep -ril` over `tests/*.py`, zero hits) — the determinism *claim* in item 6 is UNVERIFIED, not DONE |
| 7 | Expose to `ggen` manufacture + `autofde-lab` qualification | MISSING | `grep -ril autofde packs/fortune5-enterprise-architecture-pack/` → zero hits |
| 8 | No consequential DO authority in marketplace assets | DONE | `pack.toml:20-21`: `authority = "NONE"`, `authority_ceiling = "SELECT"` |

## 2. Pre-existing, unrelated BLOCKED finding (not caused by this session's edits)

`packs/mobile-ui-layout-pack/node_modules/.bin/{playwright,playwright-core}` are
vendored npm symlinks that trip a `PACK_SYMLINK` fail-closed refusal in every
repo-wide tool:
- `python3 scripts/consolidation_census.py --report ...` → exit 2
- `python3 scripts/marketplace.py catalog` → exit 2 (but **byte-identical**
  across two runs — confirms the refusal, not nondeterminism, see §3)
- `bash scripts/admit-config.sh` (and transitively `scripts/qualify-marketplace.sh`)
  → exit 1

`scripts/marketplace.py validate` reports the same `REFUSED:PACK_SYMLINK` lines
but still exits 0. This is pre-existing (confirmed unrelated to the EA/ABB/SBB
family: `mobile-ui-layout-pack` is outside it) and out of this session's scope —
not fixed here; flagged so it isn't mistaken for a regression from the `[graph]`
edits below.

## 3. `[graph]` cross-pack referencing — wired with evidence, not naming guesses

Before this session: `grep -l '\[graph\]' packs/*/pack.toml` → **0 of 382**
packs. Per the consolidation fence rule
(`docs/explanation/class-closure-and-consolidation.md`: *"similar directory
shape → insufficient evidence"*), naming similarity alone (e.g.
`fortune5-architecture-pack` vs `fortune5-enterprise-architecture-pack`) was
**not** treated as grounds to wire a `[graph]` edge. Real evidence required one
of: (a) a pre-existing `[capabilities] requires = ["urn:ggen:pack:..."]` entry,
or (b) real cross-pack vocabulary/query/template consumption on disk.

Of the 14 EA/Fortune5/industry-closure packs, exactly **2** had real evidence:

- `fortune5-enterprise-architecture-pack`: `[capabilities] requires` already
  named both `enterprise-architecture-pack` and `industry-closure-ledger-pack`;
  `[dependencies]` comment documents the `ea:`/`ic:` IRI consumption; 7 real
  query files + 2 test files reference `ic:`-namespace content.
- `industry-closure-retail-lending-profile-pack`: `[capabilities] requires`
  already named both of the same two packs; `ontology.ttl`, `gates/
  010_profile_grounding.rq`, `qualification/consumer.ttl`, and both `witnesses/
  {pass,fail}/010_profile_grounding.ttl` fixtures reference the consumed vocabulary.

The remaining 10 packs (including `fortune5-architecture-pack`, which a fresh
`scripts/consolidation_court.py` run — see §4 — shows shares **zero** real
ontology vocabulary with `enterprise-architecture-pack`) had no such evidence
and were left unwired.

**Changes made** (4 `pack.toml` files, additive `[graph]` tables only — no
`[pack]`/`[capabilities]` field touched):
- `enterprise-architecture-pack`: `[graph] provides = ["enterprise-architecture"]`
- `industry-closure-ledger-pack`: `[graph] provides = ["industry-closure-ledger"]`
- `fortune5-enterprise-architecture-pack`: `[graph] depends_on = [...]`,
  `requires = ["enterprise-architecture", "industry-closure-ledger"]`
- `industry-closure-retail-lending-profile-pack`: same shape

**New test**: `tests/test_graph_table_dependency_order.py` — real file reads of
the 4 real `pack.toml` files, real `tomllib` parse, resolved through the
existing, already-tested generic resolver `scripts/pack_dependency_order.py::
dependency_order` (the same DFS/Tarjan port `tests/test_pack_dependency_order.py`
already exercises against the ontology-sourced graph — reused, not
reimplemented). Six tests: graph-table presence, provides/requires port
matching, real topological order (providers before dependents), acyclicity,
typed cycle refusal on an injected mutation, typed dangling-reference refusal.

**Verification run this session** (scratch venv `/tmp/rdflib-venv` with
`rdflib`/`pytest`/`pm4py`/`pyshacl`/`python-hcl2` installed, since the repo's
own `uv sync` is blocked by a pre-existing unrelated issue — `packages/
pm4pytest` editable path dependency does not exist on disk, `pyproject.toml:40`):

| Command | Result |
|---|---|
| `pytest tests/test_graph_table_dependency_order.py -q` | **6 passed** |
| `pytest tests/test_pack_dependency_order.py -q` (regression) | **10 passed** |
| `pytest packs/fortune5-enterprise-architecture-pack/tests/ -q` | **96 passed**, 58 warnings (rdflib deprecation, pre-existing) |
| `python3 scripts/marketplace.py validate` | exit 0 (same pre-existing `PACK_SYMLINK` refusal lines as before the edit, no new refusals) |
| `python3 scripts/marketplace.py catalog` run twice, `cmp` | byte-identical (exit 2 both times, pre-existing symlink refusal — determinism confirmed despite it) |

## 4. Consolidation court — real v4-methodology run on the 14-pack family

`scripts/consolidation_court.py` requires `rdflib`; the ambient `python3`
(3.15.2) lacked it (`ModuleNotFoundError`), which silently falls back to the
pre-v2 instance-only methodology the script's own history
(`docs/jira/v26.8.19/07-TICKET-fortune5-ea-family-consolidation.md`) documents
as producing a **blanket REFUTED for every family — a known methodology
defect, not a real finding**. Installed `rdflib==7.6.0` into the scratch venv
to get the real v4 (`namespace_stripped_class_predicate_set_v4_generic_and_tooling_excluded`)
result instead of silently accepting the degraded fallback.

Family TOML: `docs/jira/v26.11.24/families/ea-abb-sbb-14.toml` (kernel candidate
`enterprise-architecture-pack`, all 14 real family packs — the pre-existing
`docs/jira/v26.8.19/families/fortune5-ea.toml` could not be re-run as-is: 2 of
its 9 members, `fortune5-required-capabilities-pack` and
`safe-ea-strategy-self-play-pack`, were deleted in commit `ee6008a41`
"7d-staleness deletion court — 68 packs retired", so a fresh family file
matching the 14 packs that actually exist today was authored instead).

> **Correction (2026-11-26):** the passage above says a missing `rdflib`
> "silently falls back". That is no longer true: `scripts/consolidation_court.py`
> now refuses with `LOUD_SKIP` and exits 3 when `rdflib` is unavailable; no
> weaker fallback can yield a passing verdict. The dependent tests skip loudly
> with reason "rdflib missing: ci/requirements.txt pins rdflib==7.1.4".

**Verdict: PARTIAL** — 45/91 pairs (49.5%) share real post-v4 vocabulary (not
REFUTED, not ADMITTED). Report: `/tmp/court-ea14-v4.json` (not committed —
reproducible via the command above; the family TOML itself is committed at the
path above for future re-runs).

Per-pack classification against the 10-step procedure (`docs/how-to/
consolidate-a-pack-family.md` step 2/3):

- **KernelPack candidates** (real shared vocabulary with ≥1 real class/predicate,
  profile=`semantic`): `enterprise-architecture-pack`, `ea-projection-admission-pack`,
  `enterprise-architecture-connection-pack`, `industry-closure-retail-lending-profile-pack`.
- **ProfilePack/consumers** (profile=`projection`/`project`, real `requires`
  edge into the kernel): `fortune5-enterprise-architecture-pack`,
  `industry-closure-retail-lending-profile-pack` (already counted above —
  both roles).
- **Independent domain semantics — `intent="keep-separate"`** (zero shared
  vocabulary with the kernel candidate, per §3's court data, AND no
  `[capabilities] requires` edge): `fortune5-architecture-pack` (0 common with
  `enterprise-architecture-pack`), `industry-closure-ledger-pack` (0 common
  with every other member in the family — it provides a vocabulary nothing in
  *this* 14-pack slice's ontology shares at the class/predicate level, despite
  being a real `requires` target for 2 packs at the instance/query level; this
  is exactly the methodology note's "instance-level consumption ≠ vocabulary
  overlap" case, not a contradiction), `fortune5-data-residency-pack`,
  `fortune5-object-storage-law-pack`, `fortune5-retention-legal-hold-pack`,
  `fortune5-transaction-data-law-pack`, `fortune5-testing-bblock-pack`,
  `gh-enterprise-architecture-pack` — these encode distinct
  legal/regulatory/deployment domains per the fence rule's "independent domain
  semantics → preserve" and were **not** consolidated or merged.

**Lifecycle recording**: `docs/jira/v26.11.24/families/ea-abb-sbb-14.toml` plus
this audit doc *is* the step-8 evidence record for this slice of Issue #439
("Qualify the 80/20 canonical pack topology" — *"Keep legacy packs unchanged
until coverage, consumer impact, and replacement behavior are verified"*). No
`lifecycle.toml` state-machine entries were added and **zero packs were
merged, retired, or physically changed** this session — per the issue's own
quoted constraint and per step 7's "least-irreversible" preference order,
classification-with-evidence is as far as a single session can lawfully go
without the step-5 real-consumer-boundary-check (`consumer_boundary_check`
is `null` in every court report; `scripts/consolidation_court.py`'s own
docstring states this check needs an isolated consumer project + matching
`ggen` binary, out of a marketplace-only script's scope).

## 5. Consolidation receipt (step 10)

- **Subject**: 14 packs under `packs/{enterprise-architecture,ea-projection-admission,
  enterprise-architecture-connection,fortune5-architecture,fortune5-data-residency,
  fortune5-deployment-blocks,fortune5-enterprise-architecture,fortune5-object-storage-law,
  fortune5-retention-legal-hold,fortune5-testing-bblock,fortune5-transaction-data-law,
  gh-enterprise-architecture,industry-closure-ledger,industry-closure-retail-lending-profile}-pack`,
  repo HEAD `1c08086c8` at session start.
- **Classes assigned**: see §4.
- **Semantic facts preserved**: all 14 pack directories, ontologies, gates,
  queries, templates unchanged except the 4 additive `[graph]` tables (§3) —
  zero deletions, zero renames.
- **Target ownership**: unchanged (no generated-target collisions introduced;
  `[graph]` is a dependency-order fact, not a generation target).
- **Admission correspondence**: `marketplace.py validate` exit 0 before and
  after (same pre-existing refusal set, §2); 96+10+6 real pytest tests green.
- **Authority ceiling**: unchanged — confirmed `SELECT` only on the one pack
  that declares it explicitly (`fortune5-enterprise-architecture-pack`); no
  edit widened any ceiling.
- **Replay**: `python3 scripts/marketplace.py catalog` run twice, byte-identical.
- **Deleted surfaces**: none.
- **Rollback**: `git checkout -- packs/enterprise-architecture-pack/pack.toml
  packs/industry-closure-ledger-pack/pack.toml
  packs/fortune5-enterprise-architecture-pack/pack.toml
  packs/industry-closure-retail-lending-profile-pack/pack.toml &&
  rm tests/test_graph_table_dependency_order.py
  docs/jira/v26.11.24/families/ea-abb-sbb-14.toml
  docs/reference/abb-sbb-consolidation-audit-26.11.24.md` fully reverts this
  session's changes.
- **Unresolved non-equivalences**: the 8 `intent="keep-separate"` packs in §4
  — proven by zero vocabulary overlap + no requires edge, not merely asserted.
- **Open items carried forward** (not this session's to close): RFC DoD #6
  (byte-identity proof for QualificationReceipt) and #7 (autofde-lab exposure)
  are PARTIAL/MISSING per §1; the "RFC DoD #9" comment discrepancy is
  unresolved; the repo-wide `PACK_SYMLINK` blocker (§2) prevents a full
  `scripts/qualify-marketplace.sh`/`admit-config.sh` run across the whole
  marketplace (it does not block the EA-family-scoped evidence gathered here).
