# hypothetical-rule-cartridge-pack

Standing: UNVERIFIED

`project` profile pack of sample hypothetical regulation cartridges for counterfactual replay
(`counterfactual-replay-pack`). Every numeric threshold is `ILLUSTRATIVE`; no statutory value is
claimed.

## Identity

- Semantic source: `ontology.ttl` (namespace `https://fmam.dev/ns/hypothetical-rule-cartridge#`).
  Rules HR01 amount cap (E504), HR02 jurisdiction allow-list (E503), HR03 disclosure flag (E50A,
  enforces host option `requireReceipt`). Refusal codes copied from `fmam_abi::RefusalCode`.
- Gates (violation polarity, any row refuses, each with an anti-vacuity branch):
  `010_refusal_codes`, `020_threshold_illustrative`, `030_no_private_namespace` (witness-only),
  `040_cartridge_identity`. Witnesses in `witnesses/pass|fail` share the gate stem.
- Templates: `templates/json/hypothetical_policy.json.tera` to `policy/hypothetical_policy.json`;
  `templates/docs/HYPOTHETICAL_CARTRIDGE_SUMMARY.md.tera` to
  `docs/HYPOTHETICAL_CARTRIDGE_SUMMARY.md`. No `generated/` directory.

## Replay use

```bash
node replay/replay_driver.mjs --corpus DIR --cartridge ontology.ttl \
  --policy policy/hypothetical_policy.json --out run.json
```

The digest is computed at runtime by the driver over the cartridge `.ttl` bytes; the ontology
carries only the `COMPUTED_AT_RUNTIME` placeholder. The host honours the top-level
`requireReceipt` option only; `hypotheticalRules` / `allowLists` are carried and digest-bound,
not enforced.

## Evidence boundary

Marketplace admission and ggen manufacture only. No execution authority.
