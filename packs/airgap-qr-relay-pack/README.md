# airgap-qr-relay-pack

Standing: UNVERIFIED

`project` profile pack (unpublished; same sibling shape as `langsec-cartridge-pack`) modelling
air-gapped transfer of sealed fmam frames over QR. Scaffolded by hand; no `ggen sync`, court run
or Node run has been executed on it.

## Identity

- Semantic source: `ontology.ttl` (namespace `https://fmam.dev/ns/airgap-qr-relay#`).
- Frame kinds: `aod` 416 B (`AOD_MIN_LEN`, fmam-abi `aod_codec.rs`), `CtrtShadow` 352 B (CTRT
  trailer, `quarantine.rs`), `PCCf` 736 B (`PCCF_LEN`, fmam-verify `src/lib.rs:28`; flag
  `FLAG_HAS_PCCF_736` in fmam-abi). Two FIPS 180-4 known-answer vector frames carry real digests.
- QR binary-mode max 2953 B. Profiles: `max` (cap 2953, payload 2941) and `robust` (cap 400,
  payload 388), each with a 12 B chunk header and 25 % fountain repair overhead (parameters only;
  no fountain encoder).
- Gates (violation polarity, any row refuses): `000_forbid_private_namespaces` (copied from
  `mobile-ui-layout-pack`; local delta admits this pack's own namespace), `010_frame_fits_or_chunked`,
  `020_chunk_math`, `030_profile_math`, `040_transfer_digest`, `050_frame_sizes_match_abi`.
  Witnesses under `witnesses/pass|fail` share the gate stem.
- Templates: `templates/data/chunk_plan.json.tera` to `data/chunk_plan.json`;
  `templates/node/relay.mjs.tera` to `src/relay.mjs`; `templates/node/relay_selftest.mjs.tera` to
  `src/relay_selftest.mjs`.

## Evidence boundary

Marketplace admission and ggen manufacture only. No execution authority.
