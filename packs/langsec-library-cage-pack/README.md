# langsec-library-cage-pack

Standing: UNVERIFIED

`project` profile pack cataloging third-party parser libraries to be caged behind the langsec
airlock. Sibling shape of `langsec-cartridge-pack`.

## Identity

- Semantic source: `ontology.ttl` (namespace `https://fmam.dev/ns/langsec-library-cage#`),
  13 libraries: zlib, libpng, libjpeg, expat, libxml2, langsec-json-airlock, sqlite, protobuf,
  yaml, toml, brotli, zstd, openssl-asn1. The former json-c id/row is now
  `langsec-json-airlock` (ontology node `lsl:json_airlock`, CWE bit7 only).
- CWE bits: the real 10-bit `CWE_BIT_TABLE` from
  `/Users/sac/fmam/crates/fmam-abi/src/cve_unlock.rs`. Memory-safety CWEs (119, 125, 787) are
  not in the table and are not claimed.
- Cage status vocabulary: `ALIVE | UNVERIFIED | UNSUPPORTED`. ALIVE only where a local cage
  exists (`langsec-cartridge` for brotli/zstd, `langsec-toml`, `langsec-json-airlock`, all under
  `/Users/sac/langsec-moved-from-fmam`) and always with an Evidence IRI. The
  `langsec-json-airlock` row (bit7 only, CWE-915) notes that the cage covers the JSON format,
  not a binding of the json-c C library.
- Bit mappings for ALIVE rows: `langsec-json-airlock` = bit7; `toml` = bit3 + bit7 (symlink
  swap CWE-22, unknown keys refused CWE-915); `brotli` and `zstd` = bit9 as a catalog mapping
  of decoder exposure class only. The cartridge source carries no CWE-200 refusal, so no
  CWE-200 enforcement is claimed.
- Gates (violation polarity): `010_library_has_cwe_bit`, `020_cwe_pair_in_real_table`,
  `030_alive_requires_evidence`, `040_status_vocabulary`, `050_no_private_namespace`
  (witness-only). Witnesses under `witnesses/pass` and `witnesses/fail` share the gate stem.
- Templates: `templates/data/library_cage_catalog.json.tera` to
  `catalog/library_cage_catalog.json`; `templates/docs/LIBRARY_CAGE_CATALOG.md.tera` to
  `docs/LIBRARY_CAGE_CATALOG.md`. Ordinary pack-relative paths.

## Evidence boundary

Marketplace admission and ggen qualification only. No execution authority.
