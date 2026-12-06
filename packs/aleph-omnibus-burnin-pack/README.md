# aleph-omnibus-burnin-pack

Project-profile pack for the ALEPH omnibus 96 hour burn-in.

## Identity

- Semantic source: `ontology.ttl` (namespace `https://fmam.dev/ns/aleph-omnibus-burnin#`).
- Gates (violation polarity, any row refuses; an empty family is itself a violation):
  `010_epoch_structure` (8 contiguous epochs summing to 96 h), `020_epoch_gate_checkpoint`,
  `030_kill_laws_25`, `040_ctq_24`. Witnesses share each gate's exact stem.
- Templates write the fmam burn-in scripts and docs (paths relative to the pack dir; the
  coordinator routes them into `/Users/sac/fmam`).

## Evidence boundary

Marketplace admission and ggen qualification only. Cloud and surety epochs are SIMULATED.
No execution authority.
