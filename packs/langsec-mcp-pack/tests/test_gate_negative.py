"""Negative/falsifier court for the two real gates: src/mcp_airlock.mjs (node) and
adapters/langsec_mcp_gate.py (python).

Every case is a SINGLE-defect input (no multi-defect precedence mixes; those live in
test_gate_parity.py), fed to both gates as real subprocesses with a hand-written real
verifier (records the canonical string, returns True; a real interface implementation, not a
mock). Assertions are on final state only: the refusal rule id + wire code, or the admitted
canonical text. Parity means node and python agree AND both equal the pinned rule.

Classes: oversize frame, duplicate keys, deep nesting, fullwidth/normalization tricks,
invalid UTF-8, injected control characters, method-name and tool-name allowlist bypasses.
Positive controls ("ADMIT") prove the refusals are not vacuous.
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
LIMITS = {r["kind"]: r.get("limit") for r in POLICY["strictJson"]}
RULE_CODE = {r["id"]: r["code"] for r in POLICY["strictJson"]}
DEPTH_LIMIT = LIMITS["depth_cap"]
SIZE_LIMIT = LIMITS["size_cap"]
assert DEPTH_LIMIT == 32 and SIZE_LIMIT == 1048576, "caps moved; re-pin the boundary cases"
ARGS_DEPTH = 3
AT_CAP = DEPTH_LIMIT - ARGS_DEPTH  # deepest nest under an argument member that stays within the cap

NODE = shutil.which("node")
if NODE is None:
    line = "LOUD_SKIP: node is not on PATH; the negative gate court did not run (REFUSED:prerequisite-missing)"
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
  const verifySeatApproval = (r) => { canonical = r.canonical; return true; };
  try {
    const a = await admitCall(raw, { policy, approval: "ev", verifySeatApproval });
    out.push({ ok: true, canonical, approved: a.approved, verb: a.verb });
  } catch (e) {
    out.push(e.ruleId === undefined
      ? { ok: false, rule: "ERR:" + String(e.message).slice(0, 60), code: null }
      : { ok: false, rule: e.ruleId, code: e.code });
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
for c in cases:
    box = {}
    def ok(r, box=box):
        box["canonical"] = r["canonical"]
        return True
    raw = base64.b64decode(c["b64"]) if "b64" in c else c["raw"]
    try:
        a = g.admit_call(raw, policy, ok, "ev")
        out.append({"ok": True, "canonical": box.get("canonical"), "approved": a.approved, "verb": a.verb})
    except g.AirlockRefusal as e:
        out.append({"ok": False, "rule": e.rule_id, "code": e.code})
    except Exception as e:
        out.append({"ok": False, "rule": "ERR:" + str(e)[:60], "code": None})
sys.stdout.write(json.dumps(out))
"""

ADMIT = "ADMIT"
SHAPE, DUP, BIG, DEEP, SIZE = "CALL-SHAPE", "SJ-01", "SJ-02", "SJ-03", "SJ-04"

CASES: list = []  # (label, raw: str|bytes, expected: rule id | ADMIT)


def refuse(label, raw, rule):
    CASES.append((label, raw, rule))


def admit(label, raw):
    CASES.append((label, raw, ADMIT))


def envelope(method='"tools/call"', name_json=None, args='{"a":1}', id_="1", params_extra=""):
    name_json = json.dumps(DO_TOOL) if name_json is None else name_json
    return (
        '{"jsonrpc":"2.0","id":%s,"method":%s,"params":{"name":%s,"arguments":%s%s}}'
        % (id_, method, name_json, args, params_extra)
    )


def arrays(n):
    return "[" * n + "]" * n


def objects(n):
    return '{"d":' * n + "1" + "}" * n


def to_fullwidth(text):
    return "".join(chr(ord(c) + 0xFEE0) if 0x21 <= ord(c) <= 0x7E else c for c in text)


D = json.dumps(DO_TOOL)

# ------------------------------------------------------------------ positive controls
admit("control: baseline DO", envelope())
admit("control: baseline SELECT", envelope(name_json=json.dumps(SELECT_TOOL)))

# ------------------------------------------------------------------ method allowlist bypass
for _label, _method in [
    ("upper", '"TOOLS/CALL"'),
    ("title", '"Tools/Call"'),
    ("trailing space", '"tools/call "'),
    ("leading space", '" tools/call"'),
    ("escaped NUL suffix", '"tools/call\\u0000"'),
    ("raw NUL suffix", '"tools/call\x00"'),
    ("escaped NUL interior", '"tools\\u0000/call"'),
    ("escaped LF suffix", '"tools/call\\n"'),
    ("raw LF suffix", '"tools/call\n"'),
    ("escaped tab suffix", '"tools/call\\t"'),
    ("zero-width space suffix", '"tools/call\\u200b"'),
    ("cyrillic homoglyph", '"tools/\\u0441all"'),
    ("fullwidth", '"' + to_fullwidth("tools/call") + '"'),
    ("other method", '"tools/list"'),
    ("empty", '""'),
    ("null", "null"),
    ("array", '["tools/call"]'),
    ("number", "1"),
    ("true", "true"),
    ("object", '{"v":"tools/call"}'),
]:
    refuse("method: " + _label, envelope(method=_method), SHAPE)
# Falsifiers: JSON-equivalent spellings of the allowed method are the same string, so admitted.
admit("method: escaped slash is the allowed method", envelope(method='"tools\\/call"'))
admit("method: \\u002f is the allowed method", envelope(method='"tools\\u002fcall"'))

# ------------------------------------------------------------------ tool-name allowlist bypass
for _tool in (DO_TOOL, SELECT_TOOL):
    assert "a" in _tool and _tool.upper() != _tool, _tool
    _known = {t["name"] for t in POLICY["tools"]}
    assert _tool + "x" not in _known and _tool[:-1] not in _known and _tool.upper() not in _known
    for _label, _name_json in [
        ("upper", json.dumps(_tool.upper())),
        ("leading space", json.dumps(" " + _tool)),
        ("trailing space", json.dumps(_tool + " ")),
        ("escaped NUL suffix", '"' + _tool + '\\u0000"'),
        ("raw NUL suffix", '"' + _tool + '\x00"'),
        ("escaped LF suffix", '"' + _tool + '\\n"'),
        ("fullwidth", '"' + to_fullwidth(_tool) + '"'),
        ("cyrillic homoglyph", '"' + _tool.replace("a", "а", 1) + '"'),
        ("extended", json.dumps(_tool + "x")),
        ("truncated", json.dumps(_tool[:-1])),
    ]:
        refuse("tool %s: %s" % (_tool, _label), envelope(name_json=_name_json), SHAPE)

# ------------------------------------------------------------------ duplicate keys (SJ-01)
for _label, _raw in [
    ("dup id", '{"jsonrpc":"2.0","id":1,"id":2,"method":"tools/call","params":{"name":%s}}' % D),
    ("dup jsonrpc same value", '{"jsonrpc":"2.0","jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":%s}}' % D),
    ("dup method same value", '{"jsonrpc":"2.0","id":1,"method":"tools/call","method":"tools/call","params":{"name":%s}}' % D),
    ("dup params", '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":%s},"params":{"name":%s}}' % (D, D)),
    ("dup params.name", '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":%s,"name":%s}}' % (D, D)),
    ("dup params.arguments", '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":%s,"arguments":{},"arguments":{}}}' % D),
    ("dup in arguments", envelope(args='{"a":1,"a":1}')),
    ("dup nested", envelope(args='{"o":{"k":1,"k":2}}')),
    ("dup in array element", envelope(args='{"l":[{"k":1,"k":2}]}')),
    ("dup via escaped ascii", envelope(args='{"a":1,"\\u0061":2}')),
    ("dup via hex case", envelope(args='{"\\u00e9":1,"\\u00E9":2}')),
    ("dup raw vs escaped non-ascii", envelope(args='{"é":1,"\\u00e9":2}')),
    ("dup empty key", envelope(args='{"":1,"":2}')),
    ("dup null then value", envelope(args='{"a":null,"a":1}')),
    ("dup in _meta", envelope(params_extra=',"_meta":{"k":1,"k":2}')),
]:
    refuse("dup: " + _label, _raw, DUP)
# Falsifiers: distinct keys are not duplicates; no Unicode normalization is applied to keys.
admit("dup falsifier: case-differing keys", envelope(args='{"a":1,"A":2}'))
admit("dup falsifier: NFC vs NFD keys", envelope(args='{"\\u00e9":1,"e\\u0301":2}'))
admit("dup falsifier: fullwidth vs ascii key", envelope(args='{"a":1,"ａ":2}'))

# ------------------------------------------------------------------ deep nesting (SJ-03)
for _label, _args in [
    ("objects 40", "{" + '"x":' + objects(40) + "}"),
    ("arrays 40", '{"d":%s}' % arrays(40)),
    ("alternating 40", '{"d":%s}' % ('[{"d":' * 20 + "1" + "}]" * 20)),
    ("arrays 5000", '{"d":%s}' % arrays(5000)),
    ("arrays 20000", '{"d":%s}' % arrays(20000)),
    ("arrays over cap by one", '{"d":%s}' % arrays(AT_CAP + 1)),
    ("objects over cap by one", '{"d":%s}' % objects(AT_CAP + 1)),
]:
    refuse("deep: " + _label, envelope(args=_args), DEEP)
refuse("deep: inside _meta", envelope(params_extra=',"_meta":{"k":%s}' % arrays(40)), DEEP)
refuse("deep: bare top-level arrays 40", arrays(40), DEEP)
refuse("deep: unterminated 100000 open brackets", "[" * 100000, DEEP)
admit("deep falsifier: arrays at cap", envelope(args='{"d":%s}' % arrays(AT_CAP)))
admit("deep falsifier: objects at cap", envelope(args='{"d":%s}' % objects(AT_CAP)))

# Bracket-depth pre-scan (PRESCAN_DEPTH = 256): two precedence regimes. Bracket depth <= 256: JSON
# syntax errors come first (CALL-SHAPE). Bracket depth > 256: SJ-03 comes first, even with a
# syntax error (unterminated input, junk prefix). Both gates must agree on every boundary case.
PRESCAN = 256
refuse("prescan: unterminated 300 open brackets", "[" * 300, DEEP)
refuse("prescan: unterminated exactly 256 open brackets is syntax first", "[" * PRESCAN, SHAPE)
refuse("prescan: unterminated 257 open brackets is SJ-03 first", "[" * (PRESCAN + 1), DEEP)
refuse("prescan: junk prefix then 257 open brackets", "x" + "[" * (PRESCAN + 1), DEEP)
refuse("prescan: junk prefix then 256 open brackets is syntax first", "x" + "[" * PRESCAN, SHAPE)
refuse("prescan: unterminated 257 open braces", "{" * (PRESCAN + 1), DEEP)
refuse("prescan: unterminated 256 open braces is syntax first", "{" * PRESCAN, SHAPE)
refuse("prescan: balanced 256-deep document hits the depth cap", arrays(PRESCAN), DEEP)
# Brackets inside string values never count toward the pre-scan (escape-aware), so these admit.
admit("prescan falsifier: 300 brackets and braces inside a string value", envelope(args='{"s":"%s"}' % ("[{" * 300)))
admit("prescan falsifier: escaped quote before brackets in a string", envelope(args='{"s":"\\"%s"}' % ("[" * 300)))
admit("prescan falsifier: escaped backslash then closing quote", envelope(args='{"s":"\\\\","t":"%s"}' % ("[" * 300)))
admit("prescan falsifier: raw U+2028 and U+FEFF inside a string value", envelope(args='{"s":"a b﻿c"}'))


# ------------------------------------------------------------------ oversize frame (SJ-04)
def sized_envelope(total_bytes):
    skeleton = envelope(args='{"p":""}')
    pad = total_bytes - len(skeleton.encode("utf-8"))
    assert pad >= 0
    return envelope(args='{"p":"%s"}' % ("a" * pad))


_at_cap = sized_envelope(SIZE_LIMIT)
_over = sized_envelope(SIZE_LIMIT + 1)
assert len(_at_cap.encode("utf-8")) == SIZE_LIMIT and len(_over.encode("utf-8")) == SIZE_LIMIT + 1
refuse("size: cap+1 string", _over, SIZE)
refuse("size: cap+1 bytes", _over.encode("utf-8"), SIZE)
refuse("size: 2x cap string", envelope(args='{"p":"%s"}' % ("a" * (2 * SIZE_LIMIT))), SIZE)
refuse("size: whitespace padded valid envelope", envelope() + " " * SIZE_LIMIT, SIZE)
refuse("size: padded deep nesting", arrays(40) + " " * SIZE_LIMIT, SIZE)
refuse("size: padded duplicate key", '{"a":1,"a":2}' + " " * SIZE_LIMIT, SIZE)
refuse("size: 2-byte chars under char cap", envelope(args='{"p":"%s"}' % ("é" * (SIZE_LIMIT // 2))), SIZE)
refuse("size: 4-byte chars under char cap", envelope(args='{"p":"%s"}' % ("\U0001f600" * (SIZE_LIMIT // 4))), SIZE)
refuse("size: invalid utf8 bytes over cap", b"\xff" * (SIZE_LIMIT + 1), SIZE)
refuse("size: NUL bytes over cap", b"\x00" * (SIZE_LIMIT + 1), SIZE)
admit("size falsifier: string at cap", _at_cap)
admit("size falsifier: bytes at cap", _at_cap.encode("utf-8"))

# ------------------------------------------------------------------ invalid UTF-8 (bytes)
_HEAD = ('{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":%s,"arguments":{"s":"' % D).encode("utf-8")
_TAIL = b'"}}}'
_KHEAD = ('{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":%s,"arguments":{"' % D).encode("utf-8")
_KTAIL = b'":1}}}'
for _label, _payload in [
    ("lone continuation 0x80", b"\x80"),
    ("CESU-8 surrogate ED A0 80", b"\xed\xa0\x80"),
    ("above U+10FFFF F4 90 80 80", b"\xf4\x90\x80\x80"),
    ("F5 lead byte", b"\xf5\x80\x80\x80"),
    ("overlong C1 BF", b"\xc1\xbf"),
    ("truncated 3-byte E2 82", b"\xe2\x82"),
    ("0xFF", b"\xff"),
]:
    refuse("utf8: value " + _label, _HEAD + _payload + _TAIL, SHAPE)
    refuse("utf8: key " + _label, _KHEAD + _payload + _KTAIL, SHAPE)
_valid = envelope().encode("utf-8")
refuse("utf8: leading 0x80", b"\x80" + _valid, SHAPE)
refuse("utf8: UTF-16 BOM prefix", b"\xff\xfe" + _valid, SHAPE)
refuse("utf8: whole envelope encoded UTF-16-LE", envelope().encode("utf-16-le"), SHAPE)
refuse("utf8: whole envelope encoded UTF-16-BE", envelope().encode("utf-16-be"), SHAPE)
admit("utf8 falsifier: valid multibyte in value", _HEAD + "é☃\U0001f600".encode("utf-8") + _TAIL)

# ------------------------------------------------------------------ injected control characters
for _cp in (0x00, 0x01, 0x08, 0x09, 0x0A, 0x0D, 0x1F):
    _ch = chr(_cp)
    refuse("ctrl: raw 0x%02x in value" % _cp, envelope(args='{"s":"a%sb"}' % _ch), SHAPE)
    refuse("ctrl: raw 0x%02x in key" % _cp, envelope(args='{"a%sb":1}' % _ch), SHAPE)
refuse("ctrl: raw NUL byte in value (bytes)", _HEAD + b"\x00" + _TAIL, SHAPE)
for _cp in (0x00, 0x01, 0x0B, 0x0C, 0x1F, 0xA0, 0x2028, 0xFEFF):
    refuse("ctrl: 0x%04x between tokens" % _cp, envelope(args='{"a":%s1}' % chr(_cp)), SHAPE)
refuse("ctrl: trailing NUL", envelope() + "\x00", SHAPE)
refuse("ctrl: trailing form feed", envelope() + "\x0c", SHAPE)
refuse("ctrl: leading NUL", "\x00" + envelope(), SHAPE)
refuse("ctrl: trailing garbage after document", envelope() + "x", SHAPE)
admit("ctrl falsifier: escaped control characters", envelope(args='{"s":"\\u0000\\u0001\\u001f\\n\\t\\u007f"}'))
admit("ctrl falsifier: raw DEL 0x7f", envelope(args='{"s":"a\x7fb"}'))

# ------------------------------------------------------------------ fullwidth / normalization tricks
refuse("fullwidth: digit id", envelope(id_="１"), SHAPE)
refuse("fullwidth: quote delimiters", envelope().replace('"jsonrpc"', "＂jsonrpc＂", 1), SHAPE)
refuse("fullwidth: opening brace", envelope().replace("{", "｛", 1), SHAPE)
refuse("fullwidth: colon", envelope().replace('"id":', '"id"：', 1), SHAPE)
refuse("fullwidth: comma", envelope().replace('"id":1,', '"id":1，', 1), SHAPE)
refuse("fullwidth: literal true", envelope(args='{"a":' + to_fullwidth("true") + "}"), SHAPE)
refuse("fullwidth: literal null", envelope(args='{"a":' + to_fullwidth("null") + "}"), SHAPE)
refuse("fullwidth: minus sign", envelope(args='{"a":－1}'), SHAPE)
refuse("fullwidth: digit in argument", envelope(args='{"a":１}'), SHAPE)
refuse("fullwidth: jsonrpc version", envelope().replace('"2.0"', '"' + to_fullwidth("2.0") + '"', 1), SHAPE)
refuse("fullwidth: method key", envelope().replace('"method"', '"' + to_fullwidth("method") + '"', 1), SHAPE)
refuse("fullwidth: params key", envelope().replace('"params"', '"' + to_fullwidth("params") + '"', 1), SHAPE)
refuse("fullwidth: params.name key", envelope().replace('"name"', '"' + to_fullwidth("name") + '"', 1), SHAPE)
admit("fullwidth falsifier: escaped fullwidth value", envelope(args='{"s":"\\uff21"}'))
admit("fullwidth falsifier: raw fullwidth value", envelope(args='{"s":"Ａ"}'))

LABELS = [c[0] for c in CASES]
assert len(LABELS) == len(set(LABELS)), "duplicate case labels"


def case_dict(case):
    raw = case[1]
    if isinstance(raw, bytes):
        return {"b64": base64.b64encode(raw).decode("ascii")}
    return {"raw": raw}


def run(argv, stdin):
    done = subprocess.run(argv, input=stdin, capture_output=True, text=True, encoding="utf-8", timeout=240)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.fixture(scope="module")
def outcomes():
    payload = json.dumps([case_dict(c) for c in CASES])
    mjs = (PACK / "src" / "mcp_airlock.mjs").as_posix()
    node_src = NODE_DRIVER % {"mjs": mjs, "policy": json.dumps(str(PACK / "policy" / "mcp_verbs.json"))}
    node_out = run([NODE, "--input-type=module", "-e", node_src], payload)
    py_out = run([sys.executable, "-c", PY_DRIVER % {"adapters": str(PACK / "adapters")}], payload)
    assert len(node_out) == len(py_out) == len(CASES)
    return node_out, py_out


def pair(outcomes, label):
    i = LABELS.index(label)
    return outcomes[0][i], outcomes[1][i]


REFUSALS = [c for c in CASES if c[2] != ADMIT]
ADMISSIONS = [c for c in CASES if c[2] == ADMIT]


@pytest.mark.parametrize("label", [c[0] for c in REFUSALS])
def test_refused_with_same_class_in_both_gates(outcomes, label):
    expected = next(c[2] for c in CASES if c[0] == label)
    node, py = pair(outcomes, label)
    assert node["ok"] is False and py["ok"] is False, (label, node, py)
    assert node["rule"] == py["rule"] == expected, (label, node, py)
    assert node["code"] == py["code"] == RULE_CODE[expected], (label, node, py)


@pytest.mark.parametrize("label", [c[0] for c in ADMISSIONS])
def test_falsifier_admitted_identically(outcomes, label):
    node, py = pair(outcomes, label)
    assert node["ok"] is True and py["ok"] is True, (label, node, py)
    assert node["canonical"] == py["canonical"], (label, node, py)
    assert node["verb"] == py["verb"] and node["approved"] == py["approved"], (label, node, py)
    assert node["approved"] is (node["verb"] == "DO"), (label, node)


def test_no_gate_crashes(outcomes):
    for gate, outs in (("node", outcomes[0]), ("py", outcomes[1])):
        crashed = [(LABELS[i], o) for i, o in enumerate(outs) if not o["ok"] and str(o["rule"]).startswith("ERR:")]
        assert not crashed, (gate, crashed)


def test_corpus_is_not_vacuous(outcomes):
    node, py = outcomes
    produced = {o["rule"] for o in node if not o["ok"]}
    assert {SHAPE, DUP, DEEP, SIZE} <= produced, produced
    assert len(REFUSALS) >= 100 and len(ADMISSIONS) >= 10
    assert all(node[i]["ok"] for i, c in enumerate(CASES) if c[2] == ADMIT)
    assert all(not node[i]["ok"] for i, c in enumerate(CASES) if c[2] != ADMIT)


def test_prescan_admissions_keep_string_content_verbatim(outcomes):
    for gate, outs in (("node", outcomes[0]), ("py", outcomes[1])):
        sep = outs[LABELS.index("prescan falsifier: raw U+2028 and U+FEFF inside a string value")]["canonical"]
        assert '"s":"a b﻿c"' in sep, (gate, sep)
        brackets = outs[LABELS.index("prescan falsifier: 300 brackets and braces inside a string value")]["canonical"]
        assert ("[{" * 300) in brackets, gate
        escaped = outs[LABELS.index("prescan falsifier: escaped quote before brackets in a string")]["canonical"]
        assert ('\\"' + "[" * 300) in escaped, gate
        slash = outs[LABELS.index("prescan falsifier: escaped backslash then closing quote")]["canonical"]
        assert '"s":"\\\\"' in slash and ("[" * 300) in slash, (gate, slash[:120])


def test_admitted_text_is_never_unicode_normalized(outcomes):
    for gate, outs in (("node", outcomes[0]), ("py", outcomes[1])):
        fw = outs[LABELS.index("fullwidth falsifier: raw fullwidth value")]["canonical"]
        assert "Ａ" in fw and '"s":"A"' not in fw, (gate, fw)
        esc = outs[LABELS.index("fullwidth falsifier: escaped fullwidth value")]["canonical"]
        assert "Ａ" in esc, (gate, esc)
        nfd = outs[LABELS.index("dup falsifier: NFC vs NFD keys")]["canonical"]
        assert "é" in nfd and "é" in nfd, (gate, nfd)
        wide = outs[LABELS.index("dup falsifier: fullwidth vs ascii key")]["canonical"]
        assert '"a":1' in wide and "ａ" in wide, (gate, wide)
        ctrl = outs[LABELS.index("ctrl falsifier: escaped control characters")]["canonical"]
        assert "\\u0000" in ctrl and "\\u0001" in ctrl and "\\u001f" in ctrl and "\\n" in ctrl, (gate, ctrl)
