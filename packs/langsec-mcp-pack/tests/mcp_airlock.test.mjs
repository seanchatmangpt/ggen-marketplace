// Chicago-style tests for the synced src/mcp_airlock.mjs and policy/mcp_verbs.json.
// Real module, real policy file, no mocks. Run: node --test packs/langsec-mcp-pack/tests
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import {
  AirlockRefusal,
  parseStrict,
  validateToolCall,
  loadPolicy,
  admitCall,
  relayEnvelope,
} from "../src/mcp_airlock.mjs";

const PACK = join(dirname(fileURLToPath(import.meta.url)), "..");
const POLICY_JSON = JSON.parse(readFileSync(join(PACK, "policy", "mcp_verbs.json"), "utf8"));
const POLICY = loadPolicy(POLICY_JSON);

const ENVELOPE = { code: "0xE502", name: "REFUSED_BAD_ENVELOPE" };
const SEAT = { code: "0xE503", name: "REFUSED_WITNESS_INVALID" };

function refusal(ruleId, expected) {
  return (e) => {
    assert.ok(e instanceof AirlockRefusal, `expected AirlockRefusal, got ${e}`);
    assert.equal(e.ruleId, ruleId);
    assert.equal(e.code, expected.code);
    assert.ok(e.message.startsWith(`${expected.name} [${ruleId}]`), e.message);
    return true;
  };
}

function toolsOfVerb(verb) {
  return POLICY_JSON.tools.filter((t) => t.verb === verb).map((t) => t.name);
}

function call(name, extra = {}) {
  return JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name, arguments: { a: 1 }, ...extra } });
}

const nestedArrays = (n) => "[".repeat(n) + "]".repeat(n);

// ---------------------------------------------------------------- parseStrict

test("parseStrict accepts a valid tools/call request", () => {
  const msg = parseStrict(call("fmam_ping"));
  const c = validateToolCall(msg);
  assert.equal(c.name, "fmam_ping");
  assert.equal(c.id, 1);
  assert.deepEqual(Object.assign({}, c.arguments), { a: 1 });
});

test("parseStrict refuses duplicate keys (SJ-01); distinct keys pass", () => {
  assert.throws(() => parseStrict('{"a":1,"a":2}'), refusal("SJ-01", ENVELOPE));
  assert.throws(() => parseStrict('{"o":{"k":1,"k":1}}'), refusal("SJ-01", ENVELOPE));
  assert.equal(parseStrict('{"a":1,"b":2}').b, 2);
});

test("__proto__/constructor/prototype keys never pollute and cannot reach a call", () => {
  // Observed behaviour: parseStrict builds null-prototype objects, so these are inert own keys.
  const parsed = parseStrict('{"__proto__":{"x":1},"constructor":2,"prototype":3}');
  assert.equal(Object.getPrototypeOf(parsed), null);
  assert.deepEqual(Object.keys(parsed).sort(), ["__proto__", "constructor", "prototype"]);
  assert.equal({}.x, undefined);
  assert.equal(Object.prototype.x, undefined);
  // Duplicated dangerous key is still a duplicate.
  assert.throws(() => parseStrict('{"__proto__":1,"__proto__":2}'), refusal("SJ-01", ENVELOPE));
  // In a tools/call envelope the shape validator refuses them as unexpected members.
  for (const key of ["__proto__", "constructor", "prototype"]) {
    const top = `{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"fmam_ping"},"${key}":1}`;
    assert.throws(() => validateToolCall(parseStrict(top)), refusal("CALL-SHAPE", ENVELOPE));
    const params = `{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"fmam_ping","${key}":1}}`;
    assert.throws(() => validateToolCall(parseStrict(params)), refusal("CALL-SHAPE", ENVELOPE));
  }
  // Falsifier: the same envelope without them is admitted by the shape validator.
  assert.equal(validateToolCall(parseStrict(call("fmam_ping"))).name, "fmam_ping");
});

test("parseStrict refuses integers beyond 2^53-1 (SJ-02); the boundary passes", () => {
  assert.throws(() => parseStrict("9007199254740992"), refusal("SJ-02", ENVELOPE));
  assert.throws(() => parseStrict("-9007199254740992"), refusal("SJ-02", ENVELOPE));
  assert.throws(() => parseStrict('{"n":123456789012345678901234567890}'), refusal("SJ-02", ENVELOPE));
  assert.throws(() => parseStrict("1e999"), refusal("SJ-02", ENVELOPE));
  assert.equal(parseStrict("9007199254740991"), 9007199254740991);
  assert.equal(parseStrict("-9007199254740991"), -9007199254740991);
  assert.equal(parseStrict("1.5"), 1.5);
});

test("parseStrict refuses NaN and Infinity literals (envelope)", () => {
  for (const lit of ["NaN", "Infinity", "-Infinity", '{"a":NaN}', "[Infinity]"]) {
    assert.throws(() => parseStrict(lit), refusal("CALL-SHAPE", ENVELOPE), lit);
  }
  assert.equal(parseStrict("[0]")[0], 0);
});

test("parseStrict refuses depth over 32 (SJ-03); depth 32 passes", () => {
  assert.throws(() => parseStrict(nestedArrays(33)), refusal("SJ-03", ENVELOPE));
  assert.throws(() => parseStrict('{"a":'.repeat(33) + "1" + "}".repeat(33)), refusal("SJ-03", ENVELOPE));
  assert.ok(Array.isArray(parseStrict(nestedArrays(32))));
});

test("parseStrict refuses size over 1048576 bytes (SJ-04); the cap itself passes", () => {
  const cap = 1048576;
  const atCap = '"' + "a".repeat(cap - 2) + '"';
  assert.equal(parseStrict(atCap).length, cap - 2);
  const over = '"' + "a".repeat(cap - 1) + '"';
  assert.throws(() => parseStrict(over), refusal("SJ-04", ENVELOPE));
  assert.throws(() => parseStrict(new TextEncoder().encode(over)), refusal("SJ-04", ENVELOPE));
  // Cap is in bytes, not characters: multibyte content over the byte cap is refused.
  const multibyte = '"' + "é".repeat(cap / 2) + '"';
  assert.throws(() => parseStrict(multibyte), refusal("SJ-04", ENVELOPE));
});

test("parseStrict refuses a BOM (string and bytes); BOM-less passes", () => {
  const BOM = String.fromCharCode(0xfeff);
  assert.throws(() => parseStrict(BOM + "{}"), refusal("CALL-SHAPE", ENVELOPE));
  // Interior BOM (between tokens) is not whitespace and is refused too.
  assert.throws(() => parseStrict('{"a":' + BOM + "1}"), refusal("CALL-SHAPE", ENVELOPE));
  const bytes = new Uint8Array([0xef, 0xbb, 0xbf, 0x7b, 0x7d]);
  assert.throws(() => parseStrict(bytes), refusal("CALL-SHAPE", ENVELOPE));
  assert.deepEqual(Object.keys(parseStrict(new Uint8Array([0x7b, 0x7d]))), []);
});

// ------------------------------------------------ parity: precedence and edges (E-mcpparity4)

const rawArgs = (argsJson) =>
  `{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"fmam_ping","arguments":${argsJson}}}`;

test("precedence: depth SJ-03, big int SJ-02, lone surrogate CALL-SHAPE, dup key SJ-01", () => {
  const deep = nestedArrays(33);
  assert.throws(() => parseStrict('{"a":1,"a":2,"n":9007199254740993}'), refusal("SJ-02", ENVELOPE));
  assert.throws(() => parseStrict(`{"a":1,"a":2,"d":${deep}}`), refusal("SJ-03", ENVELOPE));
  assert.throws(() => parseStrict('{"a":1,"a":2,"s":"\\ud800"}'), refusal("CALL-SHAPE", ENVELOPE));
  assert.throws(() => parseStrict('{"s":"\\ud800","n":9007199254740993}'), refusal("SJ-02", ENVELOPE));
  assert.throws(() => parseStrict(`{"n":9007199254740993,"d":${deep}}`), refusal("SJ-03", ENVELOPE));
  // Syntax errors outrank every deferred tier.
  assert.throws(() => parseStrict('{"a":1,"a":2,'), refusal("CALL-SHAPE", ENVELOPE));
  // Falsifier: a lone dup key alone is SJ-01.
  assert.throws(() => parseStrict('{"a":1,"a":2}'), refusal("SJ-01", ENVELOPE));
});

test("null _meta is refused; absent _meta and object _meta are admitted", async () => {
  const mk = (extra) => JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "fmam_ping", arguments: {}, ...extra } });
  await assert.rejects(admitCall(mk({ _meta: null }), { policy: POLICY }), refusal("CALL-SHAPE", ENVELOPE));
  assert.equal((await admitCall(mk({}), { policy: POLICY })).tool, "fmam_ping");
  assert.equal((await admitCall(mk({ _meta: {} }), { policy: POLICY })).tool, "fmam_ping");
});

test("lone surrogates refused: raw string input, escaped, and without relying on isWellFormed", () => {
  assert.throws(() => parseStrict('"\ud800"'), refusal("CALL-SHAPE", ENVELOPE));
  assert.throws(() => parseStrict('"\udc00"'), refusal("CALL-SHAPE", ENVELOPE));
  assert.throws(() => parseStrict('"\\udc00"'), refusal("CALL-SHAPE", ENVELOPE));
  assert.equal(parseStrict('"😀"'), "\u{1f600}");
  assert.equal(parseStrict('"\\ud83d\\ude00"'), "\u{1f600}");
  // Simulate Node < 20: remove isWellFormed, the manual scan must still refuse.
  const original = Object.getOwnPropertyDescriptor(String.prototype, "isWellFormed");
  try {
    delete String.prototype.isWellFormed;
    assert.equal(typeof "x".isWellFormed, "undefined");
    assert.throws(() => parseStrict('"\ud800"'), refusal("CALL-SHAPE", ENVELOPE));
    assert.throws(() => parseStrict('"a\udc00b"'), refusal("CALL-SHAPE", ENVELOPE));
    assert.equal(parseStrict('"😀"'), "\u{1f600}");
  } finally {
    if (original !== undefined) Object.defineProperty(String.prototype, "isWellFormed", original);
  }
});

test("number edges: -0, 1e21, big ints, 33-deep nesting", () => {
  assert.equal(parseStrict("-0"), 0);
  assert.throws(() => parseStrict("1e21"), refusal("SJ-02", ENVELOPE));
  assert.throws(() => parseStrict("9007199254740992"), refusal("SJ-02", ENVELOPE));
  assert.throws(() => parseStrict("-9007199254740993"), refusal("SJ-02", ENVELOPE));
  assert.equal(parseStrict("9007199254740991"), 9007199254740991);
  assert.throws(() => parseStrict(nestedArrays(33)), refusal("SJ-03", ENVELOPE));
});

test("admitCall refuses non-integer numbers for every verb, so relay never fails after admission", async () => {
  for (const verb of ["SELECT", "CONSTRUCT", "DO"]) {
    for (const name of toolsOfVerb(verb)) {
      const opts = { policy: POLICY, approval: "ev", verifySeatApproval: () => true };
      await assert.rejects(admitCall(rawArgs("{\"a\":1.5}").replace("fmam_ping", name), opts), refusal("CALL-SHAPE", ENVELOPE), name);
      const ok = await admitCall(rawArgs("{\"a\":1.0}").replace("fmam_ping", name), opts);
      assert.doesNotThrow(() => relayEnvelope(ok), name);
    }
  }
});

// ---------------------------------------------------------------- admitCall

const DO_TOOL = toolsOfVerb("DO")[0];

test("DO tool without a verifier is refused (0xE503); falsifier: with verifier it is admitted", async () => {
  const withEvidence = call(DO_TOOL, { _meta: { "langsec.dev/seat_approval": "ev" } });
  await assert.rejects(admitCall(withEvidence, { policy: POLICY }), refusal("SEAT-AS-01", SEAT));
  const ok = await admitCall(withEvidence, { policy: POLICY, verifySeatApproval: async () => true });
  assert.equal(ok.approved, true);
  assert.equal(ok.verb, "DO");
  assert.equal(ok.tool, DO_TOOL);
});

test("DO tool with verifier but no evidence is refused", async () => {
  await assert.rejects(
    admitCall(call(DO_TOOL), { policy: POLICY, verifySeatApproval: () => true }),
    refusal("SEAT-AS-01", SEAT),
  );
  // Falsifier: evidence supplied via options.approval admits.
  const ok = await admitCall(call(DO_TOOL), { policy: POLICY, approval: "ev", verifySeatApproval: () => true });
  assert.equal(ok.approved, true);
});

test("verifier verdict other than exactly true is refused", async () => {
  const meta = { _meta: { "langsec.dev/seat_approval": "ev" } };
  for (const verdict of [1, "yes", "true", {}, [], false, null, undefined]) {
    await assert.rejects(
      admitCall(call(DO_TOOL, meta), { policy: POLICY, verifySeatApproval: async () => verdict }),
      refusal("SEAT-AS-01", SEAT),
      `verdict ${String(verdict)}`,
    );
  }
  await assert.rejects(
    admitCall(call(DO_TOOL, meta), {
      policy: POLICY,
      verifySeatApproval: () => {
        throw new Error("boom");
      },
    }),
    refusal("SEAT-AS-01", SEAT),
  );
  // Falsifier: exactly true admits.
  const ok = await admitCall(call(DO_TOOL, meta), { policy: POLICY, verifySeatApproval: () => true });
  assert.equal(ok.approved, true);
});

test("every DO tool in the real policy needs approval; SELECT and CONSTRUCT never do", async () => {
  const meta = { _meta: { "langsec.dev/seat_approval": "ev" } };
  for (const name of toolsOfVerb("DO")) {
    await assert.rejects(admitCall(call(name, meta), { policy: POLICY }), refusal("SEAT-AS-01", SEAT), name);
    const ok = await admitCall(call(name, meta), { policy: POLICY, verifySeatApproval: () => true });
    assert.equal(ok.approved, true, name);
  }
  for (const verb of ["SELECT", "CONSTRUCT"]) {
    const names = toolsOfVerb(verb);
    assert.ok(names.length > 0, `policy has ${verb} tools`);
    for (const name of names) {
      // No verifier at all, and a hostile verifier that would refuse: both admit unapproved.
      const a = await admitCall(call(name), { policy: POLICY });
      assert.equal(a.approved, false, name);
      assert.equal(a.verb, verb, name);
      const b = await admitCall(call(name), { policy: POLICY, verifySeatApproval: () => false });
      assert.equal(b.approved, false, name);
    }
  }
});

test("unknown tool is refused; falsifier: a known tool of the same shape is admitted", async () => {
  await assert.rejects(admitCall(call("no_such_tool"), { policy: POLICY }), refusal("CALL-SHAPE", ENVELOPE));
  const ok = await admitCall(call("fmam_ping"), { policy: POLICY });
  assert.equal(ok.tool, "fmam_ping");
});

test("admitCall rejects malformed input before policy lookup", async () => {
  // An unbranded Map would HARD_CRASH if the policy were consulted first; malformed input must
  // be refused with its typed rule before that.
  const unbranded = { policy: new Map(POLICY) };
  await assert.rejects(admitCall('{"jsonrpc":"2.0","id":1,"id":2}', unbranded), refusal("SJ-01", ENVELOPE));
  await assert.rejects(
    admitCall(JSON.stringify({ jsonrpc: "1.0", id: 1, method: "tools/call", params: { name: "fmam_ping" } }), unbranded),
    refusal("CALL-SHAPE", ENVELOPE),
  );
  await assert.rejects(
    admitCall(JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list", params: { name: "fmam_ping" } }), unbranded),
    refusal("CALL-SHAPE", ENVELOPE),
  );
});

test("relayEnvelope drops _meta so seat evidence is not relayed upstream", async () => {
  const raw = call(DO_TOOL, { _meta: { "langsec.dev/seat_approval": "secret-ev" } });
  const admitted = await admitCall(raw, { policy: POLICY, verifySeatApproval: () => true });
  const relayed = relayEnvelope(admitted);
  assert.ok(!relayed.includes("secret-ev"));
  assert.ok(!relayed.includes("_meta"));
  assert.deepEqual(JSON.parse(relayed), {
    jsonrpc: "2.0",
    id: 1,
    method: "tools/call",
    params: { name: DO_TOOL, arguments: { a: 1 } },
  });
});

// ---------------------------------------------------------------- real policy file

test("policy file: every tool has exactly one valid verb; every DO tool requires seat approval", () => {
  const verbNames = POLICY_JSON.verbs.map((v) => v.name).sort();
  assert.deepEqual(verbNames, ["CONSTRUCT", "DO", "SELECT"]);
  assert.ok(POLICY_JSON.tools.length > 0);
  const seen = new Set();
  for (const tool of POLICY_JSON.tools) {
    assert.ok(!seen.has(tool.name), `duplicate tool ${tool.name}`);
    seen.add(tool.name);
    assert.equal(typeof tool.verb, "string", tool.name);
    assert.deepEqual(verbNames.filter((v) => v === tool.verb).length, 1, `${tool.name} verb ${tool.verb}`);
    if (tool.verb === "DO") assert.equal(tool.requiresSeatApproval, true, tool.name);
    else assert.equal(tool.requiresSeatApproval, false, tool.name);
  }
  assert.equal(POLICY.size, POLICY_JSON.tools.length);
  assert.ok(toolsOfVerb("DO").length > 0);
});

test("audit fixes: null evidence refused, approval bound to call id, unbranded Map refused", async () => {
  await assert.rejects(
    admitCall(call(DO_TOOL, { _meta: { "langsec.dev/seat_approval": null } }), { policy: POLICY, verifySeatApproval: () => true }),
    refusal("SEAT-AS-01", SEAT),
  );
  let seen;
  const raw = JSON.stringify({ jsonrpc: "2.0", id: 77, method: "tools/call", params: { name: DO_TOOL, arguments: { a: 1 } } });
  await admitCall(raw, { policy: POLICY, approval: "ev", verifySeatApproval: (req) => ((seen = req), true) });
  assert.equal(seen.canonical, `{"arguments":{"a":1},"id":77,"name":${JSON.stringify(DO_TOOL)}}`);
  assert.equal(seen.evidence, "ev");
  await assert.rejects(admitCall(call("fmam_ping"), { policy: new Map(POLICY) }), /HARD_CRASH/);
});

// A hand-written real implementation of the verifySeatApproval interface (not a mock): it
// recomputes sha256 over the canonical {id,name,arguments} and compares it to the evidence.
const sha256Verifier = (req) => createHash("sha256").update(req.canonical).digest("hex") === req.evidence;
const sha256Of = (s) => createHash("sha256").update(s).digest("hex");

test("real sha256 verifier binds approval to the canonical call (id, name, arguments)", async () => {
  const mk = (id, args) => JSON.stringify({ jsonrpc: "2.0", id, method: "tools/call", params: { name: DO_TOOL, arguments: args } });
  // Canonical form sorts keys at every level; the helper must too, or the evidence hashes the
  // insertion order ({"b":2,"a":1}) that the gate never produces.
  const sortKeys = (v) =>
    v !== null && typeof v === "object" && !Array.isArray(v)
      ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, sortKeys(v[k])]))
      : v;
  const canon = (id, args) => `{"arguments":${JSON.stringify(sortKeys(args))},"id":${id},"name":${JSON.stringify(DO_TOOL)}}`;
  const evidence = sha256Of(canon(5, { b: 2, a: 1 }));
  // Key order in the wire text does not matter: canonical form is sorted.
  const ok = await admitCall(mk(5, { b: 2, a: 1 }), { policy: POLICY, approval: evidence, verifySeatApproval: sha256Verifier });
  assert.equal(ok.approved, true);
  const reordered = '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":' + JSON.stringify(DO_TOOL) + ',"arguments":{"a":1,"b":2}}}';
  assert.equal((await admitCall(reordered, { policy: POLICY, approval: evidence, verifySeatApproval: sha256Verifier })).approved, true);
  // Replay against another id, other arguments, or garbage evidence is refused.
  for (const raw of [mk(6, { b: 2, a: 1 }), mk(5, { a: 1, b: 3 })]) {
    await assert.rejects(admitCall(raw, { policy: POLICY, approval: evidence, verifySeatApproval: sha256Verifier }), refusal("SEAT-AS-01", SEAT));
  }
  await assert.rejects(
    admitCall(mk(5, { b: 2, a: 1 }), { policy: POLICY, approval: "deadbeef", verifySeatApproval: sha256Verifier }),
    refusal("SEAT-AS-01", SEAT),
  );
});

test("policy: bundle-manifest (shares op 0x0804 with sans_io_step) and speculate are DO", () => {
  const byName = new Map(POLICY_JSON.tools.map((t) => [t.name, t]));
  for (const name of ["mcp__fmam__otp_bundle-manifest", "fmam_sans_io_step", "fmam_speculate"]) {
    assert.equal(byName.get(name).verb, "DO", name);
    assert.equal(byName.get(name).requiresSeatApproval, true, name);
  }
});

// ------------------------------------------------ omnibus F-mcpdepth: depth, size, bytes, seat

// The envelope puts `arguments` at depth 3, so k nested arrays under a member reach depth 3 + k.
const envelopeWithNest = (k, name = "fmam_ping") => rawArgs(`{"d":${nestedArrays(k)}}`).replace("fmam_ping", name);

test("whole-envelope depth boundary: 32 admitted, 33 refused SJ-03", async () => {
  const ok = await admitCall(envelopeWithNest(29), { policy: POLICY });
  assert.equal(ok.tool, "fmam_ping");
  await assert.rejects(admitCall(envelopeWithNest(30), { policy: POLICY }), refusal("SJ-03", ENVELOPE));
  // Same boundary through the bytes path.
  const bytes = new TextEncoder().encode(envelopeWithNest(30));
  await assert.rejects(admitCall(bytes, { policy: POLICY }), refusal("SJ-03", ENVELOPE));
});

test("duplicate-key dropped values are depth-scanned: depth over cap is SJ-03, not SJ-01", () => {
  const deep = nestedArrays(33);
  assert.throws(() => parseStrict(`{"a":${deep},"a":1}`), refusal("SJ-03", ENVELOPE));
  assert.throws(() => parseStrict(`{"a":1,"a":${deep}}`), refusal("SJ-03", ENVELOPE));
  // Inside an envelope: dropped value exactly at the cap is only a duplicate (SJ-01) ...
  assert.throws(() => parseStrict(rawArgs(`{"a":${nestedArrays(29)},"a":1}`)), refusal("SJ-01", ENVELOPE));
  // ... one level deeper is SJ-03.
  assert.throws(() => parseStrict(rawArgs(`{"a":${nestedArrays(30)},"a":1}`)), refusal("SJ-03", ENVELOPE));
  assert.throws(() => parseStrict(rawArgs(`{"o":{"a":${nestedArrays(28)},"a":1}}`)), refusal("SJ-01", ENVELOPE));
  assert.throws(() => parseStrict(rawArgs(`{"o":{"a":${nestedArrays(29)},"a":1}}`)), refusal("SJ-03", ENVELOPE));
  // Dropped values still carry surrogate and big-int tiers.
  assert.throws(() => parseStrict('{"a":"\\ud800","a":1}'), refusal("CALL-SHAPE", ENVELOPE));
  assert.throws(() => parseStrict('{"a":9007199254740993,"a":1}'), refusal("SJ-02", ENVELOPE));
});

test("SJ-04 through admitCall: string and bytes over the cap refused before any parse", async () => {
  const cap = 1048576;
  const skeleton = rawArgs('{"p":""}');
  const atCap = rawArgs(`{"p":"${"a".repeat(cap - skeleton.length)}"}`);
  assert.equal(new TextEncoder().encode(atCap).length, cap);
  assert.equal((await admitCall(atCap, { policy: POLICY })).tool, "fmam_ping");
  const over = rawArgs(`{"p":"${"a".repeat(cap - skeleton.length + 1)}"}`);
  await assert.rejects(admitCall(over, { policy: POLICY }), refusal("SJ-04", ENVELOPE));
  await assert.rejects(admitCall(new TextEncoder().encode(over), { policy: POLICY }), refusal("SJ-04", ENVELOPE));
  // Oversize precedes the encoding check: invalid UTF-8 over the cap is SJ-04, not CALL-SHAPE.
  await assert.rejects(admitCall(new Uint8Array(cap + 1).fill(0xff), { policy: POLICY }), refusal("SJ-04", ENVELOPE));
});

test("bytes input: valid admitted; invalid, overlong, truncated UTF-8, BOM and empty are CALL-SHAPE", async () => {
  const valid = new TextEncoder().encode(call("fmam_ping"));
  assert.equal((await admitCall(valid, { policy: POLICY })).tool, "fmam_ping");
  const bad = [
    Uint8Array.from([0xff, 0xfe, ...valid]),
    Uint8Array.from([0xc0, 0xaf]),
    Uint8Array.from([...valid.slice(0, -1), 0xc3]),
    Uint8Array.from([0xef, 0xbb, 0xbf, ...valid]),
    new Uint8Array(0),
  ];
  for (const b of bad) {
    await assert.rejects(admitCall(b, { policy: POLICY }), refusal("CALL-SHAPE", ENVELOPE));
  }
  await assert.rejects(admitCall("", { policy: POLICY }), refusal("CALL-SHAPE", ENVELOPE));
  // Non-string, non-bytes input is a typed refusal, never a crash.
  for (const odd of [undefined, null, 42, {}, []]) {
    await assert.rejects(admitCall(odd, { policy: POLICY }), refusal("CALL-SHAPE", ENVELOPE));
  }
});

test("seat denial paths: missing verifier, missing evidence, throwing (sync and async), non-true verdicts", async () => {
  const withMeta = call(DO_TOOL, { _meta: { "langsec.dev/seat_approval": "ev" } });
  await assert.rejects(admitCall(withMeta, { policy: POLICY }), refusal("SEAT-AS-01", SEAT));
  await assert.rejects(admitCall(call(DO_TOOL), { policy: POLICY, verifySeatApproval: () => true }), refusal("SEAT-AS-01", SEAT));
  await assert.rejects(admitCall(call(DO_TOOL), { policy: POLICY }), refusal("SEAT-AS-01", SEAT));
  await assert.rejects(
    admitCall(withMeta, { policy: POLICY, verifySeatApproval: async () => { throw new Error("async boom"); } }),
    refusal("SEAT-AS-01", SEAT),
  );
  await assert.rejects(
    admitCall(withMeta, { policy: POLICY, verifySeatApproval: () => Promise.reject(new Error("rejected")) }),
    refusal("SEAT-AS-01", SEAT),
  );
  // A thrown non-Error value is still a typed refusal.
  await assert.rejects(
    admitCall(withMeta, { policy: POLICY, verifySeatApproval: () => { throw "str"; } }),
    refusal("SEAT-AS-01", SEAT),
  );
  // A verifier that is not a function is "none supplied".
  await assert.rejects(admitCall(withMeta, { policy: POLICY, verifySeatApproval: true }), refusal("SEAT-AS-01", SEAT));
  for (const verdict of [false, 0, 1, "true", null, undefined, {}, []]) {
    await assert.rejects(
      admitCall(withMeta, { policy: POLICY, verifySeatApproval: () => verdict }),
      refusal("SEAT-AS-01", SEAT),
      String(verdict),
    );
  }
  assert.equal((await admitCall(withMeta, { policy: POLICY, verifySeatApproval: () => true })).approved, true);
});

test("SELECT and CONSTRUCT tools: admitted unapproved, verifier never consulted, seat evidence ignored", async () => {
  for (const verb of ["SELECT", "CONSTRUCT"]) {
    const names = toolsOfVerb(verb);
    assert.ok(names.length > 0, verb);
    for (const name of names) {
      let consulted = 0;
      const verifySeatApproval = () => { consulted += 1; return false; };
      const a = await admitCall(call(name, { _meta: { "langsec.dev/seat_approval": "ev" } }), { policy: POLICY, approval: "ev", verifySeatApproval });
      assert.equal(a.approved, false, name);
      assert.equal(a.verb, verb, name);
      assert.equal(consulted, 0, name);
      assert.ok(relayEnvelope(a).includes(name), name);
    }
  }
});

test("loadPolicy hard-crashes on law violations (falsifiers for the policy invariants)", () => {
  const base = { tools: [{ name: "t", verb: "SELECT", requiresSeatApproval: false }] };
  assert.equal(loadPolicy(base).size, 1);
  assert.throws(() => loadPolicy({ tools: [{ name: "t", verb: "DO", requiresSeatApproval: false }] }), /HARD_CRASH/);
  assert.throws(() => loadPolicy({ tools: [{ name: "t", verb: "DO" }] }), /HARD_CRASH/);
  assert.throws(() => loadPolicy({ tools: [{ name: "t", verb: "YOLO", requiresSeatApproval: false }] }), /HARD_CRASH/);
  assert.throws(
    () => loadPolicy({ tools: [base.tools[0], { name: "t", verb: "CONSTRUCT", requiresSeatApproval: false }] }),
    /HARD_CRASH/,
  );
});
