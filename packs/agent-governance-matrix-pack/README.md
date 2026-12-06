# agent-governance-matrix-pack

AI-agent governance control matrix as RDF: 8 frameworks x 4 controls, one coverage cell each, with
a closed standing vocabulary (ALIVE | UNVERIFIED | UNSUPPORTED). ALIVE requires an Evidence IRI
(file: IRI naming a runnable local artifact). Seeded ALIVE cells are the two MCP-server cells (airlock strict-parse, audit receipt)
backed by `/Users/sac/fmam/wrappers/mcp/fmam_mcp.mjs`; every other cell is UNVERIFIED.

## Layout

- `ontology.ttl` — frameworks, controls, cells.
- `templates/docs/AGENT_GOVERNANCE_MATRIX.md.tera` — coverage matrix markdown.
- `templates/data/agent_governance_matrix.json.tera` — coverage JSON.
- `gates/` — 010 alive-requires-evidence, 020 matrix-complete, 030 standing-vocabulary,
  040 no-private-namespace; `witnesses/{pass,fail}/` carry one case per gate stem.
- `gate-court.toml`, `runners/semantic_runner.py` — witness court.

Marketplace admission and ggen manufacture only; no execution authority.

## See Also

- `../langsec-cartridge-pack`
