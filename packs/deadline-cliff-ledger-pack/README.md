# deadline-cliff-ledger-pack

Ledger of dated enterprise forcing deadlines for the RevOps router, reusing the `eda:` clock
vocabulary of `eu-data-act-cra-clock-pack`.

| Deadline | Date (claim) |
|---|---|
| SAP Mobile Platform 3.2 / Work Manager | 2026-12-31 |
| BizTalk Server 2016 end of support | 2027-01-11 |
| EU Data Act cloud switching (Art. 29(1)) | 2027-01-12 |
| EU CRA reporting obligations (`DL-EU-CRA-REPORTING`) | 2026-09-11 |
| EU CRA CE marking (`DL-EU-CRA-CE-MARKING`) | 2027-12-11 |
| SAP ECC mainstream maintenance end | 2027-12-31 |

Every date is `UNVERIFIED` with an `example.org/placeholder` source IRI. The owner verifies
against vendor or statute text, replaces `eda:source`, adds an `eda:evidence` IRI, and only then
changes `eda:verified`. Not legal advice. Grants no execution authority.

## Projections

- `docs/deadlines.json`, `docs/deadline_table.md` (static facts)
- `scripts/days_remaining.mjs` (days remaining computed at runtime, never baked in)

## Gates

- `000_forbid_private_namespaces` (witness-only namespace whitelist)
- `010_date_and_source_required` (xsd:date and IRI source)
- `020_verified_requires_evidence` (closed vocabulary; non-UNVERIFIED needs Evidence IRI)

## See Also

`../eu-data-act-cra-clock-pack`, `../langsec-cartridge-pack`
