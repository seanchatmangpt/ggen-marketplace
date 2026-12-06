# langsec-mcp-pack

Agentic security gateway contract for the fmam MCP tool surface, as RDF.
Standing: UNVERIFIED (authored without a shell; the coordinator's gates are the court).

## What the ontology fixes

- Every MCP tool (108: 26 hand-written, 82 Aleph) has exactly one verb in
  `{SELECT, CONSTRUCT, DO}`; the three verb classes are distinct and strictly ordered.
- Note: `fmam_speculate` has no `lmp:opCode`, so gate 070 does not reach it; its verb ceiling
  is enforced only by gates 010/020 (one verb per tool, DO requires seat approval).
- Tools sharing an `lmp:opCode` carry the max verb ceiling across them (gate 070,
  `OP_VERB_BELOW_SHARED_MAX`): a SELECT alias of a DO op is a verb-laundering path and is refused.
- Every DO tool requires Seat AS-01 passkey approval, bound to the canonical call.
  The canonical form is `canonicalJson({id, name, arguments})` (sorted keys), so the approval is
  bound to the call id. Evidence that is missing or `null` refuses; the verifier must return
  exactly `true`.
- The `tools/call` request is JSON-RPC 2.0 with required `jsonrpc`, `id`, `method`, `params`,
  `params.name`.
- StrictJson airlock rules: duplicate keys, big integers (> 2^53-1), depth cap (32), size cap
  (1,048,576 bytes).
- Refusal precedence (JS airlock and Python gate agree): size/encoding (SJ-04), JSON syntax
  (CALL-SHAPE), then depth (SJ-03), big integer (SJ-02), escaped lone surrogate (CALL-SHAPE),
  duplicate key (SJ-01). A `null` `params._meta` is refused (CALL-SHAPE); non-integer-valued
  numbers in the canonical call are refused for every verb (CALL-SHAPE); Node < 20 (no
  `String.prototype.isWellFormed`) falls back to a manual lone-surrogate scan. Detail:
  `docs/airlock-error-precedence.md`.
- Framework targets, each with an adapter: MCP server, LangGraph, n8n, CrewAI.

## Manufactured files (ordinary paths, written by `ggen sync run`)

| output | template |
|---|---|
| `src/mcp_airlock.mjs` | `templates/js/mcp_airlock.mjs.tera` |
| `policy/mcp_verbs.json` | `templates/data/mcp_verbs.json.tera` |
| `adapters/langsec_mcp_gate.py` | `templates/py/langsec_mcp_gate.py.tera` |
| `adapters/langgraph_adapter.py` | `templates/py/langgraph_adapter.py.tera` |
| `adapters/crewai_adapter.py` | `templates/py/crewai_adapter.py.tera` |
| `adapters/mcp_server.ts` | `templates/ts/mcp_server.ts.tera` |
| `adapters/n8n_node.ts` | `templates/ts/n8n_node.ts.tera` |

## Gates

`gates/*.rq` are violation-polarity SELECTs; any row refuses. Each has a pass and a fail witness
under `witnesses/` with the same stem, run by `gate-court.toml`.

## Authority

Marketplace admission and ggen manufacture only. The generated airlock and adapters never
approve a DO call by themselves: a seat verifier must be supplied and must return exactly true.

## See Also

`../langsec-cartridge-pack/README.md`
