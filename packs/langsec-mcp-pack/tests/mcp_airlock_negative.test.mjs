// Negative/falsifier court for src/mcp_airlock.mjs, mirrored case-for-case with
// tests/test_gate_negative.py. Every case is a single-defect input. Each case is (1) run
// in-process through the real admitCall with a hand-written real verifier (records the canonical
// text, returns true; a real interface implementation, not a mock) and pinned to its refusal
// rule id + wire code, and (2) run through the real Python gate (adapters/langsec_mcp_gate.py,
// spawned as a subprocess) to assert the SAME refusal class / same admitted canonical text.
// No mocks. Run: node --test tests
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { AirlockRefusal, admitCall, loadPolicy } from "../src/mcp_airlock.mjs";

const PACK = join(dirname(fileURLToPath(import.meta.url)), "..");
const POLICY_JSON = JSON.parse(readFileSync(join(PACK, "policy", "mcp_verbs.json"), "utf8"));
const POLICY = loadPolicy(POLICY_JSON);
const DO_TOOL = POLICY_JSON.tools.find((t) => t.verb === "DO").name;
const SELECT_TOOL = POLICY_JSON.tools.find((t) => t.verb === "SELECT").name;
const RULE_CODE = Object.fromEntries(POLICY_JSON.strictJson.map((r) => [r.id, r.code]));
const limit = (kind) => POLICY_JSON.strictJson.find((r) => r.kind === kind).limit;
const DEPTH_LIMIT = limit("depth_cap");
const SIZE_LIMIT = limit("size_cap");
assert.equal(DEPTH_LIMIT, 32, "depth cap moved; re-pin the boundary cases");
assert.equal(SIZE_LIMIT, 1048576, "size cap moved; re-pin the boundary cases");
const AT_CAP = DEPTH_LIMIT - 3; // deepest nest under an argument member that stays within the cap

const ADMIT = "ADMIT";
const SHAPE = "CALL-SHAPE";
const DUP = "SJ-01";
const DEEP = "SJ-03";
const SIZE = "SJ-04";

const enc = new TextEncoder();
const bytes = (...parts) => {
  const chunks = parts.map((p) => (typeof p === "string" ? enc.encode(p) : Uint8Array.from(p)));
  const out = new Uint8Array(chunks.reduce((n, c) => n + c.length, 0));
  let at = 0;
  for (const c of chunks) { out.set(c, at); at += c.length; }
  return out;
};

const CASES = []; // { label, raw: string|Uint8Array, expected: rule id | ADMIT }
const refuse = (label, raw, expected) => CASES.push({ label, raw, expected });
const admit = (label, raw) => CASES.push({ label, raw, expected: ADMIT });

function envelope({ method = '"tools/call"', nameJson = JSON.stringify(DO_TOOL), args = '{"a":1}', id = "1", paramsExtra = "" } = {}) {
  return `{"jsonrpc":"2.0","id":${id},"method":${method},"params":{"name":${nameJson},"arguments":${args}${paramsExtra}}}`;
}
const arrays = (n) => "[".repeat(n) + "]".repeat(n);
const objects = (n) => '{"d":'.repeat(n) + "1" + "}".repeat(n);
const toFullwidth = (s) => Array.from(s, (c) => {
  const cp = c.codePointAt(0);
  return cp >= 0x21 && cp <= 0x7e ? String.fromCodePoint(cp + 0xfee0) : c;
}).join("");
const D = JSON.stringify(DO_TOOL);

// ------------------------------------------------------------------ positive controls
admit("control: baseline DO", envelope());
admit("control: baseline SELECT", envelope({ nameJson: JSON.stringify(SELECT_TOOL) }));

// ------------------------------------------------------------------ method allowlist bypass
for (const [label, method] of [
  ["upper", '"TOOLS/CALL"'],
  ["title", '"Tools/Call"'],
  ["trailing space", '"tools/call "'],
  ["leading space", '" tools/call"'],
  ["escaped NUL suffix", '"tools/call\\u0000"'],
  ["raw NUL suffix", '"tools/call\x00"'],
  ["escaped NUL interior", '"tools\\u0000/call"'],
  ["escaped LF suffix", '"tools/call\\n"'],
  ["raw LF suffix", '"tools/call\n"'],
  ["escaped tab suffix", '"tools/call\\t"'],
  ["zero-width space suffix", '"tools/call\\u200b"'],
  ["cyrillic homoglyph", '"tools/\\u0441all"'],
  ["fullwidth", '"' + toFullwidth("tools/call") + '"'],
  ["other method", '"tools/list"'],
  ["empty", '""'],
  ["null", "null"],
  ["array", '["tools/call"]'],
  ["number", "1"],
  ["true", "true"],
  ["object", '{"v":"tools/call"}'],
]) {
  refuse("method: " + label, envelope({ method }), SHAPE);
}
admit("method: escaped slash is the allowed method", envelope({ method: '"tools\\/call"' }));
admit("method: \\u002f is the allowed method", envelope({ method: '"tools\\u002fcall"' }));

// ------------------------------------------------------------------ tool-name allowlist bypass
const KNOWN = new Set(POLICY_JSON.tools.map((t) => t.name));
for (const tool of [DO_TOOL, SELECT_TOOL]) {
  assert.ok(tool.includes("a") && tool.toUpperCase() !== tool, tool);
  assert.ok(!KNOWN.has(tool + "x") && !KNOWN.has(tool.slice(0, -1)) && !KNOWN.has(tool.toUpperCase()));
  for (const [label, nameJson] of [
    ["upper", JSON.stringify(tool.toUpperCase())],
    ["leading space", JSON.stringify(" " + tool)],
    ["trailing space", JSON.stringify(tool + " ")],
    ["escaped NUL suffix", '"' + tool + '\\u0000"'],
    ["raw NUL suffix", '"' + tool + '\x00"'],
    ["escaped LF suffix", '"' + tool + '\\n"'],
    ["fullwidth", '"' + toFullwidth(tool) + '"'],
    ["cyrillic homoglyph", '"' + tool.replace("a", "а") + '"'],
    ["extended", JSON.stringify(tool + "x")],
    ["truncated", JSON.stringify(tool.slice(0, -1))],
  ]) {
    refuse(`tool ${tool}: ${label}`, envelope({ nameJson }), SHAPE);
  }
}

// ------------------------------------------------------------------ duplicate keys (SJ-01)
for (const [label, raw] of [
  ["dup id", `{"jsonrpc":"2.0","id":1,"id":2,"method":"tools/call","params":{"name":${D}}}`],
  ["dup jsonrpc same value", `{"jsonrpc":"2.0","jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":${D}}}`],
  ["dup method same value", `{"jsonrpc":"2.0","id":1,"method":"tools/call","method":"tools/call","params":{"name":${D}}}`],
  ["dup params", `{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":${D}},"params":{"name":${D}}}`],
  ["dup params.name", `{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":${D},"name":${D}}}`],
  ["dup params.arguments", `{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":${D},"arguments":{},"arguments":{}}}`],
  ["dup in arguments", envelope({ args: '{"a":1,"a":1}' })],
  ["dup nested", envelope({ args: '{"o":{"k":1,"k":2}}' })],
  ["dup in array element", envelope({ args: '{"l":[{"k":1,"k":2}]}' })],
  ["dup via escaped ascii", envelope({ args: '{"a":1,"\\u0061":2}' })],
  ["dup via hex case", envelope({ args: '{"\\u00e9":1,"\\u00E9":2}' })],
  ["dup raw vs escaped non-ascii", envelope({ args: '{"é":1,"\\u00e9":2}' })],
  ["dup empty key", envelope({ args: '{"":1,"":2}' })],
  ["dup null then value", envelope({ args: '{"a":null,"a":1}' })],
  ["dup in _meta", envelope({ paramsExtra: ',"_meta":{"k":1,"k":2}' })],
]) {
  refuse("dup: " + label, raw, DUP);
}
admit("dup falsifier: case-differing keys", envelope({ args: '{"a":1,"A":2}' }));
admit("dup falsifier: NFC vs NFD keys", envelope({ args: '{"\\u00e9":1,"e\\u0301":2}' }));
admit("dup falsifier: fullwidth vs ascii key", envelope({ args: '{"a":1,"ａ":2}' }));

// ------------------------------------------------------------------ deep nesting (SJ-03)
for (const [label, args] of [
  ["objects 40", '{"x":' + objects(40) + "}"],
  ["arrays 40", `{"d":${arrays(40)}}`],
  ["alternating 40", `{"d":${'[{"d":'.repeat(20) + "1" + "}]".repeat(20)}}`],
  ["arrays 5000", `{"d":${arrays(5000)}}`],
  ["arrays 20000", `{"d":${arrays(20000)}}`],
  ["arrays over cap by one", `{"d":${arrays(AT_CAP + 1)}}`],
  ["objects over cap by one", `{"d":${objects(AT_CAP + 1)}}`],
]) {
  refuse("deep: " + label, envelope({ args }), DEEP);
}
refuse("deep: inside _meta", envelope({ paramsExtra: `,"_meta":{"k":${arrays(40)}}` }), DEEP);
refuse("deep: bare top-level arrays 40", arrays(40), DEEP);
refuse("deep: unterminated 100000 open brackets", "[".repeat(100000), DEEP);
admit("deep falsifier: arrays at cap", envelope({ args: `{"d":${arrays(AT_CAP)}}` }));
admit("deep falsifier: objects at cap", envelope({ args: `{"d":${objects(AT_CAP)}}` }));

// Bracket-depth pre-scan (PRESCAN_DEPTH = 256): two precedence regimes. Bracket depth <= 256: JSON
// syntax errors come first (CALL-SHAPE). Bracket depth > 256: SJ-03 comes first, even with a
// syntax error (unterminated input, junk prefix). Both gates must agree on every boundary case.
const PRESCAN = 256;
refuse("prescan: unterminated 300 open brackets", "[".repeat(300), DEEP);
refuse("prescan: unterminated exactly 256 open brackets is syntax first", "[".repeat(PRESCAN), SHAPE);
refuse("prescan: unterminated 257 open brackets is SJ-03 first", "[".repeat(PRESCAN + 1), DEEP);
refuse("prescan: junk prefix then 257 open brackets", "x" + "[".repeat(PRESCAN + 1), DEEP);
refuse("prescan: junk prefix then 256 open brackets is syntax first", "x" + "[".repeat(PRESCAN), SHAPE);
refuse("prescan: unterminated 257 open braces", "{".repeat(PRESCAN + 1), DEEP);
refuse("prescan: unterminated 256 open braces is syntax first", "{".repeat(PRESCAN), SHAPE);
refuse("prescan: balanced 256-deep document hits the depth cap", arrays(PRESCAN), DEEP);
// Brackets inside string values never count toward the pre-scan (escape-aware), so these admit.
admit("prescan falsifier: 300 brackets and braces inside a string value", envelope({ args: `{"s":"${"[{".repeat(300)}"}` }));
admit("prescan falsifier: escaped quote before brackets in a string", envelope({ args: `{"s":"\\"${"[".repeat(300)}"}` }));
admit("prescan falsifier: escaped backslash then closing quote", envelope({ args: `{"s":"\\\\","t":"${"[".repeat(300)}"}` }));
admit("prescan falsifier: raw U+2028 and U+FEFF inside a string value", envelope({ args: '{"s":"a b﻿c"}' }));

// ------------------------------------------------------------------ oversize frame (SJ-04)
function sizedEnvelope(total) {
  const skeleton = envelope({ args: '{"p":""}' });
  const pad = total - enc.encode(skeleton).length;
  assert.ok(pad >= 0);
  return envelope({ args: `{"p":"${"a".repeat(pad)}"}` });
}
const atCap = sizedEnvelope(SIZE_LIMIT);
const over = sizedEnvelope(SIZE_LIMIT + 1);
assert.equal(enc.encode(atCap).length, SIZE_LIMIT);
assert.equal(enc.encode(over).length, SIZE_LIMIT + 1);
refuse("size: cap+1 string", over, SIZE);
refuse("size: cap+1 bytes", enc.encode(over), SIZE);
refuse("size: 2x cap string", envelope({ args: `{"p":"${"a".repeat(2 * SIZE_LIMIT)}"}` }), SIZE);
refuse("size: whitespace padded valid envelope", envelope() + " ".repeat(SIZE_LIMIT), SIZE);
refuse("size: padded deep nesting", arrays(40) + " ".repeat(SIZE_LIMIT), SIZE);
refuse("size: padded duplicate key", '{"a":1,"a":2}' + " ".repeat(SIZE_LIMIT), SIZE);
refuse("size: 2-byte chars under char cap", envelope({ args: `{"p":"${"é".repeat(SIZE_LIMIT / 2)}"}` }), SIZE);
refuse("size: 4-byte chars under char cap", envelope({ args: `{"p":"${"\u{1f600}".repeat(SIZE_LIMIT / 4)}"}` }), SIZE);
refuse("size: invalid utf8 bytes over cap", new Uint8Array(SIZE_LIMIT + 1).fill(0xff), SIZE);
refuse("size: NUL bytes over cap", new Uint8Array(SIZE_LIMIT + 1), SIZE);
admit("size falsifier: string at cap", atCap);
admit("size falsifier: bytes at cap", enc.encode(atCap));

// ------------------------------------------------------------------ invalid UTF-8 (bytes)
const HEAD = `{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":${D},"arguments":{"s":"`;
const TAIL = '"}}}';
const KHEAD = `{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":${D},"arguments":{"`;
const KTAIL = '":1}}}';
for (const [label, payload] of [
  ["lone continuation 0x80", [0x80]],
  ["CESU-8 surrogate ED A0 80", [0xed, 0xa0, 0x80]],
  ["above U+10FFFF F4 90 80 80", [0xf4, 0x90, 0x80, 0x80]],
  ["F5 lead byte", [0xf5, 0x80, 0x80, 0x80]],
  ["overlong C1 BF", [0xc1, 0xbf]],
  ["truncated 3-byte E2 82", [0xe2, 0x82]],
  ["0xFF", [0xff]],
]) {
  refuse("utf8: value " + label, bytes(HEAD, payload, TAIL), SHAPE);
  refuse("utf8: key " + label, bytes(KHEAD, payload, KTAIL), SHAPE);
}
const validBytes = enc.encode(envelope());
refuse("utf8: leading 0x80", bytes([0x80], validBytes), SHAPE);
refuse("utf8: UTF-16 BOM prefix", bytes([0xff, 0xfe], validBytes), SHAPE);
const utf16 = (text, bigEndian) => {
  const out = new Uint8Array(text.length * 2);
  for (let i = 0; i < text.length; i += 1) {
    const u = text.charCodeAt(i);
    out[2 * i + (bigEndian ? 0 : 1)] = u >> 8;
    out[2 * i + (bigEndian ? 1 : 0)] = u & 0xff;
  }
  return out;
};
refuse("utf8: whole envelope encoded UTF-16-LE", utf16(envelope(), false), SHAPE);
refuse("utf8: whole envelope encoded UTF-16-BE", utf16(envelope(), true), SHAPE);
admit("utf8 falsifier: valid multibyte in value", bytes(HEAD, "é☃\u{1f600}", TAIL));

// ------------------------------------------------------------------ injected control characters
for (const cp of [0x00, 0x01, 0x08, 0x09, 0x0a, 0x0d, 0x1f]) {
  const ch = String.fromCharCode(cp);
  const hex = cp.toString(16).padStart(2, "0");
  refuse(`ctrl: raw 0x${hex} in value`, envelope({ args: `{"s":"a${ch}b"}` }), SHAPE);
  refuse(`ctrl: raw 0x${hex} in key`, envelope({ args: `{"a${ch}b":1}` }), SHAPE);
}
refuse("ctrl: raw NUL byte in value (bytes)", bytes(HEAD, [0x00], TAIL), SHAPE);
for (const cp of [0x00, 0x01, 0x0b, 0x0c, 0x1f, 0xa0, 0x2028, 0xfeff]) {
  refuse(`ctrl: 0x${cp.toString(16).padStart(4, "0")} between tokens`, envelope({ args: `{"a":${String.fromCharCode(cp)}1}` }), SHAPE);
}
refuse("ctrl: trailing NUL", envelope() + "\x00", SHAPE);
refuse("ctrl: trailing form feed", envelope() + "\x0c", SHAPE);
refuse("ctrl: leading NUL", "\x00" + envelope(), SHAPE);
refuse("ctrl: trailing garbage after document", envelope() + "x", SHAPE);
admit("ctrl falsifier: escaped control characters", envelope({ args: '{"s":"\\u0000\\u0001\\u001f\\n\\t\\u007f"}' }));
admit("ctrl falsifier: raw DEL 0x7f", envelope({ args: '{"s":"a\x7fb"}' }));

// ------------------------------------------------------------------ fullwidth / normalization tricks
refuse("fullwidth: digit id", envelope({ id: "１" }), SHAPE);
refuse("fullwidth: quote delimiters", envelope().replace('"jsonrpc"', "＂jsonrpc＂"), SHAPE);
refuse("fullwidth: opening brace", envelope().replace("{", "｛"), SHAPE);
refuse("fullwidth: colon", envelope().replace('"id":', '"id"：'), SHAPE);
refuse("fullwidth: comma", envelope().replace('"id":1,', '"id":1，'), SHAPE);
refuse("fullwidth: literal true", envelope({ args: '{"a":' + toFullwidth("true") + "}" }), SHAPE);
refuse("fullwidth: literal null", envelope({ args: '{"a":' + toFullwidth("null") + "}" }), SHAPE);
refuse("fullwidth: minus sign", envelope({ args: '{"a":－1}' }), SHAPE);
refuse("fullwidth: digit in argument", envelope({ args: '{"a":１}' }), SHAPE);
refuse("fullwidth: jsonrpc version", envelope().replace('"2.0"', '"' + toFullwidth("2.0") + '"'), SHAPE);
refuse("fullwidth: method key", envelope().replace('"method"', '"' + toFullwidth("method") + '"'), SHAPE);
refuse("fullwidth: params key", envelope().replace('"params"', '"' + toFullwidth("params") + '"'), SHAPE);
refuse("fullwidth: params.name key", envelope().replace('"name"', '"' + toFullwidth("name") + '"'), SHAPE);
admit("fullwidth falsifier: escaped fullwidth value", envelope({ args: '{"s":"\\uff21"}' }));
admit("fullwidth falsifier: raw fullwidth value", envelope({ args: '{"s":"Ａ"}' }));

const labels = CASES.map((c) => c.label);
assert.equal(new Set(labels).size, labels.length, "duplicate case labels");

// ------------------------------------------------------------------ run the real gates
async function runNode(raw) {
  let canonical = null;
  const verifySeatApproval = (r) => { canonical = r.canonical; return true; };
  try {
    const a = await admitCall(raw, { policy: POLICY, approval: "ev", verifySeatApproval });
    return { ok: true, canonical, approved: a.approved, verb: a.verb };
  } catch (e) {
    if (!(e instanceof AirlockRefusal)) return { ok: false, rule: "ERR:" + String(e && e.message).slice(0, 60), code: null };
    return { ok: false, rule: e.ruleId, code: e.code };
  }
}

const nodeOutcomes = [];
for (const c of CASES) nodeOutcomes.push(await runNode(c.raw));

const PY_DRIVER = String.raw`
import base64, json, sys
sys.path.insert(0, __ADAPTERS__)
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
`;

function runPython() {
  const python = process.env.PYTHON === undefined ? "python3" : process.env.PYTHON;
  const driver = PY_DRIVER.replace("__ADAPTERS__", JSON.stringify(join(PACK, "adapters")));
  const payload = JSON.stringify(CASES.map((c) => (
    typeof c.raw === "string" ? { raw: c.raw } : { b64: Buffer.from(c.raw).toString("base64") }
  )));
  const done = spawnSync(python, ["-c", driver], { input: payload, encoding: "utf8", maxBuffer: 1 << 28, timeout: 240000 });
  if (done.error !== undefined) {
    throw new Error(`REFUSED:prerequisite-missing python interpreter ${python} did not run: ${done.error.message}`);
  }
  assert.equal(done.status, 0, done.stderr);
  return JSON.parse(done.stdout);
}
const pyOutcomes = runPython();
assert.equal(pyOutcomes.length, CASES.length);

// ------------------------------------------------------------------ assertions
test("no gate crashes on any case", () => {
  const nodeCrashed = nodeOutcomes.map((o, i) => [labels[i], o]).filter(([, o]) => !o.ok && String(o.rule).startsWith("ERR:"));
  const pyCrashed = pyOutcomes.map((o, i) => [labels[i], o]).filter(([, o]) => !o.ok && String(o.rule).startsWith("ERR:"));
  assert.deepEqual(nodeCrashed, []);
  assert.deepEqual(pyCrashed, []);
});

for (const [i, c] of CASES.entries()) {
  if (c.expected === ADMIT) {
    test(`falsifier admitted identically: ${c.label}`, () => {
      const n = nodeOutcomes[i];
      const p = pyOutcomes[i];
      assert.equal(n.ok, true, JSON.stringify(n));
      assert.equal(p.ok, true, JSON.stringify(p));
      assert.equal(n.canonical, p.canonical);
      assert.equal(n.verb, p.verb);
      assert.equal(n.approved, p.approved);
      assert.equal(n.approved, n.verb === "DO");
    });
  } else {
    test(`refused with the same class in both gates: ${c.label}`, () => {
      const n = nodeOutcomes[i];
      const p = pyOutcomes[i];
      assert.equal(n.ok, false, JSON.stringify(n));
      assert.equal(p.ok, false, JSON.stringify(p));
      assert.equal(n.rule, c.expected);
      assert.equal(p.rule, c.expected);
      assert.equal(n.code, RULE_CODE[c.expected]);
      assert.equal(p.code, RULE_CODE[c.expected]);
    });
  }
}

test("corpus is not vacuous: every rule class is produced and every admission is real", () => {
  const produced = new Set(nodeOutcomes.filter((o) => !o.ok).map((o) => o.rule));
  for (const rule of [SHAPE, DUP, DEEP, SIZE]) assert.ok(produced.has(rule), rule);
  assert.ok(CASES.filter((c) => c.expected !== ADMIT).length >= 100);
  assert.ok(CASES.filter((c) => c.expected === ADMIT).length >= 10);
});

test("pre-scan admissions keep string content verbatim in both gates", () => {
  const at = (label, outs) => outs[labels.indexOf(label)].canonical;
  for (const outs of [nodeOutcomes, pyOutcomes]) {
    assert.ok(at("prescan falsifier: raw U+2028 and U+FEFF inside a string value", outs).includes('"s":"a b﻿c"'));
    assert.ok(at("prescan falsifier: 300 brackets and braces inside a string value", outs).includes("[{".repeat(300)));
    assert.ok(at("prescan falsifier: escaped quote before brackets in a string", outs).includes('\\"' + "[".repeat(300)));
    const slash = at("prescan falsifier: escaped backslash then closing quote", outs);
    assert.ok(slash.includes('"s":"\\\\"') && slash.includes("[".repeat(300)), slash.slice(0, 120));
  }
});

test("admitted text is never Unicode-normalized or control-unescaped", () => {
  const at = (label, outs) => outs[labels.indexOf(label)].canonical;
  for (const outs of [nodeOutcomes, pyOutcomes]) {
    const fw = at("fullwidth falsifier: raw fullwidth value", outs);
    assert.ok(fw.includes("Ａ") && !fw.includes('"s":"A"'), fw);
    assert.ok(at("fullwidth falsifier: escaped fullwidth value", outs).includes("Ａ"));
    const nfd = at("dup falsifier: NFC vs NFD keys", outs);
    assert.ok(nfd.includes("é") && nfd.includes("é"), nfd);
    const wide = at("dup falsifier: fullwidth vs ascii key", outs);
    assert.ok(wide.includes('"a":1') && wide.includes("ａ"), wide);
    const ctrl = at("ctrl falsifier: escaped control characters", outs);
    for (const piece of ["\\u0000", "\\u0001", "\\u001f", "\\n"]) assert.ok(ctrl.includes(piece), ctrl);
  }
});
