#!/usr/bin/env python3
"""Diverse-double-compiling court orchestrator (projected by ggen-selfhost-court-pack).

Copies a ggen project into a scratch dir once per GeneratorIdentity, runs the court command under
each identity, hashes the post-sync trees and compares. Emits a JSON receipt (sha == git HEAD of the
project repo) and a Turtle fact file that the pack gates 010/020/030 accept.

Each identity runs with its own syncArgs (the --skip-ea-admission flag exists only in ggen 26.11.x);
the exact argv per run is recorded in the receipt (runs[].argv). Divergence between generator
versions is a valid FAIL result (exit 1), not an error.

Exit codes: 0 outputs identical, 1 outputs diverge, 2 REFUSED (missing prerequisite, run failure).
The scratch tree excludes .git and .ggen-v2 (timestamped receipts) from every digest.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "ggen-selfhost-court/receipt/1"
EXCLUDED_DIRS = (".git", ".ggen-v2", ".ggen")
COURT_COMMAND = "sync run"
COURT_ALGORITHM = "sha256"

IDENTITIES = [
    {"id": "candidate", "isa": "aarch64-apple-darwin", "version": "26.11.5", "binary_env": "GGEN_BIN_CANDIDATE", "sync_args": "sync run --skip-ea-admission"},

    {"id": "stage0", "isa": "aarch64-apple-darwin", "version": "26.9.28", "binary_env": "GGEN_BIN_STAGE0", "sync_args": "sync run"}

]
SDC = "https://fmam.dev/ns/selfhost-court#"


REFUSAL_CONTEXT = {"receipt": None, "sha": "UNKNOWN", "gate_command": " ".join(sys.argv)}


def refuse(message):
    sys.stderr.write("REFUSED: " + message + "\n")
    target = REFUSAL_CONTEXT.get("receipt")
    if target:
        minimal = {
            "schema": SCHEMA,
            "verdict": "REFUSED",
            "exit_code": 2,
            "reason": message,
            "sha": REFUSAL_CONTEXT.get("sha", "UNKNOWN"),
            "gate_command": REFUSAL_CONTEXT.get("gate_command", ""),
        }
        try:
            Path(target).write_text(json.dumps(minimal, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        except OSError as error:
            sys.stderr.write("REFUSED: could not write refusal receipt: " + str(error) + "\n")
    raise SystemExit(2)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def blake3_file(path):
    try:
        import blake3
    except ImportError:
        return None
    digest = blake3.blake3()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def walk_files(root, select):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        kept = []
        for d in sorted(dirnames):
            if d in EXCLUDED_DIRS:
                continue
            full_dir = Path(dirpath) / d
            if full_dir.is_symlink():
                # os.walk does not descend symlinked dirs; hash them as link entries.
                rel_dir = full_dir.relative_to(root).as_posix()
                if select(rel_dir):
                    found.append((rel_dir, full_dir))
            else:
                kept.append(d)
        dirnames[:] = kept
        for name in sorted(filenames):
            full = Path(dirpath) / name
            rel = full.relative_to(root).as_posix()
            if select(rel) and (full.is_symlink() or full.is_file()):
                found.append((rel, full))
    return sorted(found)


def tree_digest(root, select, hasher):
    outer = hashlib.sha256()
    for rel, full in walk_files(root, select):
        if full.is_symlink():
            # Hash the link target text, never the pointee (dangling/escaping links are content).
            value = hashlib.sha256(b"symlink\0" + os.fsencode(os.readlink(full))).hexdigest()
        else:
            value = hasher(full)
        if value is None:
            return None
        outer.update(rel.encode("utf-8", "surrogateescape") + b"\0" + value.encode("ascii") + b"\n")
    return outer.hexdigest()


def blake3_available():
    try:
        import blake3  # noqa: F401
    except ImportError:
        return False
    return True


def ttl_escape(value):
    text = str(value)
    text = text.replace("\\", "\\\\").replace('"', '\\"')
    return text.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


def run_bounded(argv, cwd, timeout):
    """Run argv in its own session; on timeout kill the whole process group. Returns (rc, out, err) or None."""
    proc = subprocess.Popen(
        argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True
    )
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        return None
    except BaseException:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        raise
    return proc.returncode, out, err


def select_ontology(rel):
    return rel.endswith(".ttl")


def select_pack(rel):
    return rel in ("ggen.toml", "pack.toml") or rel.startswith("templates/")


def select_all(rel):
    return True


def git_head(repo):
    proc = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True)
    if proc.returncode != 0:
        refuse("git rev-parse HEAD failed in " + str(repo) + ": " + proc.stderr.strip())
    head = proc.stdout.strip()
    REFUSAL_CONTEXT["sha"] = head
    status = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True)
    if status.returncode != 0:
        refuse("git status --porcelain failed in " + str(repo) + ": " + status.stderr.strip())
    return head, bool(status.stdout.strip())


def run_identity(identity, project, timeout):
    env_name = identity["binary_env"]
    binary = os.environ.get(env_name)
    if not binary:
        refuse("environment variable " + env_name + " not set for identity " + identity["id"])
    binary_path = Path(binary)
    if not binary_path.is_file():
        refuse("generator binary for " + identity["id"] + " not found: " + binary)
    sync_argv = identity["sync_args"].split()
    if not sync_argv or sync_argv[: len(COURT_COMMAND.split())] != COURT_COMMAND.split():
        refuse("syncArgs of " + identity["id"] + " must start with court command: " + COURT_COMMAND)
    argv = [str(binary_path)] + sync_argv
    version_run = run_bounded([str(binary_path), "--version"], None, timeout)
    if version_run is None:
        refuse("generator " + identity["id"] + " --version timed out after " + str(timeout) + "s")
    version_rc, version_out, version_err = version_run
    reported_version = (version_out + version_err).strip()
    if version_rc != 0 or not re.search(r"(?<![\d.])" + re.escape(identity["version"]) + r"(?![\d.])", reported_version):
        refuse(
            "REFUSED_VERSION_MISMATCH: " + identity["id"] + " declared " + identity["version"]
            + " but `--version` (rc " + str(version_rc) + ") reported: " + reported_version[:200]
        )
    scratch = Path(tempfile.mkdtemp(prefix="selfhost-court-" + identity["id"] + "-"))
    work = scratch / "project"
    try:
        shutil.copytree(project, work, symlinks=True, ignore=shutil.ignore_patterns(*EXCLUDED_DIRS))
        ontology_before = tree_digest(work, select_ontology, sha256_file)
        pack_before = tree_digest(work, select_pack, sha256_file)
        result = run_bounded(argv, str(work), timeout)
        if result is None:
            refuse("generator " + identity["id"] + " timed out after " + str(timeout) + "s")
        returncode, proc_out, proc_err = result
        if returncode != 0:
            sys.stderr.write(proc_out[-2000:] + proc_err[-2000:])
            refuse("generator " + identity["id"] + " exited " + str(returncode) + ": " + " ".join(argv))
        ontology_after = tree_digest(work, select_ontology, sha256_file)
        pack_after = tree_digest(work, select_pack, sha256_file)
        if ontology_before != ontology_after or pack_before != pack_after:
            refuse(
                "REFUSED_INPUT_MUTATED: identity " + identity["id"] + " changed its inputs during sync"
                + " ontology " + str(ontology_before) + " -> " + str(ontology_after)
                + "; pack " + str(pack_before) + " -> " + str(pack_after)
            )
        blake3_value = tree_digest(work, select_all, blake3_file)
        run = {
            "identity": identity["id"],
            "isa": identity["isa"],
            "version": identity["version"],
            "reported_version": reported_version,
            "generator_digest": sha256_file(binary_path),
            "ontology_digest": ontology_before,
            "ontology_digest_before": ontology_before,
            "ontology_digest_after": ontology_after,
            "pack_digest": pack_before,
            "pack_digest_before": pack_before,
            "pack_digest_after": pack_after,
            "output_digest": tree_digest(work, select_all, sha256_file),
            "output_blake3": blake3_value,
            "blake3_status": "available" if blake3_value is not None else "unavailable",
            "command": " ".join(argv),
            "argv": argv,
            "sync_args": identity["sync_args"],
        }
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return run


def compare(left, right):
    problems = []
    if left["identity"] == right["identity"]:
        problems.append("SAME_GENERATOR_IDENTITY")
    if left["generator_digest"] == right["generator_digest"]:
        problems.append("SAME_GENERATOR_DIGEST")
    if left["reported_version"] == right["reported_version"]:
        problems.append("SAME_REPORTED_VERSION")
    if left["ontology_digest"] != right["ontology_digest"]:
        problems.append("ONTOLOGY_DIGEST_MISMATCH")
    if left["pack_digest"] != right["pack_digest"]:
        problems.append("PACK_DIGEST_MISMATCH")
    if problems:
        refuse("comparison not lawful: " + ",".join(problems))
    equal = left["output_digest"] == right["output_digest"]
    if left["output_blake3"] is not None and right["output_blake3"] is not None:
        equal = equal and left["output_blake3"] == right["output_blake3"]
    return "equal" if equal else "diverge"


def emit_ttl(path, runs, comparisons):
    lines = ["@prefix sdc: <" + SDC + "> .", ""]
    for run in runs:
        lines.append("<https://fmam.dev/ns/selfhost-court/identity/%s> a sdc:GeneratorIdentity ;" % run["identity"])
        lines.append('    sdc:isa "%s" ; sdc:version "%s" ; sdc:syncArgs "%s" ; sdc:generatorDigest "%s" .' % tuple(ttl_escape(v) for v in (run["isa"], run["version"], run["sync_args"], run["generator_digest"])))
        lines.append("<https://fmam.dev/ns/selfhost-court/run/%s> a sdc:ProjectionRun ;" % run["identity"])
        lines.append("    sdc:usesGenerator <https://fmam.dev/ns/selfhost-court/identity/%s> ;" % run["identity"])
        lines.append('    sdc:ontologyDigest "%s" ; sdc:packDigest "%s" ; sdc:outputDigest "%s" ;' % tuple(ttl_escape(v) for v in (run["ontology_digest"], run["pack_digest"], run["output_digest"])))
        if run["output_blake3"] is not None:
            lines.append('    sdc:outputBlake3 "%s" ;' % ttl_escape(run["output_blake3"]))
        lines.append('    sdc:blake3Status "%s" .' % ttl_escape(run["blake3_status"]))
    for index, item in enumerate(comparisons):
        lines.append("<https://fmam.dev/ns/selfhost-court/comparison/%d> a sdc:Comparison ;" % index)
        lines.append("    sdc:leftRun <https://fmam.dev/ns/selfhost-court/run/%s> ;" % item["left"])
        lines.append("    sdc:rightRun <https://fmam.dev/ns/selfhost-court/run/%s> ;" % item["right"])
        lines.append('    sdc:verdict "%s" .' % ttl_escape(item["verdict"]))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="ggen diverse-double-compiling court")
    parser.add_argument("--project", required=True, help="ggen project directory (contains ggen.toml)")
    parser.add_argument("--receipt", required=True, help="output receipt JSON path")
    parser.add_argument("--facts", default=None, help="output Turtle facts path (default: receipt + .ttl)")
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--require-clean", action="store_true", help="refuse when the project repo is dirty")
    args = parser.parse_args()
    REFUSAL_CONTEXT["receipt"] = args.receipt

    if COURT_ALGORITHM != "sha256":
        refuse("unsupported digest algorithm " + COURT_ALGORITHM)
    if len(IDENTITIES) < 2:
        refuse("fewer than two GeneratorIdentity declared")
    project = Path(args.project).resolve()
    if not (project / "ggen.toml").is_file():
        refuse("no ggen.toml in " + str(project))

    head, dirty = git_head(project)
    if dirty and args.require_clean:
        refuse("project repo is dirty (git status --porcelain non-empty) and --require-clean was passed")
    runs = []
    for identity in IDENTITIES:
        first = run_identity(identity, project, args.timeout)
        repeat = run_identity(identity, project, args.timeout)  # separate scratch dir
        first["self_nondeterministic"] = any(first[key] != repeat[key] for key in ("output_digest", "output_blake3"))
        if first["self_nondeterministic"]:
            refuse(
                "REFUSED_NONDETERMINISTIC: identity " + first["identity"] + " produced differing output on repeat run: "
                + str(first["output_digest"]) + " vs " + str(repeat["output_digest"])
            )
        runs.append(first)
    comparisons = []
    for other in runs[1:]:
        verdict = compare(runs[0], other)
        comparisons.append({"left": runs[0]["identity"], "right": other["identity"], "verdict": verdict})
    overall = "equal" if all(c["verdict"] == "equal" for c in comparisons) else "diverge"
    exit_code = 0 if overall == "equal" else 1
    receipt = {
        "schema": SCHEMA,
        "sha": head,
        "dirty": dirty,
        "gate_command": " ".join(sys.argv),
        "court_command": COURT_COMMAND,
        "digest_algorithm": COURT_ALGORITHM,
        "blake3": "available" if blake3_available() else "unavailable",
        "runs": runs,
        "comparisons": comparisons,
        "verdict": overall,
        "exit_code": exit_code,
    }
    Path(args.receipt).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    emit_ttl(args.facts or (args.receipt + ".ttl"), runs, comparisons)
    sys.stdout.write("selfhost-court verdict=" + overall + " sha=" + head + "\n")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
