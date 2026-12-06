"""Chicago tests for the synced scripts/isa_matrix_runner.sh.

The real script runs under `sh` in a subprocess. Probe collaborators are real small shell
executables: a fake FMAM_ROOT/scripts/cargo_serial.sh (x86_64 / aarch64 probes) and fake
qemu binaries on PATH. The shipped script has riscv64/cheri BLOCKED, so exit 0 and 1 are
reached through a copy with BLOCKED promoted to ALIVE (text substitution on a temp copy).
"""
import os
import stat
import subprocess
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parent.parent
SCRIPT = PACK / "scripts" / "isa_matrix_runner.sh"
SYNC_CMD = "ggen sync run  (from packs/surety-isa-matrix-pack)"


@pytest.fixture(scope="module")
def script_text():
    if not SCRIPT.is_file():
        pytest.fail(f"{SCRIPT} absent; produce it with: {SYNC_CMD}")
    return SCRIPT.read_text()


def _exe(path: Path, body: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _world(tmp_path, fail=(), qemu_rc=0):
    """Fake FMAM_ROOT whose cargo_serial.sh fails for targets named in `fail`."""
    root = tmp_path / "fmam"
    checks = "\n".join(
        f'case "$*" in *{t}-apple-darwin*) exit 1;; esac' for t in fail
    )
    _exe(root / "scripts" / "cargo_serial.sh", checks + "\nexit 0\n")
    bindir = tmp_path / "bin"
    _exe(bindir / "qemu-system-riscv64", f"exit {qemu_rc}\n")
    _exe(bindir / "qemu-system-riscv64cheri", f"exit {qemu_rc}\n")
    env = {
        "PATH": f"{bindir}:/usr/bin:/bin",
        "FMAM_ROOT": str(root),
        "HOME": str(tmp_path),
    }
    return env


def _run(script: Path, env):
    return subprocess.run(
        ["sh", str(script)], env=env, capture_output=True, text=True, timeout=60
    )


def _promoted(tmp_path, text):
    p = tmp_path / "promoted_runner.sh"
    p.write_text(text.replace("'BLOCKED'", "'ALIVE'"))
    return p


def test_sh_syntax(script_text):
    r = subprocess.run(["sh", "-n", str(SCRIPT)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_header_documents_exit_codes(script_text):
    assert "0 all passed; 1 probe failure(s) only; 3 REFUSED only; 4 both" in script_text


def test_blocked_only_exits_3_and_refuses(tmp_path, script_text):
    r = _run(SCRIPT, _world(tmp_path))
    assert r.returncode == 3, r.stdout + r.stderr
    assert "REFUSED: isa=riscv64 standing=BLOCKED" in r.stdout
    assert "REFUSED: isa=cheri-riscv64 standing=BLOCKED" in r.stdout
    assert "OBSERVED_PASS: isa=x86_64" in r.stdout
    assert "OBSERVED_PASS: isa=aarch64" in r.stdout
    assert "OBSERVED_PASS: all ISA probes passed" not in r.stdout


def test_blocked_plus_probe_failure_exits_4(tmp_path, script_text):
    r = _run(SCRIPT, _world(tmp_path, fail=("x86_64",)))
    assert r.returncode == 4, r.stdout + r.stderr
    assert "FAIL: isa=x86_64 probe_rc=1" in r.stdout
    assert "OBSERVED_PASS: isa=aarch64" in r.stdout
    assert "REFUSED: isa=riscv64" in r.stdout


def test_blocked_never_passes_even_if_qemu_present(tmp_path, script_text):
    env = _world(tmp_path)
    env["ISA_RISCV64_KERNEL"] = "/dev/null"
    env["ISA_CHERI_KERNEL"] = "/dev/null"
    r = _run(SCRIPT, env)
    assert r.returncode == 3
    assert "OBSERVED_PASS: isa=riscv64" not in r.stdout
    assert "OBSERVED_PASS: isa=cheri-riscv64" not in r.stdout


def test_promoted_all_pass_exits_0(tmp_path, script_text):
    env = _world(tmp_path)
    env["ISA_RISCV64_KERNEL"] = "/dev/null"
    env["ISA_CHERI_KERNEL"] = "/dev/null"
    r = _run(_promoted(tmp_path, script_text), env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OBSERVED_PASS: all ISA probes passed" in r.stdout
    assert "REFUSED" not in r.stdout


def test_promoted_probe_failure_only_exits_1(tmp_path, script_text):
    env = _world(tmp_path, fail=("aarch64",))
    env["ISA_RISCV64_KERNEL"] = "/dev/null"
    env["ISA_CHERI_KERNEL"] = "/dev/null"
    r = _run(_promoted(tmp_path, script_text), env)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "FAIL: isa=aarch64" in r.stdout
    assert "REFUSED" not in r.stdout


def test_promoted_unset_riscv_kernel_aborts_probe(tmp_path, script_text):
    env = _world(tmp_path)
    env["ISA_CHERI_KERNEL"] = "/dev/null"
    env.pop("ISA_RISCV64_KERNEL", None)
    r = _run(_promoted(tmp_path, script_text), env)
    assert "ISA_RISCV64_KERNEL unset" in r.stderr
    assert "FAIL: isa=riscv64" in r.stdout
    assert "OBSERVED_PASS: isa=riscv64" not in r.stdout
    assert r.returncode == 1
