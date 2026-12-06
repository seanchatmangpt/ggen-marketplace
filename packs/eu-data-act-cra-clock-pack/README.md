# eu-data-act-cra-clock-pack

EU statutory clocks as admitted RDF: Data Act (Regulation (EU) 2023/2854) Chapter VI switching
clocks and Cyber Resilience Act (Regulation (EU) 2024/2847) Article 14 reporting clocks. Not
legal advice.

## Identity

- Semantic source: `ontology.ttl` (namespace `https://ggen.dev/ns/eda#`), including SHACL shapes.
- Projection: `templates/clock_table.md.tera` writes `docs/clock_table.md`;
  `templates/clocks.json.tera` writes `docs/clocks.json`. `queries/10-clocks.rq` mirrors
  the `clocks` query in both template frontmatters.
- Gates (any SELECT row is a refusal), each with `witnesses/pass` and `witnesses/fail` of the
  same stem:
  - `000_forbid_private_namespaces`: only public vocabularies plus `eda:`.
  - `010_clock_not_weakened`: clock figures pinned in a VALUES table inside the gate (not read
    from in-graph `statutory*`), joined on `eda:clockId`; refuses an unknown clock id, a max clock
    above or min clock below its pin, and unit or bound drift.
  - `020_erasure_step_required`: switching process without an Art. 25(2)(h) erasure step.
  - `030_zero_fee_after_cutoff`: nonzero switching charge on or after 2027-01-12.
  - `040_empty_clock_family`: anti-vacuity, empty graph or regulation without clocks.
  - `050_clock_complete`: clock missing a required property.

## Uncertain figures

`DA-UNFEASIBILITY-NOTICE` (14 working days) carries `eda:needsLegalReview true`: the Data Act
does not define working days. CRA clocks are cited at Article 14 paragraph level.

## Evidence boundary

Marketplace admission and ggen qualification only. No execution authority.
