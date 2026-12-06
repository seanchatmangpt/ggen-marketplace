# Deadline Cliff Ledger

Projection of `ontology.ttl`. Dates are claims; `UNVERIFIED` rows await owner verification
against vendor or statute text. Not legal advice. Days remaining are computed at runtime:
`node scripts/days_remaining.mjs [--md]` (reads `docs/deadlines.json`).

| Id | Deadline | Kind | Date | Standing | Source | Evidence | Needs legal review |
|---|---|---|---|---|---|---|---|
| DL-EU-CRA-REPORTING | EU CRA vulnerability and incident reporting obligations apply (Art. 14) | statute | 2026-09-11 | UNVERIFIED | https://example.org/placeholder/source/eu-cra-art-14 |  | true |
| DL-SAP-SMP32-WORKMANAGER-END | SAP Mobile Platform 3.2 / Work Manager end of maintenance | vendor-eol | 2026-12-31 | UNVERIFIED | https://example.org/placeholder/source/sap-smp-3-2-work-manager |  | false |
| DL-BIZTALK-2016-EOL | Microsoft BizTalk Server 2016 end of support | vendor-eol | 2027-01-11 | UNVERIFIED | https://example.org/placeholder/source/biztalk-2016-eol |  | false |
| DL-EU-DATA-ACT-SWITCHING | EU Data Act cloud switching: switching charges end (Art. 29(1)) | statute | 2027-01-12 | UNVERIFIED | https://example.org/placeholder/source/eu-data-act-art-29 |  | true |
| DL-EU-CRA-CE-MARKING | EU CRA CE marking and main obligations apply | statute | 2027-12-11 | UNVERIFIED | https://example.org/placeholder/source/eu-cra-art-71 |  | true |
| DL-SAP-ECC-MAINSTREAM-END | SAP ECC mainstream maintenance end | vendor-eol | 2027-12-31 | UNVERIFIED | https://example.org/placeholder/source/sap-ecc-mainstream-maintenance |  | false |

