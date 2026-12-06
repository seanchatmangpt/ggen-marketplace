# aoq1-guest-framing-pack

Standing: UNVERIFIED

AoQ1 constant-rate framing parameters kept inside the guest, as RDF. Sibling shape of
`langsec-cartridge-pack` (unpublished). Provenance: `/Users/sac/cgap/crates/cgap-aoq/src/`
(`generated_aoq_header_layout.rs`, `writer.rs`, `verify.rs`, `session.rs`), read not executed.

## Contents

- `ontology.ttl`: FrameParam, KeySlot, TrustBoundary, Benchmark, Capability records.
- `templates/rust/aoq1_params.rs.tera` -> `src/aoq1_params.rs`.
- `templates/js/aoq1_bench.mjs.tera` -> `bench/aoq1_bench.mjs` (no numbers; adapters via env).
- `gates/`: 000 private namespaces, 010 size and slot, 020 zero exported keys, 030 honest
  benchmark target, 040 WASI 0.3 sockets UNSUPPORTED. Witnesses under `witnesses/{pass,fail}`.

## Fences

- `memSlot` is an ordinal guest region index, not an address.
- Benchmark target is `UNSET`: no measured number exists, none is invented.
- WASI 0.3 sockets: `UNSUPPORTED` (no local runtime verified).
- Gate 000 is exercised on witness fragments; `ontology.ttl` itself uses the pack namespace
  `aq:` like `langsec-cartridge-pack` uses `lsc:`.
- Manufacture only; no execution authority.

## See Also

`../langsec-cartridge-pack/README.md`
