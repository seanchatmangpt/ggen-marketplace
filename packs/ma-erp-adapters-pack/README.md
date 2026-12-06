# ma-erp-adapters-pack

Standing: UNVERIFIED

Mid-market ERP assimilation overlay as RDF. Systems (NetSuite, QuickBooks, Dynamics 365,
Workday, Epicor) own interfaces (REST, SOAP, OData, file export) typed as airlock entry points
(size cap, strict-parse flag). Each interface maps to a candidate FIBO/ACTUS-style target token
(not a claimed IRI, UNVERIFIED against any pinned release); each system carries an assimilation
phase (observe, shadow, cutover). Shape and gate design copied from `sap-ecc-strangler-pack`;
no execution authority.

- `ontology.ttl` is the semantic source (`mae:` = `https://fmam.dev/ns/ma-erp-adapters#`).
- `gates/*.rq` are violation-polarity SELECTs; any row refuses. `000_forbid_private_namespaces.rq`
  is a witness-court gate (would flag `mae:` if run over `ontology.ttl` itself).
- `witnesses/{pass,fail}/<gate-stem>.ttl` with `gate-court.toml` and `runners/semantic_runner.py`.
- `templates/data/assimilation_manifest.json.tera` -> `manifests/assimilation_manifest.json`.
- `templates/rust/adapters.rs.tera` -> `src/adapters.rs` (one `mod` per interface, no accept path).

Gate court: `python3 runners/semantic_runner.py --gate gates/<stem>.rq --witness
witnesses/<pass|fail>/<stem>.ttl --expectation <pass|fail>`.

## See Also

`sap-ecc-strangler-pack`
