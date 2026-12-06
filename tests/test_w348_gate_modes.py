#!/usr/bin/env python3
"""W348 negative controls: gate modes must refuse, not fake-pass.

Real subprocesses over real files. The cross-pack driver swaps only the
whole-repo admission step (orthogonal to the lint under test: it validates
docs/lifecycle for the real corpus) for a Pack list built from a tmp tree by
the repository's own `ontology_files`; the lint's parser, owner calculus and
main() exit logic run unmodified.
"""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
GATE_MUTANT = SCRIPTS / "gate_mutant.py"

DRIVER = textwrap.dedent(
    """
    import sys
    from pathlib import Path
    sys.path.insert(0, {scripts!r})
    import marketplace
    import check_cross_pack_references as xref

    packs_dir = Path(sys.argv[1])
    packs = []
    for d in sorted(p for p in packs_dir.iterdir() if p.is_dir()):
        packs.append(marketplace.Pack(d.name, "0.1.0", "t", d,
                                      marketplace.ontology_files(d), (), (), ()))
    xref.require_admitted = lambda: packs
    sys.argv = ["check_cross_pack_references.py"] + sys.argv[2:]
    sys.exit(xref.main())
    """
).format(scripts=str(SCRIPTS))

NS_A = "@prefix a: <http://example.org/a#> .\n"
NS_B = "@prefix b: <http://example.org/b#> .\n@prefix a: <http://example.org/a#> .\n"


def make_tree(tmp: Path, b_extra: str = "") -> Path:
    packs = tmp / "packs"
    (packs / "pack-a").mkdir(parents=True)
    (packs / "pack-b").mkdir(parents=True)
    (packs / "pack-a" / "ontology.ttl").write_text(NS_A + "a:x a a:Thing .\n", encoding="utf-8")
    (packs / "pack-b" / "ontology.ttl").write_text(
        NS_B + "b:y a b:Thing ;\n    b:rel a:x .\n" + b_extra, encoding="utf-8"
    )
    return packs


def run_xref(packs: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", DRIVER, str(packs), *args],
        capture_output=True, text=True, timeout=60, check=False,
    )


def test_unqualified_cross_pack_reference_exits_2_by_default(tmp_path: Path) -> None:
    r = run_xref(make_tree(tmp_path))
    assert r.returncode == 2, (r.stdout, r.stderr)
    assert "CROSS_PACK_REFERENCE_UNQUALIFIED" in r.stdout
    assert "object=http://example.org/a#x" in r.stdout


def test_warn_mode_stays_available_and_exits_0(tmp_path: Path) -> None:
    r = run_xref(make_tree(tmp_path), "--mode", "warn")
    assert r.returncode == 0, (r.stdout, r.stderr)
    assert "CROSS_PACK_REFERENCE_UNQUALIFIED" in r.stdout


def test_unparseable_statement_fails_default_gate(tmp_path: Path) -> None:
    packs = tmp_path / "packs"
    (packs / "pack-a").mkdir(parents=True)
    (packs / "pack-a" / "ontology.ttl").write_text(
        NS_A + "a:x a a:Thing .\na:z a:p [ a:q a:r ] .\n", encoding="utf-8"
    )
    r = run_xref(packs)
    assert r.returncode == 3, (r.stdout, r.stderr)
    assert "SKIPPED_UNPARSEABLE_STATEMENT" in r.stderr
    assert run_xref(packs, "--mode", "warn").returncode == 0


def test_clean_tree_passes_default_gate(tmp_path: Path) -> None:
    packs = tmp_path / "packs"
    (packs / "pack-a").mkdir(parents=True)
    (packs / "pack-a" / "ontology.ttl").write_text(NS_A + "a:x a a:Thing .\n", encoding="utf-8")
    r = run_xref(packs)
    assert r.returncode == 0, (r.stdout, r.stderr)


def run_mutant(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(GATE_MUTANT), *args],
        capture_output=True, text=True, timeout=120, check=False,
    )


def test_gate_mutant_all_skip_run_exits_nonzero(tmp_path: Path) -> None:
    pack = tmp_path / "gateless-pack"
    pack.mkdir()
    # /usr/bin/true: a real executable standing in for ggen; never reached, since
    # a pack with no gates/ is SKIPped before any ggen invocation.
    r = run_mutant("--pack", str(pack), "--ggen", "/usr/bin/true")
    assert r.returncode != 0, (r.stdout, r.stderr)
    assert "[SKIP]" in r.stdout
    assert "pass=0" in r.stdout and "skip=1" in r.stdout


def test_gate_mutant_pass_zero_fails_even_with_allow_skip(tmp_path: Path) -> None:
    pack = tmp_path / "gateless-pack"
    pack.mkdir()
    r = run_mutant("--pack", str(pack), "--ggen", "/usr/bin/true", "--allow-skip")
    assert r.returncode == 1, (r.stdout, r.stderr)
    assert "pass=0" in r.stdout


def test_gate_mutant_missing_ggen_is_not_green(tmp_path: Path) -> None:
    pack = tmp_path / "gateless-pack"
    pack.mkdir()
    r = run_mutant("--pack", str(pack), "--ggen", "")
    assert r.returncode == 1, (r.stdout, r.stderr)
