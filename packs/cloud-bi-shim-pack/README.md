# cloud-bi-shim-pack

Standing: UNVERIFIED

`project` profile pack (published=false; ordinary pack-relative paths, no `generated/` dir).
Source of truth for a wire-compatible shim surface table over Snowflake SQL API v2, Azure Blob,
Power BI dataset executeQueries and Entra/Okta token endpoints.

## Identity

- Semantic source: `ontology.ttl` (namespace `https://fmam.dev/ns/cloud-bi-shim#`).
- Classes: `Endpoint` (method, path template, auth scheme, egress-fee flag, single shim target),
  `ShimTarget` (fmam_sql op 0x0201 DataDuckdbQuery, smalt_raid, local_token_mint).
- Azure Blob rows mirror `/Users/sac/arcus/internal/sim4cloud/azure.go` (`routeSource`
  `emulator:azure.go`); the other families are `spec-only` (no in-tree emulator route).
  `local_token_mint` is an authored extension with no fmam op assigned.
- Gates (violation polarity, any row refuses, each with an anti-vacuity branch except 000):
  `000_forbid_private_namespaces` (copied from mobile-ui-layout-pack),
  `010_endpoint_single_target`, `020_endpoint_has_auth`, `030_egress_flag_and_ids`,
  `040_target_kind_and_op`. Witnesses share the gate stem under `witnesses/pass|fail`. Gate 000
  runs on witness graphs; the pack ontology itself uses the `cbs:` namespace.
- Templates: `templates/data/route_table.json.tera` to `data/route_table.json`;
  `templates/docs/DISPATCH_TABLE.md.tera` to `docs/DISPATCH_TABLE.md`.
- Court runner: `runners/semantic_runner.py` copied from `langsec-cartridge-pack`.

## Evidence boundary

Marketplace admission and ggen manufacture only. No execution authority; no emulator route is
claimed to exist beyond `emulator:` rows.
