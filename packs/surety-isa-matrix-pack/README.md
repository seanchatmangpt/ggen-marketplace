# surety-isa-matrix-pack

Standing: UNVERIFIED

Software-simulated 4-ISA surety matrix (x86_64, aarch64, riscv64, CHERI-RISC-V via QEMU) as RDF.
Hardware HIL is BLOCKED and out of scope. Sibling shape of `langsec-cartridge-pack`.

## Contents

- `ontology.ttl` - IsaTarget, Probe, Result; standing from ALIVE | UNKNOWN | BLOCKED | UNSUPPORTED.
- `gates/` - five violation-polarity gates, each with pass and fail witnesses (court: `gate-court.toml`).
- `templates/docs/ISA_MATRIX.md.tera` - matrix markdown.
- `templates/scripts/isa_matrix_runner.sh.tera` - runner skeleton; typed `REFUSED` (exit 3) for any
  ISA without a runtime.

## See Also

- `/Users/sac/fmam/crates/fmam-surety/src`
