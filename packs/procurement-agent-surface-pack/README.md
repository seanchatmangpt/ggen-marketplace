# procurement-agent-surface-pack

Standing: UNVERIFIED

Machine-readable vendor procurement surface for buyer AI agents. Public vocabularies only
(schema.org Question/Answer, SKOS, Dublin Core). Sibling of `langsec-cartridge-pack` and
`revops-aleph-2027-pack`, whose route, offer and report IRIs (`urn:fmam:pack:revops-aleph-2027-pack:*`)
are the answer sources.

## Contents

- `ontology.ttl`: ProcurementQuestion (security posture, pricing, deadline coverage, data residency),
  Answer with `dcterms:source` IRI, claim IRIs, manifest declaration (cap 10240 bytes).
- `templates/data/procurement_manifest.json.tera`: `/.well-known/procurement-manifest.json`.
- `templates/docs/PROCUREMENT_FAQ.md.tera`: `docs/PROCUREMENT_FAQ.md`, receipt-backed answers only.
- `gates/*.rq` with `witnesses/{pass,fail}/<stem>.ttl`, run by `gate-court.toml`.

## Gates

| gate | refuses |
|---|---|
| 000 | any private namespace |
| 010 | Answer without a source IRI; Question without an Answer |
| 020 | source that is not `urn:fmam:receipt:*` or `urn:fmam:pack:*` |
| 030 | free-text claim; claim object that is not an IRI |
| 040 | manifest cap above 10240, missing, mis-pathed |
| 050 | uncovered or unknown question category |
| 060 | claim whose source differs from its Answer |

No DO authority. SELECT != CONSTRUCT != DO.

## See Also

- `../revops-aleph-2027-pack/README.md`
- `../langsec-cartridge-pack/README.md`
