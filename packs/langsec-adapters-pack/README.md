# langsec-adapters-pack

Langsec airlock adapter surface as RDF. `ontology.ttl` is the single limit table; the rust json
airlock, TOML airlock and the zod, pydantic, prisma and openapi adapters are projections of it.

## Projections

| Template | Output |
|---|---|
| `templates/rust/limits.rs.tera` | `src/limits.rs` |
| `templates/rust/toml_limits.rs.tera` | `src/toml_limits.rs` |
| `templates/js/limits.mjs.tera` | `adapters/zod/limits.mjs` |
| `templates/py/limits.py.tera` | `adapters/pydantic/limits.py` |
| `templates/data/airlock_vectors.json.tera` | `vectors/airlock_vectors.json` |

Each adapter output reads that adapter's own `lsa:Binding` rows, so a diverging binding changes
the emitted file and trips `gates/010_limits_identical.rq`.

## Gates

| Gate | Refuses |
|---|---|
| `010_limits_identical` | a binding differing from its limit; unbound scanner limit |
| `020_forbidden_keys` | a scanner missing `__proto__` / `constructor` / `prototype`; no falsifier |
| `030_limit_falsifier` | a scanner limit without an accept and a refuse vector |
| `040_size_before_use` | first wasm call or decode at or before the size/empty check |
| `050_toml_safepath` | a missing SafeRelPath refusal or TOML byte cap |
| `060_scanner_parity` | a scanner missing a parity refusal reason |
| `070_vectors_resolve` | a vector with no target, id or accept/refuse expectation |

Run the witness court with `gate-court.toml` (`runners/semantic_runner.py`, needs rdflib and
pyshacl).

## Registered divergences

The rust scanner counts depth from 1 (TS/py from 0), counts string length in UTF-8 bytes, refuses
`\u0000` and canonicalizes `-0`. Depth vectors bracket the boundary for that reason: `V-DEPTH-AT`
(31 nested objects, all scanners accept), `V-DEPTH-RUST-ONLY-OVER` (32; rust refuses, TS/py
accept) and `V-DEPTH-OVER` (33; all refuse). A Rust scalar leaf is at depth N+1 (count from 1),
a TS/py scalar leaf at depth N (count from 0). Hand-built reference copies: `/Users/sac/langsec-moved-from-fmam/`.

## See Also

`packs/langsec-cartridge-pack`
