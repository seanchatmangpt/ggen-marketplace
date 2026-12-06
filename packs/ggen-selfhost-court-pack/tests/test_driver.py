"""Chicago tests for orchestrator/selfhost_court.py.

Generator identities are real executable shell scripts (not mocks) that accept `sync run [flags]`
and `--version`. The driver runs as a real subprocess against a real git repo in tmp.
Assertions are on exit code, stderr/stdout and the receipt file written to disk.
"""
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parent.parent
DRIVER = PACK / "orchestrator" / "selfhost_court.py"
ENV_CANDIDATE = "GGEN_BIN_CANDIDATE"
ENV_STAGE0 = "GGEN_BIN_STAGE0"

if shutil.which("git") is None or shutil.which("sh") is None:
    pytest.skip("git and sh are required for the real driver court", allow_module_level=True)
if not DRIVER.is_file():
    pytest.skip("orchestrator/selfhost_court.py missing (not synced): " + str(DRIVER), allow_module_level=True)


CAND_V = "26.11.5"  # declared version of the candidate identity in the driver's IDENTITIES
STAGE0_V = "26.9.28"  # declared version of the stage0 identity
BOTH_V = CAND_V + " " + STAGE0_V  # satisfies both declared versions (same-binary / same-version cases)


def make_generator(path, label, payload, version=CAND_V, extra=""):
    """Write a real executable generator. `label` only perturbs the binary bytes (distinct digest)."""
    script = (
        "#!/bin/sh\n"
        "# identity: " + label + "\n"
        'if [ "$1" = "--version" ]; then echo "ggen ' + version + '"; exit 0; fi\n'
        'if [ "$1" = "sync" ] && [ "$2" = "run" ]; then\n'
        "  mkdir -p out\n"
        + ("  " + extra + "\n" if extra else "")
        + "  " + payload + " > out/result.txt\n"
        "  exit 0\n"
        "fi\n"
        "echo unknown-args >&2; exit 64\n"
    )
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


@pytest.fixture
def project(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "ggen.toml").write_text('[project]\nname = "t"\n', encoding="utf-8")
    (proj / "onto.ttl").write_text("<urn:a> <urn:b> <urn:c> .\n", encoding="utf-8")
    git = ["git", "-c", "user.email=t@example.invalid", "-c", "user.name=t", "-C", str(proj)]
    subprocess.run(git + ["init", "-q"], check=True)
    subprocess.run(git + ["add", "."], check=True)
    subprocess.run(git + ["commit", "-q", "-m", "init"], check=True)
    return proj


def run_driver(project, tmp_path, env_extra, driver=DRIVER):
    receipt = tmp_path / "receipt.json"
    env = {k: v for k, v in os.environ.items() if k not in (ENV_CANDIDATE, ENV_STAGE0)}
    env.update(env_extra)
    proc = subprocess.run(
        [sys.executable, str(driver), "--project", str(project), "--receipt", str(receipt), "--timeout", "30"],
        capture_output=True, text=True, env=env,
    )
    data = json.loads(receipt.read_text()) if receipt.is_file() else None
    return proc, data


def test_unset_env_var_refused(project, tmp_path):
    cand = make_generator(tmp_path / "cand.sh", "c", "echo same", version=CAND_V)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(cand)})
    assert proc.returncode == 2
    assert "REFUSED" in proc.stderr and ENV_STAGE0 in proc.stderr
    assert receipt["verdict"] == "REFUSED"


def test_both_unset_refused(project, tmp_path):
    proc, receipt = run_driver(project, tmp_path, {})
    assert proc.returncode == 2
    assert "REFUSED" in proc.stderr
    assert receipt["verdict"] == "REFUSED"


def test_nonexistent_binary_refused(project, tmp_path):
    cand = make_generator(tmp_path / "cand.sh", "c", "echo same", version=CAND_V)
    proc, _ = run_driver(project, tmp_path, {ENV_CANDIDATE: str(cand), ENV_STAGE0: str(tmp_path / "nope")})
    assert proc.returncode == 2
    assert "not found" in proc.stderr


def test_same_binary_both_slots_refused(project, tmp_path):
    gen = make_generator(tmp_path / "g.sh", "g", "echo same", version=BOTH_V)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(gen), ENV_STAGE0: str(gen)})
    assert proc.returncode == 2
    assert "SAME_GENERATOR_DIGEST" in proc.stderr
    assert receipt["verdict"] == "REFUSED"


def test_copied_identical_bytes_refused(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "same-label", "echo same", version=BOTH_V)
    b = tmp_path / "b.sh"
    shutil.copy2(a, b)
    proc, _ = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 2
    assert "SAME_GENERATOR_DIGEST" in proc.stderr


def test_different_binaries_different_output_diverge(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo alpha", version=CAND_V)
    b = make_generator(tmp_path / "b.sh", "b", "echo beta", version=STAGE0_V)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 1
    assert receipt["verdict"] == "diverge"
    assert receipt["exit_code"] == 1
    digests = {r["output_digest"] for r in receipt["runs"]}
    assert len(digests) == 2


def test_different_binaries_identical_output_agree(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version=STAGE0_V)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 0, proc.stderr
    assert {r["identity"]: r["reported_version"] for r in receipt["runs"]} == {
        "candidate": "ggen " + CAND_V,
        "stage0": "ggen " + STAGE0_V,
    }
    assert all(r["blake3_status"] in ("available", "unavailable") for r in receipt["runs"])
    assert receipt["runs"][0]["self_nondeterministic"] is False
    assert receipt["verdict"] == "equal"
    assert len({r["output_digest"] for r in receipt["runs"]}) == 1
    assert len({r["generator_digest"] for r in receipt["runs"]}) == 2
    argvs = {r["identity"]: r["argv"][1:] for r in receipt["runs"]}
    assert argvs["candidate"] == ["sync", "run", "--skip-ea-admission"]
    assert argvs["stage0"] == ["sync", "run"]


def test_fewer_than_two_identities_refused(project, tmp_path):
    src = DRIVER.read_text(encoding="utf-8")
    start = src.index("IDENTITIES = [")
    end = src.index("]\nSDC")
    one = (
        'IDENTITIES = [\n    {"id": "only", "isa": "x", "version": "1", '
        '"binary_env": "GGEN_BIN_CANDIDATE", "sync_args": "sync run"}\n'
    ).replace('"version": "1"', '"version": "' + CAND_V + '"')
    mutated = tmp_path / "selfhost_court_one.py"
    mutated.write_text(src[:start] + one + src[end:], encoding="utf-8")
    gen = make_generator(tmp_path / "g.sh", "g", "echo same", version=CAND_V)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(gen)}, driver=mutated)
    assert proc.returncode == 2
    assert "fewer than two" in proc.stderr
    assert receipt["verdict"] == "REFUSED"


def test_generator_failure_refused(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = tmp_path / "b.sh"
    b.write_text(
        '#!/bin/sh\nif [ "$1" = "--version" ]; then echo "ggen ' + STAGE0_V + '"; exit 0; fi\nexit 3\n',
        encoding="utf-8",
    )
    b.chmod(0o755)
    proc, _ = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 2
    assert "exited 3" in proc.stderr


def test_input_mutation_refused(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = tmp_path / "b.sh"
    b.write_text(
        '#!/bin/sh\nif [ "$1" = "--version" ]; then echo "ggen ' + STAGE0_V + '"; exit 0; fi\n'
        "echo '<urn:x> <urn:y> <urn:z> .' >> onto.ttl\n",
        encoding="utf-8",
    )
    b.chmod(0o755)
    proc, _ = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 2
    assert "REFUSED_INPUT_MUTATED" in proc.stderr


def test_declared_version_mismatch_refused(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version="9.9.9")
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version="8.8.8")
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 2
    assert "REFUSED_VERSION_MISMATCH" in proc.stderr
    assert receipt["verdict"] == "REFUSED"


def test_stage0_version_mismatch_refused(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version="8.8.8")
    proc, _ = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 2
    assert "REFUSED_VERSION_MISMATCH" in proc.stderr and "stage0" in proc.stderr


def test_nondeterministic_generator_refused(project, tmp_path):
    # The driver runs every identity twice; /dev/urandom differs on every run (no clock dependence).
    rnd = "od -An -N16 -tx1 /dev/urandom"
    a = make_generator(tmp_path / "a.sh", "a", rnd, version=CAND_V)
    b = make_generator(tmp_path / "b.sh", "b", rnd, version=STAGE0_V)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 2
    assert "REFUSED_NONDETERMINISTIC" in proc.stderr
    assert receipt["verdict"] == "REFUSED"


def test_nondeterministic_stage0_only_refused(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = make_generator(tmp_path / "b.sh", "b", "od -An -N16 -tx1 /dev/urandom", version=STAGE0_V)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 2
    assert "REFUSED_NONDETERMINISTIC" in proc.stderr and "stage0" in proc.stderr
    assert receipt["verdict"] == "REFUSED"


def test_equal_reported_versions_refused(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=BOTH_V)
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version=BOTH_V)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 2
    assert "SAME_REPORTED_VERSION" in proc.stderr
    assert "SAME_GENERATOR_DIGEST" not in proc.stderr
    assert receipt["verdict"] == "REFUSED"


def test_symlink_target_change_detected(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V, extra="ln -s target-a out/link")
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version=STAGE0_V, extra="ln -s target-b out/link")
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 1, proc.stderr
    assert receipt["verdict"] == "diverge"
    assert len({r["output_digest"] for r in receipt["runs"]}) == 2


def mutate_driver(tmp_path, old, new, name="mutated_driver.py"):
    src = DRIVER.read_text(encoding="utf-8")
    assert old in src, "mutation anchor missing: " + old
    target = tmp_path / name
    target.write_text(src.replace(old, new, 1), encoding="utf-8")
    return target


def write_script(path, body):
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(0o755)
    return path


def load_driver_module(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location("selfhost_court_under_test", str(DRIVER))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# (1) non-UTF8 generator output must not crash the driver.
def test_non_utf8_generator_output_success(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V, extra="printf '\\377\\376 bad\\n'; printf '\\377' >&2")
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version=STAGE0_V, extra="printf '\\377\\376 bad\\n'; printf '\\377' >&2")
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 0, proc.stderr
    assert "Traceback" not in proc.stderr
    assert receipt["verdict"] == "equal"


def test_non_utf8_generator_failure_typed_refusal(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = write_script(
        tmp_path / "b.sh",
        'if [ "$1" = "--version" ]; then echo "ggen ' + STAGE0_V + '"; exit 0; fi\n'
        "printf '\\377\\376' ; printf '\\377' >&2; exit 3\n",
    )
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 2
    assert "Traceback" not in proc.stderr
    assert "exited 3" in proc.stderr
    assert receipt["verdict"] == "REFUSED"


def test_non_utf8_version_output_typed_refusal(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = write_script(tmp_path / "b.sh", "printf 'ggen 8.8.8 \\377\\n'; exit 0\n")
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 2
    assert "Traceback" not in proc.stderr
    assert "REFUSED_VERSION_MISMATCH" in proc.stderr
    assert receipt["verdict"] == "REFUSED"


# (2) exactly one sdc:Court row.
@pytest.mark.parametrize("rows, count", [("", 0), ('("sync run", "sha256"), ("sync run", "sha256")', 2)])
def test_court_row_count_not_one_refused(project, tmp_path, rows, count):
    src = DRIVER.read_text(encoding="utf-8")
    start = src.index("COURT_ROWS = [")
    end = src.index("]\n", start)
    mutated = tmp_path / "court_rows.py"
    mutated.write_text(src[:start] + "COURT_ROWS = [" + rows + src[end:], encoding="utf-8")
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version=STAGE0_V)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)}, driver=mutated)
    assert proc.returncode == 2
    assert "exactly one sdc:Court" in proc.stderr and "found " + str(count) in proc.stderr
    assert "NameError" not in proc.stderr and "Traceback" not in proc.stderr
    assert receipt["verdict"] == "REFUSED"


# (3) run_bounded reaps the child and closes pipes when interrupted by a BaseException.
def test_run_bounded_baseexception_reaps_child(tmp_path):
    import signal

    module = load_driver_module(tmp_path)
    pidfile = tmp_path / "child.pid"

    def interrupt(signum, frame):
        raise KeyboardInterrupt()

    previous = signal.signal(signal.SIGALRM, interrupt)
    signal.setitimer(signal.ITIMER_REAL, 0.5)
    try:
        with pytest.raises(KeyboardInterrupt):
            module.run_bounded(["sh", "-c", "echo $$ > " + str(pidfile) + "; exec sleep 30"], None, 60)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
    pid = int(pidfile.read_text().strip())
    # A reaped child leaves no zombie: signal 0 must raise ProcessLookupError.
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_run_bounded_normal_returns_replaced_output(tmp_path):
    module = load_driver_module(tmp_path)
    rc, out, err = module.run_bounded(["sh", "-c", "printf 'a\\377b'; printf '\\377' >&2; exit 4"], None, 30)
    assert rc == 4
    assert out.startswith("a") and out.endswith("b") and "�" in out
    assert "�" in err


# (4) version boundary law.
@pytest.mark.parametrize("reported", ["26.9.28-rc1", "26.9.28+dirty", "1.26.9.28", "v-26.9.28", "26.9.28.1", "26.9.280"])
def test_version_boundary_refused(project, tmp_path, reported):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version=reported)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 2
    assert "REFUSED_VERSION_MISMATCH" in proc.stderr
    assert receipt["verdict"] == "REFUSED"


def test_version_trailing_sentence_period_accepted(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version=STAGE0_V + ".")
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 0, proc.stderr
    assert receipt["verdict"] == "equal"


def test_empty_declared_version_refused(project, tmp_path):
    mutated = mutate_driver(tmp_path, '"version": "' + STAGE0_V + '"', '"version": ""')
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version=STAGE0_V)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)}, driver=mutated)
    assert proc.returncode == 2
    assert "REFUSED_VERSION_MISMATCH" in proc.stderr and "empty version" in proc.stderr
    assert receipt["verdict"] == "REFUSED"


# (5) repeat-run digests are recorded in the receipt.
def test_repeat_digests_recorded(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V)
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version=STAGE0_V)
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 0, proc.stderr
    for run in receipt["runs"]:
        assert run["repeat_output_digest"] == run["output_digest"]
        assert "repeat_output_blake3" in run
        assert run["repeat_output_blake3"] == run["output_blake3"]
        assert run["self_nondeterministic"] is False


def test_symlink_same_target_agrees(project, tmp_path):
    a = make_generator(tmp_path / "a.sh", "a", "echo same", version=CAND_V, extra="ln -s target-a out/link")
    b = make_generator(tmp_path / "b.sh", "b", "echo same", version=STAGE0_V, extra="ln -s target-a out/link")
    proc, receipt = run_driver(project, tmp_path, {ENV_CANDIDATE: str(a), ENV_STAGE0: str(b)})
    assert proc.returncode == 0, proc.stderr
    assert receipt["verdict"] == "equal"
