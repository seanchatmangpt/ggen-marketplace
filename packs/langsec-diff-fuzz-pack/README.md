# langsec-diff-fuzz-pack

Five-way differential JSON parser harness as RDF. Parsers: V8 `JSON.parse`, Python
`json.loads`, Go `encoding/json`, Rust `serde_json`, and the B=1 StrictJsonMap airlock
(`langsec-json-airlock`). Standing: UNVERIFIED until the coordinator runs the commands below.

## Coordinator commands

From `/Users/sac/ggen-marketplace/packs/langsec-diff-fuzz-pack`:

```bash
ggen sync run --skip-ea-admission
for g in 000_forbid_private_namespaces 010_mutation_has_seed 020_parser_has_driver; do
  python3 runners/semantic_runner.py --gate gates/$g.rq \
    --witness witnesses/pass/$g.ttl --expectation pass
  python3 runners/semantic_runner.py --gate gates/$g.rq \
    --witness witnesses/fail/$g.ttl --expectation fail
done
CARGO_TARGET_DIR=/tmp/omnibus-g14-target python3 drivers/diff_orchestrator.py --flips 8
python3 drivers/emit_regression_vectors.py
```

## Outputs (ordinary paths)

`drivers/diff_node.mjs`, `drivers/diff_python.py`, `drivers/go/main.go`,
`drivers/rust/{Cargo.toml,src/main.rs}`, `drivers/diff_orchestrator.py`,
`drivers/emit_regression_vectors.py`, `corpus/seeds.ndjson`, then `disagreements.ndjson` and
`vectors/*.aod` at run time.

## See Also

`langsec-cartridge-pack` (layout source), `/Users/sac/langsec-moved-from-fmam/crates/langsec-json-airlock`
