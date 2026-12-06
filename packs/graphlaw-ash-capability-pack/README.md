# graphlaw-ash-capability-pack

Projects a typed Elixir capability surface for `AshGraphLaw` from the GraphLaw capability
registry. The pack exposes what GraphLaw already supports; it never reimplements RDF, SPARQL,
SHACL, ShEx, N3, Datalog, entailment or planning semantics.

## Identity

- Semantic source: `ontology.ttl` (namespace `http://seanchatmangpt.github.io/packs/graphlaw-ash-capability#`, prefix `gac:`).
- Registry schema consumed: `graphlaw.capability-registry/1` (identity block vendored from GraphLaw 26.11.25 (registry digests in `ontology.ttl`), ABI version 1; pack version 26.11.25).
- Digest keys: dual — `gac:surfaceBlake3`/`gac:registryBlake3` (graphlaw ≥ v26.10.28) and legacy `gac:surfaceSha256`/`gac:registrySha256`, each matching `^(blake3|sha256):[0-9a-f]{64}$` (`535f33570`, gate `gates/010_registry_identity.rq`).
- Target language: `ex` (`targets.toml`).

## Inputs

The consumer's `ontology.ttl` supplies, as RDF individuals under `https://graphlaw.dev/registry#`:

1. The registry statements emitted by `graphlaw-registry --print-ttl` (classes `gac:Registry`,
   `gac:Capability`, `gac:ResponseVariant`, `gac:CapabilityField`, `gac:EnumValue`,
   `gac:Dialect`, `gac:RefusalCode`, `gac:LawStep`, `gac:VocabularyEntry`, `gac:Limit` with
   scope, unit and source, and the typed `gac:Model`, `gac:ModelField`, `gac:ModelEnum`,
   `gac:ModelEnumValue`).
2. Consumer-supplied `gac:OpBinding` individuals (`gac:bindingOp`, optional
   `gac:bindingResultModule`, `gac:bindingLegacy`).

Digest-key contract (dual, since graphlaw v26.10.28): a `gac:Registry` must carry
surface + registry digests in either key family — `gac:surfaceBlake3` /
`gac:registryBlake3` (preferred, emitted by graphlaw ≥ v26.10.28) or legacy
`gac:surfaceSha256` / `gac:registrySha256` — both matching
`^(blake3|sha256):[0-9a-f]{64}$`; queries order by `?registry_blake3`. The
lease/receipt contract follows the same migration: Receipt `plan_blake3` /
`subject_blake3` (optional), Attestation `payload_blake3` (required) — gate
`gates/150_lease_receipt_required_fields_contract.rq`.

The vocabulary in this pack's `ontology.ttl` carries exactly one individual: the real
registry's identity block (`<https://graphlaw.dev/registry#registry>`, vendored verbatim
from `graphlaw registry/capability-registry.ttl`, marked `gac:registryIdentityOnly true`)
so dependent packs inherit the registry identity through the union graph. Count- and
coverage-completeness gates are scoped to populated registries (`gates/020`,
`gates/180`), so an identity-only declaration never fakes a population. A reduced
three-operation positive consumer lives in `qualification/consumer.ttl` (fixture registry
at `https://graphlaw.dev/registry-fixture#registry`); its digests are fixture strings, not
real registry digests.

## Outputs

Generated Elixir (never hand-edited by the consumer):

- `AshGraphLaw.Capability` behaviour and `AshGraphLaw.Capability.Registry`
- `AshGraphLaw.Capability.<Op>` per registry operation and `AshGraphLaw.Capability.API`
- `AshGraphLaw.Result.Term` and `AshGraphLaw.Result.<Op>` (operations without a
  `gac:bindingResultModule` override)
- `AshGraphLaw.Model.<Name>` structs (Lease, SignedLease, Receipt, Attestation, Plan, Action,
  PolicyEntry, PolicyOutcome; unknown keys kept in `:extra`), `AshGraphLaw.Model.Enums`, and
  `AshGraphLaw.Capability.Limits` (all/0 plus one accessor per limit)
- `documentation/reference/capabilities.md` and one reference page per operation
- `test/generated/capability_surface_test.exs` (pure, no wasm)

Gates compare against `gac:opCount`; no gate hardcodes the operation count.

## Typed models and limit scopes

| Model | Elixir module |
|---|---|
| Lease, SignedLease, Receipt, Attestation | `AshGraphLaw.Model.<Name>` (authority models, required by gate 150) |
| Plan, Action, PolicyEntry, PolicyOutcome | `AshGraphLaw.Model.<Name>` |

| Limit scope | Meaning |
|---|---|
| `abi` | request and structure bounds enforced at the JSON ABI |
| `hooks` | knowledge-hook rounds, firings and state size |
| `n3` | N3 reasoning iterations, derived facts, bytes and match steps |
| `plan` | plan size |
| `wasm` | outstanding wasm allocation |
| `duckdb`, `law`, `shacl` | admitted by gate 160 (scope vocabulary extension) |

## Projection target (graph-driven) and namespace behavior

Pack version: 26.11.25. ggen 26.11.5 has no `vars:` and no `[vars]`, and the environment is not
part of the contract. The projection target is a fact in the consumer's graph:
a `gac:ProjectionTarget` individual. Templates read it with `queries/target.rq` (exactly one row,
`?namespace ?path_prefix ?copyright_holder`); single-file templates declare `for_each: "target"`
and write `to: 'lib/{{ row.path_prefix }}/...'`. Per-operation and per-model templates select the
same columns in their driver query (`target_ops.rq`, `target_result_ops.rq`, `target_models.rq`)
by crossing the target pattern with the op or model rows.

| Property | Default (no target facts) | Meaning |
|---|---|---|
| `gac:targetNamespace` | `AshGraphLaw` | root Elixir module |
| `gac:targetPathPrefix` | `ash_graphlaw` | directory under `lib/` and telemetry app atom |
| `gac:targetCopyrightHolder` | `graphlaw contributors` | SPDX holder in generated headers |

Each property defaults independently, so a graph with no `gac:ProjectionTarget` projects the
`AshGraphLaw` surface byte-identically to before. Declare at most one target per graph.

Consumer example, `/Users/sac/graphlaw/graphlaw_ex/ontology/projection-target.ttl`:

```turtle
@prefix gac: <http://seanchatmangpt.github.io/packs/graphlaw-ash-capability#> .

gac:GraphlawExTarget a gac:ProjectionTarget ;
    gac:targetNamespace "GraphlawEx" ;
    gac:targetPathPrefix "graphlaw_ex" ;
    gac:targetCopyrightHolder "Sean Chatman" .
```

Namespace selects the call surface:

| `namespace` | call path | refusal module | telemetry |
|---|---|---|---|
| `GraphlawEx` | `<ns>.Capability.call/2` | `<ns>.Capability.Refusal` | `Telemetry.admit/3` |
| `AshGraphLaw` (and any other) | `<ns>.call/2` | `<ns>.Refusal` | `Telemetry.capability/3` |

The consumer `/Users/sac/graphlaw/graphlaw_ex` adds `ontology/projection-target.ttl` (above) to
its ontology imports and pins `pack_version = "26.11.25"`; no variables are set anywhere.

## Target outputs

`targets.toml` lists every output path (languages `ex`; model, enums, docs and test groups) so a
consumer's PROJECTIONS prune is explicit: `lib/<pp>/capability.ex`, `capability/{registry,api,limits,<op>}.ex`,
`result/{term,<op>}.ex`, `model/{enums,<model>}.ex`, `documentation/reference/**`,
`test/generated/capability_surface_test.exs`.

## Gates

Ten registry gates (010-100), seven model and limit gates (110-170), the coverage gate
`180_coverage_complete` and `190_refusal_kind_class_contract`. Gate 180 is ledger-conditional: op
and module rows are required only when the graph declares a `gac:CapabilityCoverage` ledger; rows
are GENERATED with artifact or UNSUPPORTED(generator-capability) with reason and note. Gate 190:
every `refusal_kinds` vocabulary entry needs a `gac:RefusalKindClass` (`gac:refusalKindName`
equal to its value, non-empty `gac:errorClass`). Gate 160 scopes: `abi duckdb hooks law n3 plan
shacl wasm`; units: `bytes count steps firings rounds quads secs`. Gates 150 and 170 are inert
unless the graph declares a `gac:Model` or `gac:limitCount`. UNSUPPORTED(generator-capability):
signature verification, lease authorize, plan admit, policy validation, hook execution.

## Wiring

1. Vendor the pack into the consumer (`scripts/vendor_marketplace.sh`).
2. Import the registry RDF into the consumer `ontology.ttl` between the
   `BEGIN GENERATED-REGISTRY` and `END GENERATED-REGISTRY` markers, and add `gac:OpBinding`
   individuals.
3. List the pack under `[packs]` in the consumer `ggen.toml` and run `ggen sync`.

## Evidence boundary

Marketplace admission and ggen qualification (render plus gates) only. Semantic success is
PARTIAL_ALIVE at most; no execution authority is granted.

## See Also

- `CHANGELOG.md`
- `/Users/sac/ggen-marketplace/docs/reference/graphlaw-ash-capability-pack.md`
