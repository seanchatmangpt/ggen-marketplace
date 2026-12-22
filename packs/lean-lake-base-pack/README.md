# lean-lake-base-pack (26.12.21)

Generic Lean 4 (`v4.37.1`) base pack for `ggen`. Zero domain names.

**ggen renders; Lean admits.** All rendered Lean and Lake files are candidates until verified by `lake build`.

## Invariants

- Prefix: `lb: <urn:oid:1.3.6.1.4.1.0.20.20261221.2#>`
- IRIs: `urn:oid:` / `urn:` only (`DCAT = false`, zero private HTTP IRIs)
- Crypto: `blake3_forbidden = true`
- Standard Lean axioms only: `[propext, Classical.choice, Quot.sound]`

## Ontology (`ontology.ttl`)

| Class | Properties (`xsd:string`) |
| --- | --- |
| `lb:Project` | `lb:packageName`, `lb:packageVersion`, `lb:libName`, `lb:leanToolchain` |
| `lb:Module` | `lb:moduleName` |
| `lb:AuditedDecl` | `lb:declName` |

## Templates

| Template | Rendered Path | Purpose |
| --- | --- | --- |
| `templates/lean-toolchain.tmpl` | `lean-toolchain` | Pinned Lean toolchain |
| `templates/lakefile.toml.tmpl` | `lakefile.toml` | Lake package and `[[lean_lib]]` target |
| `templates/barrel.lean.tmpl` | `Barrel.lean` | Sorted `import` list from `lb:Module` |
| `templates/audit_header.lean.tmpl` | `Audit.lean` | `#guard_msgs in #print axioms` for `lb:AuditedDecl` |
| `templates/lean_ci.yml.tmpl` | `.github/workflows/lean_action_ci.yml` | GitHub Actions build workflow |

## Canonical `ggen.toml`

No `project.version`, no unknown keys.

```toml
[project]
name = "<name>"

[ontology]
source = "ontology/project.ttl"

[ontology.prefixes]
owl = "http://www.w3.org/2002/07/owl#"
rdf = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
rdfs = "http://www.w3.org/2000/01/rdf-schema#"
xsd = "http://www.w3.org/2001/XMLSchema#"

[packs]
lean-lake-base-pack = { path = "/Users/sac/ggen-marketplace/packs/lean-lake-base-pack" }

[templates]
dir = "templates"
```

## Shared Core Library (chatman-lean-core)

Projects generated with this pack can depend on the shared, domain-free Lean 4 core library at `/Users/sac/chatman-lean-core` by adding a local path dependency in `lakefile.toml`:

```toml
[[require]]
name = "ChatmanCore"
path = "/Users/sac/chatman-lean-core"
```

Keep `ChatmanCore` free of domain names, `sorry`, `admit`, custom `axiom`, and `unsafe`.
