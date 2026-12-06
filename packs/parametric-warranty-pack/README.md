# parametric-warranty-pack

Parametric cyber warranty eligibility keyed to `cwe_unlock_mask == 0`. Ontology terms are reused
from fmam `warranty.rs`, `cve_unlock.rs` and `cve_unlock_warranty.ttl`. No prices are asserted:
every quote amount is `UNSET` or carries a source IRI.

## Layout

- `ontology.ttl`: Fleet, WarrantyQuote, Trigger, EligibilityState, CweBit.
- `gates/`: 010 fleet mask, 020 quote UNSET-or-sourced, 030 mask==0 sole eligible, 040 no private
  namespace. Any returned row is a refusal.
- `witnesses/{pass,fail}/`: one pair per gate stem, run by `gate-court.toml`.
- `templates/data/eligibility_table.json.tera` writes `data/eligibility_table.json`.
- `templates/docs/quote_form.md.tera` writes `docs/QUOTE_FORM.md`.

## See Also

- `pack.toml`
- `gate-court.toml`
