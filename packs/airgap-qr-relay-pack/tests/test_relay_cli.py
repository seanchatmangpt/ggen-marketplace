"""Chicago tests: run the real synced relay selftest under node; no mocks."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parent.parent
SRC = PACK / "src"
SYNC_CMD = "cd packs/airgap-qr-relay-pack && ggen sync run"
LAST = re.compile(r"AIRGAP_QR_RELAY_SELFTEST PASS checks=(\d+)")

NODE = shutil.which("node")


def _require():
    if NODE is None:
        pytest.fail("REFUSED: node not on PATH; cannot run relay selftest")
    for f in ("relay.mjs", "relay_selftest.mjs"):
        if not (SRC / f).is_file():
            pytest.fail(f"src/{f} missing; run the sync command: {SYNC_CMD}")


def _run(src_dir):
    return subprocess.run(
        [NODE, str(Path(src_dir) / "relay_selftest.mjs")],
        capture_output=True, text=True, timeout=120,
    )


def test_selftest_passes_with_min_checks():
    _require()
    r = _run(SRC)
    assert r.returncode == 0, r.stdout + r.stderr
    last = r.stdout.strip().splitlines()[-1]
    m = LAST.fullmatch(last)
    assert m, f"last line was {last!r}"
    assert int(m.group(1)) >= 54


def test_mutation_digest_requirement_removed_fails_selftest(tmp_path):
    _require()
    dst = tmp_path / "src"
    shutil.copytree(SRC, dst)
    text = (dst / "relay.mjs").read_text()
    pattern = re.compile(
        r"(if \()expected === null \|\| typeof expected\.totalSha256 !== \"string\""
        r" \|\| expected\.totalSha256\.length === 0(\) \{\s*throw new RelayRefusal\("
        r"\"REFUSED_TOTAL_DIGEST_REQUIRED\")"
    )
    mutated, n = pattern.subn(r"\1false\2", text)
    assert n == 1, "mutation site not found; relay.mjs shape changed"
    (dst / "relay.mjs").write_text(mutated)
    r = _run(dst)
    assert r.returncode != 0, "selftest still passes with digest refusal removed (vacuous)"
    assert not LAST.search(r.stdout)


def test_profile_capacities_match_ontology():
    try:
        import rdflib
    except ImportError:
        pytest.fail("REFUSED: rdflib not installed; ontology/profile agreement cannot be checked "
                    "(pip install rdflib) - refusing to skip silently")
    _require()
    g = rdflib.Graph()
    g.parse(PACK / "ontology.ttl", format="turtle")

    def local(p):
        return str(p).rsplit("#", 1)[-1].rsplit("/", 1)[-1]

    profiles = {}
    for s, p, o in g:
        profiles.setdefault(s, {})[local(p)] = o
    onto = {}
    for props in profiles.values():
        if "profileName" in props:
            onto[str(props["profileName"])] = (
                int(props["qrCapacity"]), int(props["payloadPerChunk"]))
    assert set(onto) == {"max", "robust"}

    script = (
        "import {PROFILES} from './relay.mjs';"
        "console.log(JSON.stringify(PROFILES));"
    )
    r = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=SRC,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    import json
    mjs = json.loads(r.stdout)
    for name, (cap, ppc) in onto.items():
        assert mjs[name]["qrCapacity"] == cap
        assert mjs[name]["payloadPerChunk"] == ppc
