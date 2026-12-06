# airlock-antibody-pack

Standing: UNVERIFIED

Ontology-backed airlock antibody rules. `published=false`; marketplace admission and ggen
manufacture only, no execution authority.

## Model

- `HostileProbeCluster`: `clusterId`, `shapeSignature` (regex over lowercase payload hex),
  `sampleHex` (must match its own signature).
- `AntibodyRule`: one cluster, SHACL prefilter segment of at most 1024 bytes, authored
  `falsifiedAgainstValid` and `falsePositives` (must be 0).
- `BroadcastRing`: ring nodes and the admitted rules the ring distributes.

## Manufactured files

| template | output |
|---|---|
| `templates/ttl/antibody_rules.ttl.tera` | `rules/antibody_rules.ttl` (one segment per rule) |
| `templates/python/falsify_rules.py.tera` | `runners/falsify_rules.py` |
| `templates/json/broadcast_ring.json.tera` | `rules/broadcast_ring.json` |

## Gates

`000` no private namespace, `010` fp zero and falsified count, `020` size at most 1024,
`030` rule has cluster, `040` ring admits only fp-0 falsified rules, `050` sample matches
signature. Witnesses under `witnesses/pass` and `witnesses/fail`.

## Falsification court

```bash
python3 runners/falsify_rules.py --rules rules/antibody_rules.ttl --corpus corpus/valid
```

Exit 0 clean, 1 false positive, 2 refusal. The ontology counts are claims; this harness
re-measures them.

## See Also

`../langsec-cartridge-pack`
