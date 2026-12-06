"""Parity between the two real gates: src/mcp_airlock.mjs (node) and adapters/langsec_mcp_gate.py.

Both are spawned as real subprocesses over the same inputs. Each runs a hand-written real
verifier (a real interface implementation, not a mock) that records the canonical string it was
handed and returns a verdict chosen by the case's verifier mode. We compare final outcomes:
canonical string, verb, approved flag, or refusal rule id. A crash ("ERR:") is never a refusal.
"""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parents[1]
POLICY = json.loads((PACK / "policy" / "mcp_verbs.json").read_text(encoding="utf-8"))
DO_TOOL = next(t["name"] for t in POLICY["tools"] if t["verb"] == "DO")
SELECT_TOOL = next(t["name"] for t in POLICY["tools"] if t["verb"] == "SELECT")
CONSTRUCT_TOOL = next(t["name"] for t in POLICY["tools"] if t["verb"] == "CONSTRUCT")
VERB_OF = {t["name"]: t["verb"] for t in POLICY["tools"]}
LIMITS = {r["kind"]: r.get("limit") for r in POLICY["strictJson"]}
DEPTH_LIMIT = LIMITS["depth_cap"]
SIZE_LIMIT = LIMITS["size_cap"]

NODE = shutil.which("node")
if NODE is None:
    line = "LOUD_SKIP: node is not on PATH; the gate parity court did not run (REFUSED:prerequisite-missing)"
    print(line, file=sys.stderr)
    pytest.skip(line, allow_module_level=True)

NODE_DRIVER = r"""
import { admitCall, loadPolicy } from "%(mjs)s";
import { readFileSync } from "node:fs";
const policy = loadPolicy(JSON.parse(readFileSync(%(policy)s, "utf8")));
const cases = JSON.parse(readFileSync(0, "utf8"));
const out = [];
for (const c of cases) {
  let canonical = null;
  const raw = c.b64 !== undefined ? new Uint8Array(Buffer.from(c.b64, "base64")) : c.raw;
  const verifiers = {
    ok: (r) => { canonical = r.canonical; return true; },
    missing: undefined,
    throw: () => { throw new Error("boom"); },
    false: () => false,
    one: () => 1,
    string_true: () => "true",
    none: () => undefined,
  };
  const verifySeatApproval = verifiers[c.verifier === undefined ? "ok" : c.verifier];
  try {
    const a = await admitCall(raw, { policy, approval: c.approval === null ? undefined : c.approval, verifySeatApproval });
    out.push({ ok: true, canonical, approved: a.approved, verb: a.verb });
  } catch (e) {
    out.push({ ok: false, rule: e.ruleId === undefined ? "ERR:" + e.message.slice(0, 40) : e.ruleId });
  }
}
process.stdout.write(JSON.stringify(out));
"""

PY_DRIVER = r"""
import base64, json, sys
sys.path.insert(0, %(adapters)r)
import langsec_mcp_gate as g
policy = g.load_policy()
cases = json.loads(sys.stdin.read())
out = []
def _throw(r):
    raise RuntimeError("boom")
for c in cases:
    box = {}
    def ok(r, box=box):
        box["canonical"] = r["canonical"]
        return True
    verifiers = {"ok": ok, "missing": None, "throw": _throw, "false": lambda r: False,
                 "one": lambda r: 1, "string_true": lambda r: "true", "none": lambda r: None}
    verify = verifiers[c.get("verifier", "ok")]
    raw = base64.b64decode(c["b64"]) if "b64" in c else c["raw"]
    try:
        a = g.admit_call(raw, policy, verify, c.get("approval"))
        out.append({"ok": True, "canonical": box.get("canonical"), "approved": a.approved, "verb": a.verb})
    except g.AirlockRefusal as e:
        out.append({"ok": False, "rule": e.rule_id})
    except Exception as e:
        out.append({"ok": False, "rule": "ERR:" + str(e)[:40]})
sys.stdout.write(json.dumps(out))
"""


def env(call_id, args, extra_params=None, name=None):
    params = {"name": name or DO_TOOL, "arguments": args}
    params.update(extra_params or {})
    return json.dumps({"jsonrpc": "2.0", "id": call_id, "method": "tools/call", "params": params}, ensure_ascii=False)


def meta(ev):
    return {"_meta": {"langsec.dev/seat_approval": ev}}


# (label, raw, approval[, verifier mode]). raw is str or bytes. Approval "ev" unless the case
# carries its own _meta.
CASES = [
    ("int id", env(1, {"a": 1}), "ev"),
    ("big safe id", env(9007199254740991, {"a": 1}), "ev"),
    ("negative id", env(-5, {}), "ev"),
    ("string id", env("abc-1", {"z": 1, "a": 2}), "ev"),
    ("nested args", env(2, {"o": {"b": [1, 2, {"d": None, "c": True}], "a": "x"}}), "ev"),
    ("unicode keys", env(3, {"é": 1, "ключ": 2, "日本": 3, "a": 4}), "ev"),
    ("escaped unicode", '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"%s","arguments":{"\\u00e9":"\\u2603"}}}' % DO_TOOL, "ev"),
    ("null evidence in meta", env(5, {"a": 1}, meta(None)), None),
    ("meta evidence", env(6, {"a": 1}, meta("m")), None),
    ("integral float", env(7, {"a": 1.0, "b": 2e2}), "ev"),
    ("empty args", env(8, {}), "ev"),
    ("dup key", '{"jsonrpc":"2.0","id":1,"id":2,"method":"tools/call","params":{"name":"%s"}}' % DO_TOOL, "ev"),
    ("bigint", env(9, {"n": 1}).replace('"n": 1', '"n": 9007199254740993'), "ev"),
    ("bool id", '{"jsonrpc":"2.0","id":true,"method":"tools/call","params":{"name":"%s"}}' % DO_TOOL, "ev"),
    ("NaN literal", '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"%s","arguments":{"a":NaN}}}' % DO_TOOL, "ev"),
    ("bad version", env(10, {}).replace('"2.0"', '"1.0"'), "ev"),
    ("extra top member", env(11, {}).replace("{", '{"x":1,', 1), "ev"),
    ("unknown tool", env(12, {}, name="no_such_tool"), "ev"),
    ("non-integer float", env(13, {"a": 1.5}), "ev"),
    ("astral vs BMP key order", '{"jsonrpc":"2.0","id":14,"method":"tools/call","params":{"name":"%s","arguments":{"\\ud83d\\ude00":1,"\\uff5e":2}}}' % DO_TOOL, "ev"),
]


def raw_args(args_json, name=None):
    return '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"%s","arguments":%s}}' % (name or DO_TOOL, args_json)


def nested(n):
    return "[" * n + "]" * n


DEEP33 = nested(33)

# Omnibus E-mcpparity4 additions: null _meta, error precedence, number edges, surrogates, depth.
CASES += [
    ("null _meta", env(20, {"a": 1}, {"_meta": None}), "ev"),
    ("prec: dup + bigint", raw_args('{"a":1,"a":2,"n":9007199254740993}'), "ev"),
    ("prec: deep + dup", raw_args('{"a":1,"a":2,"d":%s}' % DEEP33), "ev"),
    ("prec: surrogate + dup", raw_args('{"a":1,"a":2,"s":"\\ud800"}'), "ev"),
    ("prec: surrogate + bigint", raw_args('{"s":"\\ud800","n":9007199254740993}'), "ev"),
    ("prec: deep + bigint", raw_args('{"n":9007199254740993,"d":%s}' % DEEP33), "ev"),
    ("negative zero", raw_args('{"z":-0}'), "ev"),
    ("negative zero float", raw_args('{"z":-0.0}'), "ev"),
    ("1e21", raw_args('{"n":1e21}'), "ev"),
    ("big int 2^53", raw_args('{"n":9007199254740992}'), "ev"),
    ("big int 2^53-1", raw_args('{"n":9007199254740991}'), "ev"),
    ("big negative int", raw_args('{"n":-9007199254740993}'), "ev"),
    ("lone surrogate string", raw_args('{"s":"\\ud800"}'), "ev"),
    ("lone low surrogate string", raw_args('{"s":"\\udc00"}'), "ev"),
    ("valid surrogate pair", raw_args('{"s":"\\ud83d\\ude00"}'), "ev"),
    ("33-deep nesting", raw_args('{"d":%s}' % DEEP33), "ev"),
    ("float id", '{"jsonrpc":"2.0","id":1.0,"method":"tools/call","params":{"name":"%s"}}' % DO_TOOL, "ev"),
]
assert len(CASES) == 37

# Omnibus F-mcpdepth additions. The envelope itself occupies depth 3 at `arguments`, so an
# array nest of k levels under an argument member reaches depth 3 + k.
ARGS_DEPTH = 3
assert DEPTH_LIMIT == 32, "depth cap moved; re-pin the boundary cases"
AT_CAP = DEPTH_LIMIT - ARGS_DEPTH      # deepest nest that stays within the cap
OVER_CAP = AT_CAP + 1

CASES += [
    # Depth boundary 32 vs 33 (whole envelope).
    ("depth 32 envelope", raw_args('{"d":%s}' % nested(AT_CAP)), "ev"),
    ("depth 33 envelope", raw_args('{"d":%s}' % nested(OVER_CAP)), "ev"),
    # Duplicate-key dropped values are scanned at their container depth in BOTH gates.
    ("dropped DEEP33 then kept", raw_args('{"a":%s,"a":1}' % DEEP33), "ev"),
    ("kept DEEP33 after dropped", raw_args('{"a":1,"a":%s}' % DEEP33), "ev"),
    ("dropped depth 32", raw_args('{"a":%s,"a":1}' % nested(AT_CAP)), "ev"),
    ("dropped depth 33", raw_args('{"a":%s,"a":1}' % nested(OVER_CAP)), "ev"),
    ("nested dropped depth 32", raw_args('{"o":{"a":%s,"a":1}}' % nested(AT_CAP - 1)), "ev"),
    ("nested dropped depth 33", raw_args('{"o":{"a":%s,"a":1}}' % nested(OVER_CAP - 1)), "ev"),
    ("dropped surrogate", raw_args('{"a":"\\ud800","a":1}'), "ev"),
    ("dropped bigint", raw_args('{"a":9007199254740993,"a":1}'), "ev"),
    # SJ-04: byte cap, exact boundary, multibyte, bytes input.
    ("raw lone surrogate input", raw_args('{"s":"%s"}' % "\ud800"), "ev"),
]


def sized_envelope(total_bytes, filler="a"):
    skeleton = raw_args('{"p":""}')
    unit = len(filler.encode("utf-8"))
    pad = total_bytes - len(skeleton.encode("utf-8"))
    assert pad >= 0
    # Pad the sub-unit remainder with 1-byte ASCII so the total is exactly total_bytes.
    body = filler * (pad // unit) + "a" * (pad % unit)
    out = raw_args('{"p":"%s"}' % body)
    assert len(out.encode("utf-8")) == total_bytes
    return out


at_cap_raw = sized_envelope(SIZE_LIMIT)
over_cap_raw = sized_envelope(SIZE_LIMIT + 1)
assert len(at_cap_raw.encode("utf-8")) == SIZE_LIMIT and len(over_cap_raw.encode("utf-8")) == SIZE_LIMIT + 1
multibyte_over_raw = sized_envelope(SIZE_LIMIT + 2, filler="é")
assert len(multibyte_over_raw) < SIZE_LIMIT < len(multibyte_over_raw.encode("utf-8"))

VALID = env(30, {"a": 1})
VALID_BYTES = VALID.encode("utf-8")
BOM = b"\xef\xbb\xbf"

CASES += [
    ("size at cap", at_cap_raw, "ev"),
    ("size cap+1", over_cap_raw, "ev"),
    ("size multibyte over cap", multibyte_over_raw, "ev"),
    ("size bytes at cap", at_cap_raw.encode("utf-8"), "ev"),
    ("size bytes cap+1", over_cap_raw.encode("utf-8"), "ev"),
    ("size bytes invalid utf8 over cap", b"\xff" * (SIZE_LIMIT + 1), "ev"),
    # Bytes input, invalid UTF-8, BOM.
    ("bytes valid", VALID_BYTES, "ev"),
    ("bytes invalid utf8", b"\xff\xfe" + VALID_BYTES, "ev"),
    ("bytes overlong utf8", b"\xc0\xaf", "ev"),
    ("bytes truncated multibyte", VALID_BYTES[:-1] + b"\xc3", "ev"),
    ("bytes invalid utf8 in string", raw_args('{"s":"é"}').encode("utf-8").replace(b"\xc3\xa9", b"\xff\xff"), "ev"),
    ("bytes BOM", BOM + VALID_BYTES, "ev"),
    ("string BOM", "﻿" + VALID, "ev"),
    ("bytes empty", b"", "ev"),
    ("string empty", "", "ev"),
]

# Seat-denial paths on the DO tool (verifier mode is the fourth element).
CASES += [
    ("seat: missing verifier", env(40, {"a": 1}), "ev", "missing"),
    ("seat: throwing verifier", env(41, {"a": 1}), "ev", "throw"),
    ("seat: verdict false", env(42, {"a": 1}), "ev", "false"),
    ("seat: verdict 1", env(43, {"a": 1}), "ev", "one"),
    ("seat: verdict 'true'", env(44, {"a": 1}), "ev", "string_true"),
    ("seat: verdict none", env(45, {"a": 1}), "ev", "none"),
    ("seat: no evidence", env(46, {"a": 1}), None, "ok"),
    ("seat: missing verifier no evidence", env(47, {"a": 1}), None, "missing"),
    ("seat: meta evidence missing verifier", env(48, {"a": 1}, meta("m")), None, "missing"),
    ("seat: ok control", env(49, {"a": 1}), "ev", "ok"),
]

# Every policy tool: SELECT/CONSTRUCT are admitted unapproved whatever the verifier says;
# DO needs a verifier, so with none it is refused.
for _tool in POLICY["tools"]:
    if VERB_OF[_tool["name"]] == "DO":
        CASES.append(("tool DO %s missing verifier" % _tool["name"], env(50, {"a": 1}, name=_tool["name"]), "ev", "missing"))
        CASES.append(("tool DO %s verified" % _tool["name"], env(50, {"a": 1}, name=_tool["name"]), "ev", "ok"))
    else:
        CASES.append(("tool %s %s missing verifier" % (VERB_OF[_tool["name"]], _tool["name"]), env(50, {"a": 1}, name=_tool["name"]), None, "missing"))
        CASES.append(("tool %s %s hostile verifier" % (VERB_OF[_tool["name"]], _tool["name"]), env(50, {"a": 1}, name=_tool["name"]), "ev", "false"))
CASES += [
    ("select tool with seat evidence", env(51, {"a": 1}, meta("m"), name=SELECT_TOOL), None, "ok"),
    ("construct tool with seat evidence", env(52, {"a": 1}, meta("m"), name=CONSTRUCT_TOOL), None, "ok"),
]

labels = [c[0] for c in CASES]
assert len(labels) == len(set(labels)), "duplicate case labels"

# Both gates must refuse with the SAME pinned rule (never a crash).
BOTH_REFUSE = {"non-integer float": "CALL-SHAPE", "astral vs BMP key order": "CALL-SHAPE"}

# Pinned refusal rule for every refusing case among the first 20 corpus cases, plus later tiers.
# Precedence: size, syntax, depth SJ-03, big int SJ-02, lone surrogate CALL-SHAPE, dup SJ-01.
EXPECTED_RULE = {
    # first 20 corpus cases
    "null evidence in meta": "SEAT-AS-01",
    "dup key": "SJ-01",
    "bigint": "SJ-02",
    "bool id": "CALL-SHAPE",
    "NaN literal": "CALL-SHAPE",
    "bad version": "CALL-SHAPE",
    "extra top member": "CALL-SHAPE",
    "unknown tool": "CALL-SHAPE",
    "non-integer float": "CALL-SHAPE",
    "astral vs BMP key order": "CALL-SHAPE",
    "null _meta": "CALL-SHAPE",
    # precedence and edges
    "prec: dup + bigint": "SJ-02",
    "prec: deep + dup": "SJ-03",
    "prec: surrogate + dup": "CALL-SHAPE",
    "prec: surrogate + bigint": "SJ-02",
    "prec: deep + bigint": "SJ-03",
    "1e21": "SJ-02",
    "big int 2^53": "SJ-02",
    "big negative int": "SJ-02",
    "lone surrogate string": "CALL-SHAPE",
    "lone low surrogate string": "CALL-SHAPE",
    "33-deep nesting": "SJ-03",
    "float id": "CALL-SHAPE",
    # depth boundary and duplicate-key dropped values
    "depth 33 envelope": "SJ-03",
    "dropped DEEP33 then kept": "SJ-03",
    "kept DEEP33 after dropped": "SJ-03",
    "dropped depth 32": "SJ-01",
    "dropped depth 33": "SJ-03",
    "nested dropped depth 32": "SJ-01",
    "nested dropped depth 33": "SJ-03",
    "dropped surrogate": "CALL-SHAPE",
    "dropped bigint": "SJ-02",
    "raw lone surrogate input": "CALL-SHAPE",
    # SJ-04 and encodings
    "size cap+1": "SJ-04",
    "size multibyte over cap": "SJ-04",
    "size bytes cap+1": "SJ-04",
    "size bytes invalid utf8 over cap": "SJ-04",
    "bytes invalid utf8": "CALL-SHAPE",
    "bytes overlong utf8": "CALL-SHAPE",
    "bytes truncated multibyte": "CALL-SHAPE",
    "bytes invalid utf8 in string": "CALL-SHAPE",
    "bytes BOM": "CALL-SHAPE",
    "string BOM": "CALL-SHAPE",
    "bytes empty": "CALL-SHAPE",
    "string empty": "CALL-SHAPE",
    # seat denial
    "seat: missing verifier": "SEAT-AS-01",
    "seat: throwing verifier": "SEAT-AS-01",
    "seat: verdict false": "SEAT-AS-01",
    "seat: verdict 1": "SEAT-AS-01",
    "seat: verdict 'true'": "SEAT-AS-01",
    "seat: verdict none": "SEAT-AS-01",
    "seat: no evidence": "SEAT-AS-01",
    "seat: missing verifier no evidence": "SEAT-AS-01",
    "seat: meta evidence missing verifier": "SEAT-AS-01",
}
for _label, _rule in BOTH_REFUSE.items():
    assert EXPECTED_RULE[_label] == _rule
for _tool in POLICY["tools"]:
    if VERB_OF[_tool["name"]] == "DO":
        EXPECTED_RULE["tool DO %s missing verifier" % _tool["name"]] = "SEAT-AS-01"

EXPECTED_ADMIT = {
    "int id", "big safe id", "negative id", "string id", "nested args", "unicode keys",
    "escaped unicode", "meta evidence", "integral float", "empty args",
    "negative zero", "negative zero float", "big int 2^53-1", "valid surrogate pair",
    "depth 32 envelope", "size at cap", "size bytes at cap", "bytes valid", "seat: ok control",
}
for _tool in POLICY["tools"]:
    if VERB_OF[_tool["name"]] == "DO":
        EXPECTED_ADMIT.add("tool DO %s verified" % _tool["name"])
    else:
        EXPECTED_ADMIT.add("tool %s %s missing verifier" % (VERB_OF[_tool["name"]], _tool["name"]))
        EXPECTED_ADMIT.add("tool %s %s hostile verifier" % (VERB_OF[_tool["name"]], _tool["name"]))
EXPECTED_ADMIT |= {"select tool with seat evidence", "construct tool with seat evidence"}
assert not (EXPECTED_ADMIT & set(EXPECTED_RULE)), EXPECTED_ADMIT & set(EXPECTED_RULE)


def case_dict(case):
    raw = case[1]
    entry = {"approval": case[2]}
    if isinstance(raw, bytes):
        entry["b64"] = base64.b64encode(raw).decode("ascii")
    else:
        entry["raw"] = raw
    if len(case) > 3:
        entry["verifier"] = case[3]
    return entry


def run(argv, stdin):
    done = subprocess.run(argv, input=stdin, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.fixture(scope="module")
def outcomes():
    payload = json.dumps([case_dict(c) for c in CASES])
    mjs = (PACK / "src" / "mcp_airlock.mjs").as_posix()
    node_src = NODE_DRIVER % {"mjs": mjs, "policy": json.dumps(str(PACK / "policy" / "mcp_verbs.json"))}
    node_out = run([NODE, "--input-type=module", "-e", node_src], payload)
    py_src = PY_DRIVER % {"adapters": str(PACK / "adapters")}
    py_out = run([sys.executable, "-c", py_src], payload)
    assert len(node_out) == len(py_out) == len(CASES)
    return node_out, py_out


def index_of(label):
    return labels.index(label)


@pytest.mark.parametrize("index", range(len(CASES)), ids=labels)
def test_gate_parity(outcomes, index):
    label = CASES[index][0]
    node, py = outcomes[0][index], outcomes[1][index]
    assert not str(node.get("rule", "")).startswith("ERR:"), (label, "node crashed", node)
    assert not str(py.get("rule", "")).startswith("ERR:"), (label, "python crashed", py)
    if label in BOTH_REFUSE:
        assert node["ok"] is False and py["ok"] is False, (label, node, py)
        assert node["rule"] == py["rule"] == BOTH_REFUSE[label], (label, node, py)
    elif node["ok"] and py["ok"]:
        assert node["canonical"] == py["canonical"], (label, node, py)
        assert node["approved"] == py["approved"] and node["verb"] == py["verb"], (label, node, py)
    else:
        assert node["ok"] == py["ok"], (label, node, py)
        assert node["rule"] == py["rule"], (label, node, py)


@pytest.mark.parametrize("label", sorted(EXPECTED_RULE))
def test_pinned_refusal_rule(outcomes, label):
    index = index_of(label)
    for gate, out in (("node", outcomes[0][index]), ("py", outcomes[1][index])):
        assert out["ok"] is False and out["rule"] == EXPECTED_RULE[label], (gate, label, out)


@pytest.mark.parametrize("label", sorted(EXPECTED_ADMIT))
def test_pinned_admission(outcomes, label):
    index = index_of(label)
    node, py = outcomes[0][index], outcomes[1][index]
    assert node["ok"] and py["ok"] and node["canonical"] == py["canonical"], (label, node, py)
    assert node["verb"] == py["verb"] and node["approved"] == py["approved"], (label, node, py)
    # Approved exactly when the verifier ran for a DO tool.
    assert node["approved"] is (node["verb"] == "DO"), (label, node)
    assert (node["canonical"] is not None) is node["approved"], (label, node)


def test_every_case_is_pinned_or_free(outcomes):
    # No case may escape both pins unless it is outside the corpus the pins cover: every
    # refusing outcome must carry a pinned rule, every admitting outcome a pinned admission.
    node, py = outcomes
    unpinned = []
    for index, label in enumerate(labels):
        refused = not node[index]["ok"]
        if refused and label not in EXPECTED_RULE:
            unpinned.append((label, node[index]))
        if not refused and label not in EXPECTED_ADMIT:
            unpinned.append((label, node[index]))
    assert not unpinned, unpinned


def test_no_gate_crashes_on_any_case(outcomes):
    for gate, outs in (("node", outcomes[0]), ("py", outcomes[1])):
        crashed = [(labels[i], o) for i, o in enumerate(outs) if not o["ok"] and o["rule"].startswith("ERR:")]
        assert not crashed, (gate, crashed)


def test_parity_corpus_exercises_both_outcomes(outcomes):
    # Non-vacuity: the corpus must contain real acceptances with canonical strings and refusals.
    node, py = outcomes
    assert sum(1 for o in node if o["ok"]) >= 8 and sum(1 for o in node if not o["ok"]) >= 6
    assert all(o["canonical"] for o in node + py if o["ok"] and o["approved"])
    assert py[0]["canonical"] == '{"arguments":{"a":1},"id":1,"name":%s}' % json.dumps(DO_TOOL)
    # All four StrictJson rules and both seat/shape refusals are actually produced.
    produced = {o["rule"] for o in node if not o["ok"]}
    assert {"SJ-01", "SJ-02", "SJ-03", "SJ-04", "CALL-SHAPE", "SEAT-AS-01"} <= produced, produced


def test_depth_boundary_is_exactly_32_vs_33(outcomes):
    for gate, outs in (("node", outcomes[0]), ("py", outcomes[1])):
        assert outs[index_of("depth 32 envelope")]["ok"] is True, gate
        assert outs[index_of("depth 33 envelope")] == {"ok": False, "rule": "SJ-03"}, gate


def test_dropped_duplicate_value_depth_is_scanned_like_js(outcomes):
    # {"a":DEEP33,"a":1}: the dropped value is 33+ deep; python must say SJ-03 (not SJ-01).
    for gate, outs in (("node", outcomes[0]), ("py", outcomes[1])):
        assert outs[index_of("dropped DEEP33 then kept")] == {"ok": False, "rule": "SJ-03"}, gate
        assert outs[index_of("dropped depth 32")] == {"ok": False, "rule": "SJ-01"}, gate
