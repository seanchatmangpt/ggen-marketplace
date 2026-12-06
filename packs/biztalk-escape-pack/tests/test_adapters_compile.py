"""Chicago tests: real rustc compile + run of the generated airlock adapters.

No mocks. rustc runs as a real subprocess into a temp dir. Missing rustc / rdflib
skips loudly with a reason, or FAILS when REQUIRE_TOOLCHAIN=1. A non-vacuity court
compiles a mutated copy of adapters.rs (size-cap check removed) and requires the
harness to fail.
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parent.parent
ADAPTERS = PACK / "src" / "adapters.rs"
MANIFEST = PACK / "manifests" / "migration_manifest.json"
ONTOLOGY = PACK / "ontology.ttl"
ONTO_PREFIX = "bt"
# (manifest key, ontology class local name)
COUNT_PAIRS = [("artifacts", "Artifact"), ("adapters", "Adapter")]
ADAPTER_KEYS = ["artifacts", "adapters"]

RUSTC = shutil.which("rustc")
REQUIRE_TOOLCHAIN = os.environ.get("REQUIRE_TOOLCHAIN") == "1"


def _missing(reason):
    if REQUIRE_TOOLCHAIN:
        pytest.fail(f"REQUIRE_TOOLCHAIN=1 but {reason}")
    pytest.skip(f"SKIP: {reason}")


def _need_rustc():
    if RUSTC is None:
        _missing("rustc not found on PATH")


def mod_names():
    return re.findall(r"^pub mod (\w+)\s*\{", ADAPTERS.read_text(), re.M)


def rustc(args, cwd):
    return subprocess.run([RUSTC, *args], cwd=cwd, capture_output=True, text=True, timeout=300)


def manifest_entries():
    data = json.loads(MANIFEST.read_text())
    return [e for k in ADAPTER_KEYS for e in data[k]]


def test_adapters_compile_as_lib(tmp_path):
    _need_rustc()
    r = rustc(["--edition", "2021", "--crate-type", "lib", str(ADAPTERS),
               "--out-dir", str(tmp_path)], tmp_path)
    assert r.returncode == 0, r.stderr


def harness_source(names, adapters_path):
    body = []
    for n in names:
        body.append(f"""
    {{
        use adapters::{n} as m;
        let over = vec![0u8; m::SIZE_CAP + 1];
        let exact = vec![0u8; m::SIZE_CAP];
        if m::admit_size(&over) != Err(adapters::AirlockRefusal::Oversize) {{ fails.push("{n}: cap+1 not Oversize".to_string()); }}
        if m::admit_size(&exact) != Ok(()) {{ fails.push("{n}: exactly-cap not admitted".to_string()); }}
        if m::admit_size(&[]) != Ok(()) {{ fails.push("{n}: empty not admitted".to_string()); }}
        if m::parse_strict(&over) != Err(adapters::AirlockRefusal::Oversize) {{ fails.push("{n}: parse cap+1 not Oversize".to_string()); }}
        if m::parse_strict(&exact) != Err(adapters::AirlockRefusal::NotImplemented) {{ fails.push("{n}: parse exactly-cap not NotImplemented".to_string()); }}
        let small: Vec<Vec<u8>> = vec![vec![], b"<x/>".to_vec(), b"{{}}".to_vec(), vec![0xff; 17]];
        for i in &small {{
            if m::parse_strict(i) != Err(adapters::AirlockRefusal::NotImplemented) {{ fails.push(format!("{n}: small input len {{}} not NotImplemented", i.len())); }}
        }}
    }}""")
    return f"""#[path = "{adapters_path}"]
#[allow(dead_code)]
mod adapters;

fn main() {{
    let mut fails: Vec<String> = Vec::new();
{''.join(body)}
    println!("ADAPTER_COUNT={{}}", adapters::ADAPTER_COUNT);
    println!("MODULES_CHECKED={len(names)}");
    if !fails.is_empty() {{
        for f in &fails {{ eprintln!("FAIL {{}}", f); }}
        std::process::exit(1);
    }}
}}
"""


def build_and_run(names, adapters_path, workdir):
    (workdir / "main.rs").write_text(harness_source(names, adapters_path))
    r = rustc(["--edition", "2021", "-A", "warnings", "main.rs", "-o", "harness"], workdir)
    assert r.returncode == 0, r.stderr
    return subprocess.run([str(workdir / "harness")], capture_output=True, text=True, timeout=120)


@pytest.fixture(scope="module")
def harness_run(tmp_path_factory):
    _need_rustc()
    names = mod_names()
    assert len(names) > 0, "no `pub mod` blocks found"
    d = tmp_path_factory.mktemp("harness")
    return names, build_and_run(names, ADAPTERS, d)


def _graph():
    try:
        import rdflib
    except ImportError:
        _missing("rdflib not installed")
    g = rdflib.Graph()
    g.parse(ONTOLOGY, format="turtle")
    ns = dict(g.namespaces())[ONTO_PREFIX]
    return rdflib, g, rdflib.Namespace(str(ns))


def test_fail_closed_behavior(harness_run):
    names, run = harness_run
    assert run.returncode == 0, run.stderr
    m = re.search(r"MODULES_CHECKED=(\d+)", run.stdout)
    assert m, run.stdout
    checked = int(m.group(1))
    assert checked > 0
    assert checked == len(names)
    assert checked == len(manifest_entries())
    _, g, ns = _graph()
    assert checked == len({str(o) for o in g.objects(None, ns["rustModule"])})


def test_adapter_count_equals_pub_mod_blocks(harness_run):
    names, run = harness_run
    m = re.search(r"ADAPTER_COUNT=(\d+)", run.stdout)
    assert m, run.stdout
    assert int(m.group(1)) == len(names)


def test_harness_fails_when_size_cap_check_removed(tmp_path):
    """Non-vacuity court: a mutated adapters.rs must make the harness fail."""
    _need_rustc()
    names = mod_names()
    assert len(names) > 0
    src = ADAPTERS.read_text()
    mutated, n = re.subn(r"if input\.len\(\) > SIZE_CAP \{", "if false {", src)
    assert n == len(names), f"expected one cap check per module, mutated {n} of {len(names)}"
    mut = tmp_path / "adapters.rs"
    mut.write_text(mutated)
    (tmp_path / "main.rs").write_text(harness_source(names, mut))
    r = rustc(["--edition", "2021", "-A", "warnings", "main.rs", "-o", "harness"], tmp_path)
    assert r.returncode == 0, r.stderr
    run = subprocess.run([str(tmp_path / "harness")], capture_output=True, text=True, timeout=120)
    assert run.returncode != 0, "harness passed against a cap-less adapter: vacuous"
    assert "cap+1 not Oversize" in run.stderr


def test_manifest_entries_have_adapter_and_identity():
    entries = manifest_entries()
    assert len(entries) > 0
    for e in entries:
        assert isinstance(e.get("adapter"), str) and e["adapter"]
        ident = [e.get(k) for k in ("id", "name", "kind") if isinstance(e.get(k), str) and e.get(k)]
        assert ident, f"entry lacks id/name/kind: {e}"


def test_manifest_counts_equal_ontology_counts():
    rdflib, g, ns = _graph()
    data = json.loads(MANIFEST.read_text())
    for key, cls in COUNT_PAIRS:
        n = len(set(g.subjects(rdflib.RDF.type, ns[cls])))
        assert n > 0
        assert len(data[key]) == n, f"{key}: manifest {len(data[key])} != ontology {n}"


def test_manifest_adapters_match_rust_modules_and_ontology():
    rdflib, g, ns = _graph()
    adapters = [e["adapter"] for e in manifest_entries()]
    manifest_set = set(adapters)
    onto_set = {str(o) for o in g.objects(None, ns["rustModule"])}
    rust_set = set(mod_names())
    assert len(rust_set) > 0
    assert len(adapters) == len(manifest_set), "duplicate adapter in manifest"
    assert manifest_set == onto_set
    assert onto_set == rust_set
