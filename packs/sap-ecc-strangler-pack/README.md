# sap-ecc-strangler-pack

Standing: UNVERIFIED

SAP ECC strangler-fig overlay as RDF. Modules (FI/CO, MM, SD, PM, Work Manager) own IDoc/OData
interfaces typed as airlock entry points (size cap, strict-parse flag), each mapped to a
candidate FIBO/ACTUS target concept (UNVERIFIED against a pinned FIBO release) and each module
carries a strangler phase (observe, shadow, cutover). Not published (`published=false` sibling
shape of `langsec-cartridge-pack`); no execution authority.

- `ontology.ttl` is the semantic source (namespace `sap:` = `https://fmam.dev/ns/sap-ecc-strangler#`).
- `gates/*.rq` are violation-polarity SELECTs; any row refuses. `000_forbid_private_namespaces.rq`
  is copied from `mobile-ui-layout-pack` and is a witness-court gate: it targets witness
  fragments, and would flag `sap:` if run over `ontology.ttl` itself (same as `lsc:` siblings).
- `witnesses/{pass,fail}/<gate-stem>.ttl` with `gate-court.toml` and `runners/semantic_runner.py`.
- `templates/data/cartridge_manifest.json.tera` -> `manifests/cartridge_manifest.json`.
- `templates/rust/adapters.rs.tera` -> `src/adapters.rs` (one `mod` per interface).

Gate court: `python3 runners/semantic_runner.py --gate gates/<stem>.rq --witness
witnesses/<pass|fail>/<stem>.ttl --expectation <pass|fail>`.
