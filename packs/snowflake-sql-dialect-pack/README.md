# snowflake-sql-dialect-pack

Standing of every Snowflake SQL construct against the fmam `0x0201` `DataDuckdbQuery` gate
(`/Users/sac/fmam/crates/fmam-core/src/bank_02_data.rs`: sqlparser `DuckDbDialect` parse, AST
allowlist walk, `frozen-duckdb 2.0.2` execution).

- `SUPPORTED`: gate walker admits it and DuckDB has an exact equivalent; evidence cites gate lines
  or an in-tree test.
- `REWRITE`: refused or non-DuckDB as written; a named rule gives an admitted form.
- `UNSUPPORTED`: typed refusal with a reason.

Evidence tag `CODE-READ` means the gate source was read, not executed. Snowflake-specific syntax
can also fail at the DuckDbDialect parse step (`unparsable SQL refused`), which is a typed
refusal too. Execution of each construct through `0x0201` is UNVERIFIED until the coordinator
runs a real-binary probe.

Outputs (ggen sync): `dialect/snowflake_dialect_table.json`, `docs/REWRITE_RULES.md`.

Gates (violation polarity, any row refuses): 010 standing present, 020 SUPPORTED evidence,
030 UNSUPPORTED reason, 040 REWRITE rule, 050 no private namespace.

## See Also

- `langsec-cartridge-pack` (sibling shape)
