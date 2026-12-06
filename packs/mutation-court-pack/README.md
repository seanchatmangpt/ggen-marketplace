# mutation-court-pack

The ZD4-MUT-80 mutation court as admitted RDF (semantic source `ontology.ttl`, namespace `https://fmam.dev/ns/mutation-court#`, prefix `mut:`).

## Identity

- 80 mutants `M01..M80`, 16 groups of 5 (strata names as in the fmam registry).
- Each `mut:Mutant` carries `mutantId`, `seq`, `inGroup`, `repoRoot`, `relPath`, `status`,
  `killCmd`, `expectedSignature`, `compileKill`; ACTIVE rows add `anchor` + `replacement`;
  PENDING_TARGET rows add `pendingReason` and no mutation; optional `cwd`, `envKey`/`envValue`.
- Source of transcription: `/Users/sac/fmam/scripts/gates/zd4_mut80_registry.json` (read-only).

## Gates

`gates/010..100` are violation-polarity SELECTs (any row is a refusal). Count and family gates
carry an anti-vacuity branch: an empty family fires a row. Witnesses share the gate's exact stem.
`runners/semantic_runner.py` (copied from interchangeable-parts-qualification-pack) runs ALL gates
on every witness: a pass witness must yield zero rows in every gate and conform to
`ontology/shapes.ttl`; a fail witness must fire exactly its own gate. Witnesses are therefore
reduced complete corpora (4 mutants, 2 groups of 2, Court `MINI`), and the 80/16/5 pin in gate
010 is scoped to the Court named `ZD4-MUT-80` (the shipped ontology).

Current registry state: 65 ACTIVE, 15 PENDING_TARGET (M11-M20 `langsec-*`, moved out of fmam,
ggen-projected only; M56-M60 `field_gap`). Pending rows carry `killCmd "true"`, signature `FAIL`,
no anchor/replacement (gates 060/070/080 consider ACTIVE rows only; 090 requires reason, no mutation).

| gate | law |
|---|---|
| 010 | exactly one Court with name and counts; the Court named ZD4-MUT-80 declares 80 mutants, 16 groups, group size 5 |
| 020 | Mutant count equals the Court's declared count (80) |
| 030 | Group count equals the Court's declared count (16) |
| 040 | every Group has exactly groupSize members; every Mutant is grouped, stratum = ceil(seq/5) |
| 050 | ids unique and contiguous (`M` + zero-padded seq), seq unique and in 1..N |
| 060 | every ACTIVE row has anchor, replacement, killCmd, expectedSignature |
| 070 | ACTIVE anchor differs from replacement |
| 080 | no two ACTIVE rows share (repoRoot, relPath, anchor) |
| 090 | status in {ACTIVE, PENDING_TARGET}; PENDING rows carry no mutation and a reason (inert `killCmd "true"` placeholders M56-M60 may omit it) |
| 100 | every Mutant has repoRoot, relPath, status, killCmd, expectedSignature, compileKill (template-required) |

## Manufacture

`out/zd4_mut80_registry.json` (template
`templates/registry/zd4_mut80_registry.json.tera`), same schema and key order as the hand
registry. Coordinator diff:

```bash
diff <(python3 -m json.tool out/zd4_mut80_registry.json) \
     <(python3 -m json.tool /Users/sac/fmam/scripts/gates/zd4_mut80_registry.json)
```

## Evidence boundary

Marketplace admission and ggen manufacture only. No mutant is applied or claimed killed; PENDING
rows are loud, never counted killed. No execution authority.
