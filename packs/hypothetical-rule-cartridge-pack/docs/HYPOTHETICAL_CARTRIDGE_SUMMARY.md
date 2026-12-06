# Hypothetical rule cartridge summary

Standing: UNVERIFIED

- Cartridge: `hypothetical-sample` version `0.1.0`
- Digest: `COMPUTED_AT_RUNTIME` (sha256 over the exact cartridge bytes, computed by the replay driver)
- Every threshold below is ILLUSTRATIVE. No statutory or regulatory value is claimed.

## Rules

| Rule | Kind | Refuse when | Threshold | Status | Refusal | Host option |
|---|---|---|---|---|---|---|
| HR01 | threshold | `transaction.amount` gt | 10000 | ILLUSTRATIVE | 0xE504 RefusedCapacity | none |
| HR02 | allowlist | `transaction.jurisdiction` notIn | 1 | ILLUSTRATIVE | 0xE503 RefusedWitnessInvalid | none |
| HR03 | flag | `transaction.disclosureProvided` eq | 0 | ILLUSTRATIVE | 0xE50A RefusedQuarantine | requireReceipt |

## Rule intent

- **HR01**: Refuse a transaction whose amount exceeds the illustrative cap.
- **HR02**: Refuse a transaction whose jurisdiction is outside the illustrative allow-list.
- **HR03**: Refuse an unreceipted transaction (disclosure flag absent); the host enforces this via requireReceipt.

## Allow-lists (fictional codes)

- HR02: `XA`
- HR02: `XB`
- HR02: `XC`

## Replay boundary

`hosts/js/fmam_host.mjs` honours only the `requireReceipt` option (disclosure rule). The
`hypotheticalRules` and `allowLists` entries in `policy/hypothetical_policy.json` are carried and
digest-bound by the replay driver but are not enforced by the host.
