# Pack Staleness Census (2026-11-24)

Standing: PARTIAL_ALIVE. Classification/evidence-recording only — **zero pack
directories deleted, merged, or renamed this pass**; no `marketplace.active.toml`
change. Per Issue #439's constraint, already quoted in
`docs/reference/abb-sbb-consolidation-audit-26.11.24.md`: *"Keep legacy packs
unchanged until coverage, consumer impact, and replacement behavior are
verified."*

## 1. The tool

`scripts/staleness_census.py` (new, reusable): computes each pack's last
git-commit-touch date in one `git log --name-only` pass (not 382 per-directory
calls), cross-references `marketplace.active.toml`'s active list and
`lifecycle.toml`'s already-tracked packs, and emits a JSON census. Takes
`--cutoff-days` (default 30) and `--as-of`, so the same question is answerable
again later without re-deriving the git-log pass by hand.

```
python3 scripts/staleness_census.py --as-of 2026-11-24 --report ...
```

## 2. Real numbers (cutoff 2026-10-25, i.e. 30 days before 2026-11-24)

| Metric | Count |
|---|---|
| Total packs | 382 |
| Stale (last touch < 2026-10-25) | 247 (65%) |
| Fresh | 135 |
| Stale AND in `marketplace.active.toml`'s 29-pack active list | 14 |
| Stale AND already tracked in `lifecycle.toml` | 61 |
| **Real review backlog** (stale, not active, not already tracked) | **174** |

Context that matters for interpreting these numbers: the oldest pack on disk
was last touched only **~45 days** before this census (2026-10-10,
`a2a-conformance-pack`) — this repo already ran a one-time **"7d-staleness
deletion court"** on 2026-10-01 (commit `ee6008a41`) that purged 68 packs
after narrowing an initial 288-stale-candidate list via a conservation/
consumer-reference court. Git-commit age alone is therefore a weak,
repo-wide-noisy signal in this fast-churning catalog — most of the 247 "stale"
packs are not forgotten, they simply weren't touched in this particular
30-day window. This census treats age as a review trigger, never as
automatic deletion/consolidation evidence (per
`docs/explanation/class-closure-and-consolidation.md`'s fence rule: burden of
proof is on equivalence/supersession, never on preservation).

## 3. Grouping the 174-pack backlog

Naming-prefix heuristic (leading token before the first `-`, after stripping
a trailing `-pack`) — the same heuristic that correctly identified the
14-pack EA family in the prior audit:

- **31 prefix groups with ≥2 members**, covering **93** packs.
- **81 packs** had no naming-prefix peer in the backlog at all.

Per the fence rule, a naming-prefix group is a *grouping* heuristic only, not
evidence — each group still needed its own real vocabulary-diff court before
any classification claim.

## 4. Real court run per group (31 families)

Ran `scripts/consolidation_court.py` (v4 methodology — `rdflib` installed
into a scratch venv, since the ambient `python3` lacks it and silently falls
back to a known-broken blanket-REFUTED methodology) against a family TOML per
group, authored at `docs/jira/v26.11.24/families/staleness/stale-<prefix>.toml`;
each report committed alongside its TOML at
`docs/jira/v26.11.24/families/staleness/stale-<prefix>-court-report.json`.

| Verdict | Count of families | `lifecycle.toml` intent recorded |
|---|---|---|
| REFUTED (0 shared pairs) | 16 | `keep-separate` |
| PARTIAL (mixed) | 8 | `review` |
| ADMITTED (every pair shares vocab) | 7 | `consolidate` (flag only — not executed) |
| **Total** | **31** | **93 packs covered** |

Notable finding: `stale-clap` (8 packs: `clap-noun-verb-{autonomic,behavior,
boundary,policies,routing,telemetry,verification,zeroconfig}-pack`) verdict
**REFUTED, 0/28 pairs** — despite being an obvious-looking naming family
(the same `clap-noun-verb-*` prefix as the already-wired `-schema/-crate/
-routing/-behavior/-boundary/-verification` family from the prior session's
`ggen` repo work, but these are a *different*, repo-local extension set),
zero real shared vocabulary. This is exactly the fence rule's point: naming
resemblance proved nothing here, and the real court caught it.

`stale-cs2`, `stale-frontier`, `stale-gh`, `stale-mfw`, `stale-nist`,
`stale-process`, `stale-strata` (7 families) verdicted ADMITTED — flagged `intent =
"consolidate"` in `lifecycle.toml`, which is advisory metadata only per the
registry's own contract (`docs/reference/pack-lifecycle-registry.md`:
"never changes `ggen sync run` output, archive bytes, digests, or
fingerprints"). None were physically merged — the procedure's step 5 real
consumer-boundary check (`consumer_boundary_check: null` in every report,
by the court script's own design) was not and could not be run here.

## 5. The 81 ungrouped packs

No naming-prefix peer existed in the backlog. Recorded in `lifecycle.toml`
with `intent = "review"` and a reason citing this census — explicitly **not**
classified as consolidate or keep-separate, since no comparison evidence
exists yet for them. This converts 81 silent UNKNOWNs into an auditable,
re-visitable queue rather than leaving them unflagged.

## 6. `lifecycle.toml` changes

All 174 real review-backlog packs now have a `[packs.<name>]` entry (previous
count: 92 tracked packs; new count: 266). Every entry carries `reason`,
`since = "v26.11.24"`, and (where applicable) `related`/`evidence` pointing
at the real family TOML + court report. No existing entry was modified.

## 7. Verification

- `python3 scripts/marketplace.py validate` → exit 0, `validated packs=382
  manifests=382 ...` (no `LIFECYCLE_*` refusals against the 174 new entries).
- `python3 scripts/marketplace.py catalog` run twice, `cmp` → byte-identical.
- **Pre-existing `PACK_SYMLINK` blocker resolved independently of this
  session's work**: the `packs/mobile-ui-layout-pack/node_modules/.bin/
  {playwright,playwright-core}` symlinks flagged in the prior audit
  (`docs/reference/abb-sbb-consolidation-audit-26.11.24.md` §2) are gone from
  the filesystem as of this run (not a git-tracked change — `git status`
  shows nothing for that path, so this was an untracked local artifact
  cleaned up outside this session, not something this session fixed).
  Re-verified clean: `scripts/consolidation_census.py` now exits 0
  (`legacy-census active=12 legacy=370 unresolved=69`), `scripts/
  admit-config.sh` now exits 0, `bash scripts/qualify-marketplace.sh` now
  exits 0.
- New test `tests/test_staleness_census.py` (6 tests, real `git log`
  subprocess + real file reads against this repo) — green, alongside the
  prior session's `tests/test_graph_table_dependency_order.py` (6 tests) and
  the pre-existing `tests/test_pack_dependency_order.py` (10 tests) — 22/22
  passed, no regressions.

## 8. Explicitly not done this pass

No pack directory deleted, renamed, or merged. No `marketplace.active.toml`
change. The 6 `consolidate`-flagged families and the 29 `review`-flagged
packs/families remain open items for a future session with the real
consumer-boundary check this tooling cannot perform.
