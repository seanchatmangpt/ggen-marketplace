# counterfactual-replay-pack

Standing: UNVERIFIED

`project` profile pack (published = false in the omnibus sense; no catalog claim). Replays N
historical `.aod` fossils against a hypothetical `.ttl` cartridge and diffs verdicts.

## Identity

- Semantic source: `ontology.ttl` (namespace `https://fmam.dev/ns/counterfactual-replay#`):
  `ReplayRun` (corpusDigest, cartridgeDigest, fossilCount, changedCount, unchangedCount),
  `VerdictDiff` (run, fossilId, beforeStatus, afterStatus), `Status` table
  (0x0000 and 0xE501..0xE50A from `crates/fmam-abi/src/lib.rs`).
- Gates (violation polarity, any row is a refusal): `000_forbid_private_namespaces`,
  `010_diff_has_before_after`, `020_run_records_digests`, `030_status_codes`,
  `040_summary_counts`. Witnesses share the gate stem under `witnesses/pass` and `witnesses/fail`.
- Templates: `templates/node/replay_driver.mjs.tera` to `replay/replay_driver.mjs`;
  `templates/node/diff_report.mjs.tera` to `replay/diff_report.mjs` (CSV plus markdown).

## Use

```bash
node replay/replay_driver.mjs --corpus DIR --cartridge hypo.ttl --policy policy.json --out run.json
node replay/diff_report.mjs --in run.json --out-prefix report
```

The driver calls the real `dist/fmam.wasm` via `hosts/js/fmam_host.mjs` (`FmamWafer.callAod`, op
0x0404 default). The wafer cannot ingest a `.ttl`; the cartridge is bound to the run by digest and
its enforcement is the `--policy` options object (for example `{"requireReceipt":true}` yields
0xE50A on unreceipted fossils). A missing policy, empty corpus or missing wasm refuses.

Scope: replay and diff only. No execution authority, no DO.
