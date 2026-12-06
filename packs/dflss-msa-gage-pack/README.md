# dflss-msa-gage-pack

Gage R&R / MSA for the ALEPH-OMNIBUS burn-in as admitted RDF (`ontology.ttl`, namespace
`https://fmam.dev/ns/gage-rr#`, prefix `grr:`).

## Identity

- Crossed design: J=10 hosts x I=164 parts x K=10 repetitions = 16400 trials.
- Thresholds: %StudyVar <= 10 target, <= 30 conditional, cv_trimmed < 1.0.
- Attribute MSA: digest equality for `status_u16`, `receipt_blake3`, `RefusalDetail`
  (zero repeatability and reproducibility variance) plus Fleiss kappa == 1.0.
- Kernel parameters pinned (gate 020): `grr:poolingAlpha` 0.25, `grr:studySigma` 6 (both equal
  the fmam-dflss `measure.rs` defaults), `grr:ndcMin` 5.
- Pack-defined, no opcode counterpart: `cv_trimmed < 1.0` and `ndcMin` 5. fmam-dflss enforces
  neither; they are pack thresholds, not kernel refusals.
- Fleiss kappa degenerate case: when expected agreement p_e >= 1.0 the kernel refuses
  (`measure.rs` ~2138, ~2667) because kappa is undefined. Gate 030 treats `grr:expectedAgreement`
  >= 1.0 as agreement-by-construction (no FLEISS_KAPPA_NOT_1 row) unless a kappa below 1.0 is
  also stated.
- CTQ linkage: the study cites a `dflss:CTQ` (namespace `https://ggen.dev/dflss#`, owned by
  `dflss-pack`; referenced, not redefined).

## Gates

`gates/010..040` are violation-polarity SELECTs (any row is a refusal). Every count gate has an
anti-vacuity branch: an empty family fires a row. Witnesses share the gate's exact stem.

## Manufacture

- `docs/OMNIBUS_GAGE_RR_PLAN.md` (design cells table and a stdlib Python worksheet generator)
- `scripts/gates/gage_rr_design.json` (machine-readable design)

## Evidence boundary

Marketplace admission and ggen manufacture only. Hosts are named targets; no measurement has been
executed and no standing is claimed. No execution authority.
