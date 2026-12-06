# Airlock error precedence

Standing: UNVERIFIED

Reference for which refusal a malformed `tools/call` request receives when several defects are
present. Verified by reading `ontology.ttl` (precedence comment after the StrictJson rules),
`templates/js/mcp_airlock.mjs.tera` (`parseStrict`, `validateToolCall`, `canonicalJson`,
`admitCall`) and `templates/py/langsec_mcp_gate.py.tera` (`strict_parse`, `validate_tool_call`,
`canonical_call_json`, `admit_call`). Nothing here was executed.

All StrictJson and structural refusals carry wire code `0xE502` (`REFUSED_BAD_ENVELOPE`). The
rule id distinguishes them. Seat refusals use `0xE503` (`REFUSED_WITNESS_INVALID`), rule id
`SEAT-AS-01`.

## Order

The JS airlock and the Python gate apply the same order (the templates state it is
parity-tested).

| tier | refusal | rule id | notes |
|---|---|---|---|
| 0a | input type / lone surrogate in raw string input / invalid UTF-8 bytes | CALL-SHAPE | encoding checks precede the size cap |
| 0b | size cap | SJ-04 | over 1,048,576 UTF-8 bytes, refused before parsing |
| 1 | JSON syntax error | CALL-SHAPE | raised immediately; no later tier is consulted |
| 2 | depth > 32 | SJ-03 | first of the post-syntax tiers; stack/recursion exhaustion also maps to SJ-03 |
| 3 | big integer | SJ-02 | magnitude > 2^53-1; also non-finite numbers and integer-valued floats beyond the limit |
| 4 | escaped lone surrogate (`\ud800` without a valid pair) | CALL-SHAPE | in strings and, in Python, keys |
| 5 | duplicate key | SJ-01 | no first-wins, no last-wins |
| 6 | float request id (JS: `id` token with `.`/exponent) | CALL-SHAPE | JS records it after duplicate keys; Python refuses a non-int, non-str id in `validate_tool_call` |

### Two regimes: the bracket-depth pre-scan

Before the recursive parse, both gates run an iterative, string- and escape-aware bracket-depth
pre-scan (`PRESCAN_DEPTH = 256`, a pre-scan bound separate from the depth cap of 32). It makes
tier 1 and tier 2 swap order once bracket depth passes 256:

- Bracket depth <= 256: syntax first. A syntax error (CALL-SHAPE, tier 1) wins over a depth
  violation, so 256 unterminated `[` is CALL-SHAPE.
- Bracket depth > 256: SJ-03 first. The pre-scan refuses SJ-03 before any parse, even when a
  syntax error is also present, so 257 unterminated `[`, or `x` followed by 257 `[`, is SJ-03.
  This also keeps stack exhaustion on unterminated input classified identically in both gates.

A balanced 256-deep document passes the pre-scan and is refused SJ-03 by the depth cap of 32.
Brackets inside string values (including after an escaped quote or backslash) do not count.
Pinned by `tests/test_gate_negative.py` and `tests/mcp_airlock_negative.test.mjs` (`prescan:` cases).

For syntactically valid input the parser records the first violation per tier and raises the
lowest-numbered tier, so a document with both a duplicate key and a depth violation is refused
as SJ-03. After parsing, `validateToolCall` applies structural checks (all CALL-SHAPE), then
policy lookup (unknown tool is CALL-SHAPE), then canonical-form construction, then the seat
control for DO tools.

Ontology-comment form of the same order: SJ-04 size / input encoding, then JSON syntax
(CALL-SHAPE), then SJ-03 depth > SJ-02 big integer > CALL-SHAPE lone-surrogate escape > SJ-01
duplicate key. Exception: bracket depth > 256 is SJ-03 before JSON syntax (pre-scan, above).

## Null `_meta` refusal

`params._meta` is optional, but an explicit `null` is refused as CALL-SHAPE
(`params._meta must be an object`) in both gates. Only an absent `_meta` means "none". JS:
`meta !== undefined && !isPlainObject(meta)`. Python: `"_meta" in params and not isinstance(meta, dict)`.

## Non-integer refusal

`admitCall` / `admit_call` build the canonical call `{id, name, arguments}` for every verb, not
only DO. A non-integer-valued number anywhere in it is refused as CALL-SHAPE
(`canonical call carries a non-integer-valued number`), so an admitted call can always be
relayed and the canonical text is byte-identical across JS and Python (no float formatting
divergence). Integer-valued floats such as `1.0` canonicalize to integers. Object keys whose
code point order differs from UTF-16 order are also refused, for the same cross-runtime reason.

## Node < 20 fallback

`String.prototype.isWellFormed` exists from Node 20. When it is absent, `parseStrict` uses the
manual `hasLoneSurrogate` scan over the raw string, producing the same CALL-SHAPE refusal
(`input contains a lone surrogate`). Behavior is intended to be identical on both paths; the
fallback was not exercised in this authoring pass.

## Gate commands for the coordinator

Not run by the author. See the lane receipt for the exact commands.

## See Also

`../README.md` · `../ontology.ttl`
