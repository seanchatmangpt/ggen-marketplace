# ash-host-projection-pack

Standing: UNVERIFIED

`project` profile pack for Experiment 1: can ggen project the five `:ash_host` Ash domains from
Turtle. Scaffolded by hand in the shape of `langsec-cartridge-pack`; no `ggen sync` or court run
has happened yet.

## Identity

- Semantic source: `ontology.ttl` (namespace `https://fmam.dev/ns/ash-host-projection#`): 5 domains,
  19 resources, 21 capabilities. Provenance only (no equality claim): domains and resources mirror
  `/Users/sac/fmam/packs/ash_host.ttl`; capabilities mirror the `@action_ops` of
  `/Users/sac/fmam/otp/lib/fmam_otp/ash_host.ex`. `WebProofAssertion` is in `ash_host.ex` and in the
  Boundary `hasPart` list of `ash_host.ttl` but has no NodeShape there.
- Capability key: `ahx:flag` (the Ash action name). Opcodes repeat across resources in the reference
  (for example `0x0001`), so uniqueness is on the flag, not the opcode.
- Gates (violation polarity, any row is a refusal, each with an anti-vacuity branch):
  `010_five_domains`, `020_capability_one_resource`, `030_no_authorize_false`, `040_flags_unique`.
  Witnesses under `witnesses/pass` and `witnesses/fail` share the gate's exact stem.
- `030_no_authorize_false` also scans `templates/**/*.tera` for authorization-bypass literals on
  expected-pass runs (`runners/semantic_runner.py` local delta 3); the RDF gate covers the ontology.
- Templates, one output file each at ordinary paths (no `generated/` directory):
  `templates/elixir/{capability,wasm,model_context,neural,boundary}.ex.tera` to
  `lib/ash_host_projection/<domain>.ex`. Each file holds the domain module and its resource
  skeletons under the `AshHostProjection.*` prefix so they cannot collide with the hand-written
  `AshHost.*` modules. Resource authorizer is `AshHost.PolicyAuthorizer`, the domain uses
  `AshHost.DomainExtension`; both are defined in `ash_host.ex`, not here.
- Skeleton actions refuse `0xE507` (`:projection_skeleton_not_implemented`); they never return ok.

## Scope

Projected: module names, domain registration, `@action_ops` maps, `action_op/1`, `action_ops/0`,
code interfaces (`define`), authorization posture. Not projected: action arguments and run bodies
(these remain hand-written in `ash_host.ex`; that gap is the experiment's finding to measure).

## Evidence boundary

Marketplace admission and ggen manufacture only. No execution authority.
