# ggen-selfhost-court-pack

Standing: UNVERIFIED

`project` profile pack (not published). Reproducible-build / diverse-double-compiling court, DfCM
composition C20: two distinct GeneratorIdentity over identical input digests must produce identical
output digests.

## Identity

- Semantic source: `ontology.ttl` (namespace `https://fmam.dev/ns/selfhost-court#`).
- Gates (violation polarity, any row is a refusal): `000_forbid_private_namespaces` (copied from
  `mobile-ui-layout-pack`; whitelist adds the pack's own `sdc:` namespace),
  `010_run_records_three_digests`, `020_comparison_pairs_distinct_identities`,
  `030_generator_identity_complete`, `040_court_policy`, `050_identity_sync_args` (every identity
  carries `sdc:syncArgs`, starting with `sync run`; candidate 26.11.5 runs
  `sync run --skip-ea-admission`, stage0 26.9.x runs `sync run`). Witnesses under `witnesses/pass` and
  `witnesses/fail` share the gate's exact stem.
- Templates: `templates/orchestrator/selfhost_court.py.tera` to `orchestrator/selfhost_court.py`;
  `templates/docs/SELFHOST_COURT.md.tera` to `docs/SELFHOST_COURT.md`.
- Court runner: `runners/semantic_runner.py` copied from `langsec-cartridge-pack`.

## Use

```bash
GGEN_BIN_STAGE0=/path/to/ggen-26.9.28 GGEN_BIN_CANDIDATE=/path/to/ggen-26.11.5 \
  python3 orchestrator/selfhost_court.py --project <ggen-project> --receipt /tmp/court.json
```

The receipt records each run's exact argv at `runs[].argv`. Divergence between versions is a valid
FAIL (exit 1), not an error.

The orchestrator also writes `/tmp/court.json.ttl`; gates 010/020/030 accept it as a graph.

## Evidence boundary

Marketplace admission and ggen manufacture only. No execution authority. blake3 is compared only
when the Python `blake3` module is importable; sha256 is mandatory. When it is absent the receipt
records `blake3: "unavailable"` and per-run `blake3_status: "unavailable"` explicitly.

Court behavior: the first identity runs twice in separate scratch dirs (differing digests give
`REFUSED_NONDETERMINISTIC`); each binary's `--version` must contain the declared version and the two
reported versions must differ; symlinks are hashed by `readlink` target; generator runs execute in
their own session and the process group is killed on timeout.

Repository hygiene: `orchestrator/__pycache__/` and `.ggen/keys/` (signing and verifying keys) are
local artifacts and must be untracked (gitignored, never committed).
