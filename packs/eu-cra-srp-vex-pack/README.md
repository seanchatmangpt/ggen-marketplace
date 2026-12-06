# eu-cra-srp-vex-pack

EU Cyber Resilience Act Art. 14 reporting as RDF: ENISA SRP report stages (24 h early warning,
72 h notification, final report), a per-stage SRP field checklist, and fmam VEX statement semantics
(`cwe_unlock_mask == 0` yields `not_affected` with a justification).

## Layout

- `ontology.ttl`, `ontology/shapes.ttl` — semantic source and datatype shapes.
- `gates/*.rq` — violation-polarity gates (any row refuses); `witnesses/{pass,fail}/` per gate stem.
- `templates/data/vex_emitter_table.json.tera` → `vex/vex_emitter_table.json`.
- `templates/docs/SRP_FIELD_CHECKLIST.md.tera` → `docs/SRP_FIELD_CHECKLIST.md`.

Standing: UNVERIFIED. `published = false`. SRP field names are not verified against the platform.
Marketplace admission and ggen manufacture only; no filing authority.

## See Also

- `/Users/sac/fmam/crates/fmam-cli/src/vex_report.rs`
- `/Users/sac/fmam/crates/fmam-core/src/warranty.rs`
