# macc-edp-offer-pack

Standing: UNVERIFIED

Marketplace private-offer projection for Azure MACC and AWS EDP commit drawdown. Sibling shape of
`langsec-cartridge-pack`: `ontology.ttl`, violation-polarity `gates/*.rq` with pass/fail
`witnesses/`, `gate-court.toml`, templates under `templates/`.

## Surface

- Ontology: `meo:PrivateOffer` (also `odrl:Offer`), `meo:Meter` (FMUM, 280 B), `meo:SettlementClock`
  (Monday, P1W).
- Eligibility for commit drawdown is a boolean claim verified by the marketplace, never by this pack.
- Price slots are `UNSET` (no amount) or `SOURCED` (amount plus `meo:priceSource`).
- Templates: `offers/azure_private_offer.json`, `offers/aws_private_offer.json`,
  `docs/SETTLEMENT_RECORD.md`.
- Gates: 010 ODRL permission+duty, 020 price slots, 030 offer URN shape, 040 no private
  namespace, 050 meter 280 B and Monday clock, 060 eligibility claim.

## Known gap

`offer_gate.rs` and `marketplace.rs` define no offer-URN regex (only a non-empty offer id and the
license URN `urn:fmam:license:p28-sil:v3.0-universal`). Gate 030 encodes a regex derived from the
two in-tree URN families; replace it if a normative URN grammar lands.

## See Also

- `gates/`
- `witnesses/`
- `gate-court.toml`
