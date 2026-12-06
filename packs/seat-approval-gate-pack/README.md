# seat-approval-gate-pack

Standing: UNVERIFIED

`project` profile pack for Seat AS-01 dual-key approval of DO-class actions. Source of truth
for the policy table and the verifier skeleton; no text here claims equality with any
hand-written crate.

## Identity

- Semantic source: `ontology.ttl` (namespace `https://fmam.dev/ns/seat-approval#`).
- Provenance: `/Users/sac/fmam/crates/fmam-gaps/src/passkey.rs` (Seat typestate with distinct
  hardware `primary_hw`/`backup_hw`, replay set `used` in `RecoveryVault::break_glass`, check
  order replay-before-approvals) and `/Users/sac/fmam/crates/fmam-abi/src/lib.rs` (RefusalCode
  values `0xE501`, `0xE502`, `0xE503`, `0xE50A`).
- Gates (violation polarity, any row is a refusal): `000_forbid_private_namespaces` (copied
  verbatim from `mobile-ui-layout-pack`), `010_do_requires_receipt`, `020_no_construct_and_do`,
  `030_receipt_has_seat`, `040_refusal_codes`, `050_replay_nonce_unique`. Witnesses under
  `witnesses/pass` and `witnesses/fail` share the gate's exact stem.
- Templates: `templates/data/policy_table.json.tera` to `policy/policy_table.json`;
  `templates/node/seat_verifier.mjs.tera` to `node/seat_verifier.mjs`.

## Derived names and open seams

- The classification of each action into SELECT / CONSTRUCT / DO is authored in this ontology
  (opcode ids from `FmamOp`); it is not read from fmam.
- Replay refusal code: `passkey.rs` refuses a replayed break-glass digest with `0xE50A`
  (QUARANTINE); `otp/lib/fmam_otp/phase_transition.ex` refuses a diode nullifier replay with
  `0xE503`. This pack follows the Seat source (`0xE50A`).
- `0xE50A` sites in `passkey.rs`: burned nullifier (:203-204), revoked prf (:212-213), cloud
  endpoint (:272, :348-349), replayed digest (:351-352). Step `burned_or_revoked` (order 6, before
  `seat_known`) covers burned/revoked; `non_do_actuation` is pack-authored. The skeleton's
  `state.burned` (receipt `leaseNullifier`, as `passkey.rs` burns `lease_nullifier`) and
  `state.revoked` (receipt `credentialId`, revocation is per slot) key the E50A checks. The
  verifier iterates `STEP_ORDER` (from `sap:stepOrder`) over a `CHECKS` table and refuses to load
  if a step has no check function or a check has no step.
- `000_forbid_private_namespaces` admits only rdf/rdfs/xsd/sh/shui. This pack's own ontology
  uses the `sap:` namespace (as the sibling `langsec-cartridge-pack` uses `lsc:`), so the gate is
  exercised on public-only witness fragments, not on `ontology.ttl`.
- The verifier skeleton does not verify the passkey assertion cryptographically; the caller
  injects `state.verifyAssertion`, absent means refuse.

## Evidence boundary

Marketplace admission and ggen qualification only. No execution authority.
