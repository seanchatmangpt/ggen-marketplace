# biztalk-escape-pack

Standing: UNVERIFIED

BizTalk Server 2016 (end of support 2027-01-11) integration estate as RDF. Artifacts
(Orchestration, Pipeline, Schema XSD, Map XSLT, Receive Port, Send Port) and adapters (FILE, FTP,
SFTP, MLLP, SQL, WCF, AS2, EDIFACT, X12) are airlock entry points with a strict-parse flag and a
size cap. Each artifact carries a target airlock entry (CANDIDATE, UNVERIFIED) and a strangler
phase (observe, shadow, cutover). Sibling shape of `sap-ecc-strangler-pack`; no execution
authority.

- `ontology.ttl` is the semantic source (`bt:` = `https://fmam.dev/ns/biztalk-escape#`).
- `gates/*.rq` are violation-polarity SELECTs; any row refuses. `000` is a witness-court gate.
- `witnesses/{pass,fail}/<gate-stem>.ttl` with `gate-court.toml` and `runners/semantic_runner.py`.
- `templates/data/migration_manifest.json.tera` -> `manifests/migration_manifest.json`.
- `templates/rust/adapters.rs.tera` -> `src/adapters.rs` (one `mod` per artifact).

Gate court: `python3 runners/semantic_runner.py --gate gates/<stem>.rq --witness
witnesses/<pass|fail>/<stem>.ttl --expectation <pass|fail>`.
