# Selfhost court contract

Standing: UNVERIFIED

Projected by ggen from `ggen-selfhost-court-pack/ontology.ttl`. Do not hand-edit.

## Law

Two ProjectionRuns under two distinct GeneratorIdentity (distinct IRI and distinct binary digest)
over identical ontologyDigest and packDigest must produce identical outputDigest values.

## Court

- Base command (every identity's sync args must start with it): `sync run`
- Digest algorithm: `sha256`

## Generator identities

Each identity runs with its own sync args. The `--skip-ea-admission` flag (FM-LAW-015 admission)
exists only in ggen 26.11.x; 26.9.x binaries refuse it, so they run plain `sync run`.

| id | ISA | version | binary path env | exact argv (after binary) |
|---|---|---|---|---|
| candidate | aarch64-apple-darwin | 26.11.5 | `GGEN_BIN_CANDIDATE` | `sync run --skip-ea-admission` |
| stage0 | aarch64-apple-darwin | 26.9.28 | `GGEN_BIN_STAGE0` | `sync run` |

Two versions' outputs are comparable only to the extent the court measures: equal output digests
under identical ontology and pack digests. Divergence is a valid FAIL result (exit 1), not an error.
The receipt records the exact argv of each run at `runs[].argv`.

## Orchestrator

`orchestrator/selfhost_court.py --project DIR --receipt OUT.json` exits 0 (equal), 1 (diverge) or
2 (REFUSED). The receipt carries `sha` (git HEAD of the project), `gate_command` and `exit_code`.
