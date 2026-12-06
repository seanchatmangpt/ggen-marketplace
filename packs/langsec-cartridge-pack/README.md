# langsec-cartridge-pack

Standing: UNVERIFIED

`project` profile pack and source of truth for the 0x9F1AC402 caged-decompressor cartridge
contract. Consumers take constants, layout offsets, refusal table and conformance vectors from
the projections below; no text here claims equality with any hand-written crate.

Provenance only: the hand-built reference crate was moved out of fmam to
`/Users/sac/langsec-moved-from-fmam/crates/langsec-cartridge` (`src/lib.rs`). It is a reference
copy, not part of fmam, and not a gate subject.

## Identity

- Semantic source: `ontology.ttl` (namespace `https://fmam.dev/ns/langsec-cartridge#`).
- Gates (violation polarity, any row is a refusal, each with an anti-vacuity branch):
  `010_verify_before_decode`, `020_payload_cap`, `030_brotli_wbits`, `040_hash_check`,
  `050_refusal_codes`, `060_cage_layers`, `070_constants_match_caps`, `080_vectors_resolve`.
  Witnesses under `witnesses/pass` and `witnesses/fail` share the gate's exact stem.
- Templates: `templates/rust/cartridge_consts.rs.tera` to `src/cartridge_consts.rs`;
  `templates/rust/cartridge_layout.rs.tera` to `src/cartridge_layout.rs` (field offsets and
  lengths, endian tags, base header hex, open() step order, Brotli WBITS law);
  `templates/data/conformance_vectors.json.tera` to `vectors/conformance_vectors.json`
  (positive and negative envelope_parse, brotli_prefilter and zstd_decode vectors, each negative
  naming its rule id, refusal code and reason);
  `templates/docs/CARTRIDGE_CONTRACT.md.tera` to `docs/CARTRIDGE_CONTRACT.md`.
  Outputs sit at ordinary pack-relative paths; there is no `generated/` directory.

Scope: data and contract only. Derivable from RDF and projected: header layout, caps, WBITS law,
end-byte law, refusal table, verify-before-decode step order, vectors. Not projected: decoder
control flow, ML-DSA verification and Brotli/Zstd decoding bodies.

## Derived names

The six cage layer names and the refusal rule ids (R01..R36, with R10a/b and R14a/b/c) are
authored in this ontology (the reference copy does not name them). Rule `reason` strings originate
from the reference copy's refusal strings (provenance); the layer assignment of each rule is
derived. R22, R35, R36 and the producer use of R06 are producer-side refusals.

Court runner: `runners/semantic_runner.py` is copied from
`interchangeable-parts-qualification-pack` with two local deltas (evaluates only the gate named by
`--gate`; SHACL runs only if `ontology/shapes.ttl` exists, which this pack lacks). Constants with `lsc:inSource false` (`BROTLI_MAX_WBITS`,
`BROTLI_END_BYTE`, `ZSTD_MAGIC`) are derived in the ontology.

## Evidence boundary

Marketplace admission and ggen qualification only. No execution authority.
