"""Chicago tests: real rustc compiles the synced AoQ1 framing source and a generated
harness asserts ontology-derived constants and frame admission/refusal behavior.

Expected values are derived from ontology.ttl via rdflib, never hard-coded.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")

PACK = Path(__file__).resolve().parent.parent
ONTOLOGY = PACK / "ontology.ttl"
# ggen.toml declares no output path; the template frontmatter owns `to:`.
TEMPLATE = PACK / "templates" / "rust" / "aoq1_params.rs.tera"
AQ = rdflib.Namespace("https://fmam.dev/ns/aoq1-guest-framing#")


def _synced_source() -> Path:
    text = TEMPLATE.read_text()
    to = None
    for line in text.splitlines():
        if line.strip().startswith("to:"):
            to = line.split(":", 1)[1].strip().strip("\"'")
            break
    assert to, f"no `to:` in template frontmatter {TEMPLATE}"
    src = (PACK / to).resolve()
    if not src.is_file():
        pytest.fail(
            f"synced framing source missing: {src}; run `ggen sync run` in {PACK} first"
        )
    return src


@pytest.fixture(scope="module")
def onto():
    g = rdflib.Graph()
    g.parse(ONTOLOGY, format="turtle")
    offsets = {}
    for s in g.subjects(AQ.offsetName, None):
        offsets[str(g.value(s, AQ.offsetName))] = int(g.value(s, AQ.windowOffset))
    budgets = {}
    for s in g.subjects(AQ.budgetName, None):
        budgets[str(g.value(s, AQ.budgetName))] = int(g.value(s, AQ.budgetFrames))
    sizes = {}
    for s in g.subjects(rdflib.RDF.type, AQ.FrameParam):
        sizes[str(g.value(s, AQ.name))] = int(g.value(s, AQ.sizeBytes))
    return {"offsets": offsets, "budgets": budgets, "sizes": sizes}


@pytest.fixture(scope="module")
def rustc():
    path = shutil.which("rustc")
    if path is None:
        pytest.skip("SKIP: rustc not on PATH; cannot compile framing source")
    return path


HARNESS = """\
#![allow(dead_code)]
#[path = "{src}"]
mod params;
use params::*;

#[derive(Debug, PartialEq)]
enum Refusal {{ Short, BodyLenMismatch, RekeyBudgetExceeded }}

/// Frame: prefix+header (AOQ1_PREFIX_BYTES+AOQ1_HEADER_BYTES), body_len u32 LE at
/// AOQ1_BODY_LEN_AT, tag at AOQ1_TAG_AT, pad to 8+64+56, body, EOS tail.
fn admit(frame: &[u8], index: u32) -> Result<usize, Refusal> {{
    let head = AOQ1_PREFIX_BYTES + AOQ1_HEADER_BYTES + AOQ1_META_PAD_BYTES;
    if frame.len() < head + AOQ1_EOS_BYTES {{ return Err(Refusal::Short); }}
    if index > AOQ1_REKEY_BUDGET_FRAMES {{ return Err(Refusal::RekeyBudgetExceeded); }}
    let mut b = [0u8; 4];
    b.copy_from_slice(&frame[AOQ1_BODY_LEN_AT..AOQ1_BODY_LEN_AT + AOQ1_BODY_LEN_BYTES]);
    let declared = u32::from_le_bytes(b) as usize;
    let actual = frame.len() - head - AOQ1_EOS_BYTES;
    if declared != actual {{ return Err(Refusal::BodyLenMismatch); }}
    Ok(actual)
}}

fn make(body: usize, declared: u32) -> Vec<u8> {{
    let total = AOQ1_PREFIX_BYTES + AOQ1_HEADER_BYTES + AOQ1_META_PAD_BYTES + body + AOQ1_EOS_BYTES;
    let mut f = vec![0u8; total];
    f[AOQ1_BODY_LEN_AT..AOQ1_BODY_LEN_AT + 4].copy_from_slice(&declared.to_le_bytes());
    for i in 0..AOQ1_TAG_BYTES {{ f[AOQ1_TAG_AT + i] = 0xA5; }}
    f
}}

fn main() {{
    assert_eq!(AOQ1_BODY_LEN_AT, {body_len_at});
    assert_eq!(AOQ1_TAG_AT, {tag_at});
    assert_eq!(AOQ1_REKEY_BUDGET_FRAMES, {budget});
    assert_eq!(admit(&make(100, 100), 1), Ok(100));
    println!("VALID_ADMITTED");
    assert_eq!(admit(&make(100, 99), 1), Err(Refusal::BodyLenMismatch));
    println!("MISMATCH_REFUSED");
    assert_eq!(admit(&make(100, 100), AOQ1_REKEY_BUDGET_FRAMES), Ok(100));
    println!("AT_BUDGET_ADMITTED");
    assert_eq!(
        admit(&make(100, 100), AOQ1_REKEY_BUDGET_FRAMES + 1),
        Err(Refusal::RekeyBudgetExceeded)
    );
    println!("OVER_BUDGET_REFUSED");
}}
"""


@pytest.fixture(scope="module")
def built(rustc, onto, tmp_path_factory):
    src = _synced_source()
    d = tmp_path_factory.mktemp("aoq1")
    harness = d / "harness.rs"
    harness.write_text(
        HARNESS.format(
            src=src,
            body_len_at=onto["offsets"]["AOQ1_BODY_LEN_AT"],
            tag_at=onto["offsets"]["AOQ1_TAG_AT"],
            budget=onto["budgets"]["AOQ1_REKEY_BUDGET_FRAMES"],
        )
    )
    exe = d / "harness"
    r = subprocess.run(
        [rustc, "--edition", "2021", "-o", str(exe), str(harness)],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, f"rustc failed:\n{r.stderr}"
    return exe


def test_ontology_pins_expected_values(onto):
    assert onto["offsets"]["AOQ1_BODY_LEN_AT"] == 72
    assert onto["offsets"]["AOQ1_TAG_AT"] == 76
    assert onto["budgets"]["AOQ1_REKEY_BUDGET_FRAMES"] == 4096


def test_framing_source_compiles(built):
    assert built.is_file()


def test_harness_constants_and_frame_admission(built):
    r = subprocess.run([str(built)], capture_output=True, text=True)
    assert r.returncode == 0, f"harness failed:\n{r.stdout}\n{r.stderr}"
    out = r.stdout.split()
    for marker in (
        "VALID_ADMITTED",
        "MISMATCH_REFUSED",
        "AT_BUDGET_ADMITTED",
        "OVER_BUDGET_REFUSED",
    ):
        assert marker in out
