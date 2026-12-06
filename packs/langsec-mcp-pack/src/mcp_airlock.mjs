// Projected by ggen from langsec-mcp-pack (ontology.ttl). Do not hand-edit.
// StrictJson airlock and SELECT/CONSTRUCT/DO admission for MCP tools/call requests.
//
// Law: SELECT != CONSTRUCT != DO. Every DO tool call is relayed only after a Seat
// AS-01 passkey approval, bound to the canonical call, verifies. A missing
// verifier, missing evidence, a throwing verifier or any verdict other than `true` refuses.

export const STRICT_JSON_RULES = Object.freeze([
  Object.freeze({ id: "CALL-SHAPE", kind: "call_shape", limit: null, code: "0xE502", name: "REFUSED_BAD_ENVELOPE" }),
  Object.freeze({ id: "SJ-01", kind: "duplicate_keys", limit: null, code: "0xE502", name: "REFUSED_BAD_ENVELOPE" }),
  Object.freeze({ id: "SJ-02", kind: "big_ints", limit: 9007199254740991, code: "0xE502", name: "REFUSED_BAD_ENVELOPE" }),
  Object.freeze({ id: "SJ-03", kind: "depth_cap", limit: 32, code: "0xE502", name: "REFUSED_BAD_ENVELOPE" }),
  Object.freeze({ id: "SJ-04", kind: "size_cap", limit: 1048576, code: "0xE502", name: "REFUSED_BAD_ENVELOPE" }),
]);

export const VERB_CLASSES = Object.freeze([
  Object.freeze({ name: "SELECT", rank: 1 }),
  Object.freeze({ name: "CONSTRUCT", rank: 2 }),
  Object.freeze({ name: "DO", rank: 3 }),
]);

export const SEAT_CONTROL = Object.freeze({
  verb: "DO",
  seat: "AS-01",
  approval: "passkey",
  metaKey: "langsec.dev/seat_approval",
  code: "0xE503",
  name: "REFUSED_WITNESS_INVALID",
});

export const CALL_SHAPE = Object.freeze({
  jsonrpc: "2.0",
  method: "tools/call",
});

export const CALL_FIELDS = Object.freeze([
  Object.freeze({ name: "id", required: true }),
  Object.freeze({ name: "jsonrpc", required: true }),
  Object.freeze({ name: "method", required: true }),
  Object.freeze({ name: "params", required: true }),
  Object.freeze({ name: "params._meta", required: false }),
  Object.freeze({ name: "params.arguments", required: false }),
  Object.freeze({ name: "params.name", required: true }),
]);

export const SEAT_APPROVAL_META_KEY = SEAT_CONTROL.metaKey;

function requireRule(kind) {
  const found = STRICT_JSON_RULES.filter((rule) => rule.kind === kind);
  if (found.length !== 1) {
    throw new Error(`HARD_CRASH: airlock ontology must carry exactly one ${kind} rule, found ${found.length}`);
  }
  return found[0];
}

function requireLimit(rule) {
  if (!Number.isSafeInteger(rule.limit) || rule.limit <= 0) {
    throw new Error(`HARD_CRASH: airlock rule ${rule.id} (${rule.kind}) has no positive integer limit`);
  }
  return rule.limit;
}

const DUP_RULE = requireRule("duplicate_keys");
const BIGINT_RULE = requireRule("big_ints");
const DEPTH_RULE = requireRule("depth_cap");
const SIZE_RULE = requireRule("size_cap");
const BIGINT_LIMIT = requireLimit(BIGINT_RULE);
const BIGINT_LIMIT_BI = BigInt(BIGINT_LIMIT);
const DEPTH_LIMIT = requireLimit(DEPTH_RULE);
const SIZE_LIMIT = requireLimit(SIZE_RULE);
const PRESCAN_DEPTH = 256; // same bound as the Python gate's pre-scan

// Structural (non-StrictJson) refusals carry their own ontology rule (kind call_shape).
const SHAPE_RULE_DEF = requireRule("call_shape");
const SHAPE_RULE = Object.freeze({ id: SHAPE_RULE_DEF.id, code: SHAPE_RULE_DEF.code, name: SHAPE_RULE_DEF.name });
const SEAT_RULE = Object.freeze({ id: "SEAT-" + SEAT_CONTROL.seat, code: SEAT_CONTROL.code, name: SEAT_CONTROL.name });

export class AirlockRefusal extends Error {
  constructor(rule, detail) {
    super(`${rule.name} [${rule.id}] ${detail}`);
    this.name = "AirlockRefusal";
    this.code = rule.code;
    this.ruleId = rule.id;
    this.detail = detail;
  }
}

const NUMBER_RE = /-?(?:0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?/y;

// Manual lone-surrogate scan: the fallback when String.prototype.isWellFormed is absent (Node < 20).
function hasLoneSurrogate(s) {
  for (let i = 0; i < s.length; i += 1) {
    const c = s.charCodeAt(i);
    if (c >= 0xd800 && c <= 0xdbff) {
      const d = i + 1 < s.length ? s.charCodeAt(i + 1) : 0;
      if (d >= 0xdc00 && d <= 0xdfff) i += 1;
      else return true;
    } else if (c >= 0xdc00 && c <= 0xdfff) {
      return true;
    }
  }
  return false;
}

/**
 * Strict JSON parse: size cap, depth cap, duplicate keys, big integers, no non-finite numbers.
 *
 * Refusal precedence (identical in the Python gate): size cap (SJ-04) and input encoding first;
 * then JSON syntax errors (CALL-SHAPE); then, for syntactically valid input, the first violated
 * tier in this fixed order: depth (SJ-03), big integer (SJ-02), lone-surrogate escape
 * (CALL-SHAPE), duplicate key (SJ-01), float request id (CALL-SHAPE).
 *
 * Two regimes (iterative bracket-depth pre-scan, bound 256): bracket depth <= 256 is syntax first
 * (CALL-SHAPE before SJ-03); bracket depth > 256 is SJ-03 first, even with a syntax error present.
 */
export function parseStrict(input) {
  let text;
  let byteLength;
  if (typeof input === "string") {
    if (typeof input.isWellFormed === "function" && !input.isWellFormed()) {
      throw new AirlockRefusal(SHAPE_RULE, "input contains a lone surrogate");
    }
    if (typeof input.isWellFormed !== "function" && hasLoneSurrogate(input)) {
      throw new AirlockRefusal(SHAPE_RULE, "input contains a lone surrogate");
    }
    text = input;
    byteLength = new TextEncoder().encode(input).length;
  } else if (input instanceof Uint8Array) {
    byteLength = input.length;
  } else {
    throw new AirlockRefusal(SHAPE_RULE, "input must be a string or Uint8Array");
  }
  if (byteLength > SIZE_LIMIT) {
    throw new AirlockRefusal(SIZE_RULE, `${byteLength} bytes exceeds the ${SIZE_LIMIT} byte cap`);
  }
  if (text === undefined) {
    try {
      text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(input);
    } catch {
      throw new AirlockRefusal(SHAPE_RULE, "input is not valid UTF-8");
    }
  }

  // Iterative pre-scan (no recursion): nesting far above the cap is SJ-03 before any recursive
  // parse, so unterminated pathological input classifies identically to the Python gate.
  {
    let d = 0;
    let inString = false;
    let escaped = false;
    for (let i = 0; i < text.length; i += 1) {
      const c = text.charCodeAt(i);
      if (inString) {
        if (escaped) escaped = false;
        else if (c === 0x5c) escaped = true;
        else if (c === 0x22) inString = false;
      } else if (c === 0x22) {
        inString = true;
      } else if (c === 0x7b || c === 0x5b) {
        d += 1;
        if (d > PRESCAN_DEPTH) throw new AirlockRefusal(DEPTH_RULE, `nesting exceeds depth ${DEPTH_LIMIT}`);
      } else if ((c === 0x7d || c === 0x5d) && d > 0) {
        d -= 1;
      }
    }
  }

  let pos = 0;
  let lastNumberWasFloat = false;
  const violations = new Map();
  const record = (tier, rule, detail) => {
    if (!violations.has(tier)) violations.set(tier, { rule, detail });
  };
  const fail = (detail) => {
    throw new AirlockRefusal(SHAPE_RULE, `${detail} at offset ${pos}`);
  };
  const skipWs = () => {
    while (pos < text.length) {
      const c = text.charCodeAt(pos);
      if (c === 0x20 || c === 0x09 || c === 0x0a || c === 0x0d) pos += 1;
      else break;
    }
  };
  const readHex4 = () => {
    const digits = text.slice(pos + 1, pos + 5);
    if (!/^[0-9a-fA-F]+$/.test(digits) || digits.length !== 4) fail("bad \\u escape");
    pos += 4;
    return Number.parseInt(digits, 16);
  };

  const parseString = () => {
    pos += 1;
    let out = "";
    for (;;) {
      if (pos >= text.length) fail("unterminated string");
      const code = text.charCodeAt(pos);
      if (code === 0x22) {
        pos += 1;
        return out;
      }
      if (code < 0x20) fail("control character in string");
      if (code === 0x5c) {
        pos += 1;
        const esc = text[pos];
        switch (esc) {
          case '"': out += '"'; break;
          case "\\": out += "\\"; break;
          case "/": out += "/"; break;
          case "b": out += "\b"; break;
          case "f": out += "\f"; break;
          case "n": out += "\n"; break;
          case "r": out += "\r"; break;
          case "t": out += "\t"; break;
          case "u": {
            const unit = readHex4();
            if (unit >= 0xd800 && unit <= 0xdbff) {
              if (text[pos + 1] !== "\\" || text[pos + 2] !== "u") {
                record(3, SHAPE_RULE, "string contains a lone surrogate");
              } else {
                pos += 2;
                const low = readHex4();
                if (low < 0xdc00 || low > 0xdfff) record(3, SHAPE_RULE, "string contains a lone surrogate");
                else out += String.fromCharCode(unit, low);
              }
            } else if (unit >= 0xdc00 && unit <= 0xdfff) {
              record(3, SHAPE_RULE, "string contains a lone surrogate");
            } else {
              out += String.fromCharCode(unit);
            }
            break;
          }
          default:
            fail("invalid escape");
        }
        pos += 1;
        continue;
      }
      out += text[pos];
      pos += 1;
    }
  };

  const parseNumber = () => {
    NUMBER_RE.lastIndex = pos;
    const m = NUMBER_RE.exec(text);
    if (m === null) fail("invalid number");
    const token = m[0];
    pos += token.length;
    if (m[1] === undefined && m[2] === undefined) {
      const big = BigInt(token);
      if (big > BIGINT_LIMIT_BI || big < -BIGINT_LIMIT_BI) {
        record(2, BIGINT_RULE, `integer ${token} exceeds magnitude ${BIGINT_LIMIT}`);
        return 0;
      }
      return Number(big);
    }
    lastNumberWasFloat = true;
    const value = Number(token);
    if (!Number.isFinite(value)) {
      record(2, BIGINT_RULE, `number ${token} is not finite`);
      return 0;
    }
    if (Number.isInteger(value) && Math.abs(value) > BIGINT_LIMIT) {
      record(2, BIGINT_RULE, `number ${token} is an integer beyond magnitude ${BIGINT_LIMIT}`);
      return 0;
    }
    return value;
  };

  const parseValue = (depth) => {
    skipWs();
    if (pos >= text.length) fail("unexpected end of input");
    const c = text[pos];
    if (c === "{") return parseObject(depth + 1);
    if (c === "[") return parseArray(depth + 1);
    if (c === '"') return parseString();
    if (c === "-" || (c >= "0" && c <= "9")) return parseNumber();
    if (text.startsWith("true", pos)) { pos += 4; return true; }
    if (text.startsWith("false", pos)) { pos += 5; return false; }
    if (text.startsWith("null", pos)) { pos += 4; return null; }
    return fail(`unexpected character ${JSON.stringify(c)}`);
  };

  const parseObject = (depth) => {
    if (depth > DEPTH_LIMIT) {
      record(1, DEPTH_RULE, `nesting exceeds depth ${DEPTH_LIMIT}`);
    }
    pos += 1;
    const obj = Object.create(null);
    skipWs();
    if (text[pos] === "}") {
      pos += 1;
      return obj;
    }
    for (;;) {
      skipWs();
      if (text[pos] !== '"') fail("object key must be a string");
      const key = parseString();
      if (Object.hasOwn(obj, key)) {
        record(4, DUP_RULE, `duplicate key ${JSON.stringify(key)}`);
      }
      skipWs();
      if (text[pos] !== ":") fail("expected ':'");
      pos += 1;
      lastNumberWasFloat = false;
      obj[key] = parseValue(depth);
      // The request id must be an integer literal or a string (Python rejects float ids too).
      if (depth === 1 && key === "id" && typeof obj[key] === "number" && lastNumberWasFloat) {
        record(5, SHAPE_RULE, "id must be an integer literal, not a float token");
      }
      skipWs();
      if (text[pos] === ",") { pos += 1; continue; }
      if (text[pos] === "}") { pos += 1; return obj; }
      fail("expected ',' or '}'");
    }
  };

  const parseArray = (depth) => {
    if (depth > DEPTH_LIMIT) {
      record(1, DEPTH_RULE, `nesting exceeds depth ${DEPTH_LIMIT}`);
    }
    pos += 1;
    const arr = [];
    skipWs();
    if (text[pos] === "]") {
      pos += 1;
      return arr;
    }
    for (;;) {
      arr.push(parseValue(depth));
      skipWs();
      if (text[pos] === ",") { pos += 1; continue; }
      if (text[pos] === "]") { pos += 1; return arr; }
      fail("expected ',' or ']'");
    }
  };

  let value;
  try {
    value = parseValue(0);
  } catch (error) {
    // Stack exhaustion on pathological nesting is a depth-cap violation (Python: RecursionError).
    if (error instanceof RangeError) throw new AirlockRefusal(DEPTH_RULE, "nesting exceeds the interpreter recursion limit");
    throw error;
  }
  skipWs();
  if (pos !== text.length) fail("trailing data after the JSON value");
  for (const tier of [1, 2, 3, 4, 5]) {
    const v = violations.get(tier);
    if (v !== undefined) throw new AirlockRefusal(v.rule, v.detail);
  }
  return value;
}

// Code point order (Python's str order); the default sort is UTF-16 unit order and diverges.
function compareCodePoints(a, b) {
  const x = Array.from(a);
  const y = Array.from(b);
  const n = Math.min(x.length, y.length);
  for (let i = 0; i < n; i += 1) {
    const d = x[i].codePointAt(0) - y[i].codePointAt(0);
    if (d !== 0) return d;
  }
  return x.length - y.length;
}

/**
 * Deterministic JSON: object keys sorted by code point, no whitespace. Numbers must be
 * integer-valued (typed CALL-SHAPE refusal otherwise), so JS and Python text is byte-identical.
 */
export function canonicalJson(value) {
  if (typeof value === "number" && !Number.isInteger(value)) {
    throw new AirlockRefusal(SHAPE_RULE, "canonical call carries a non-integer-valued number");
  }
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + value.map(canonicalJson).join(",") + "]";
  const keys = Object.keys(value);
  const byCodePoint = keys.slice().sort(compareCodePoints);
  const byUtf16 = keys.slice().sort();
  // Code point order (Python, Rust) and UTF-16 unit order (RFC 8785, default JS sort) disagree when
  // astral and high-BMP keys mix; the canonical text would then differ across runtimes, so refuse.
  if (byCodePoint.some((k, i) => k !== byUtf16[i])) {
    throw new AirlockRefusal(SHAPE_RULE, "canonical call has object keys whose code point order differs from UTF-16 order");
  }
  const members = byCodePoint.map((k) => JSON.stringify(k) + ":" + canonicalJson(value[k]));
  return "{" + members.join(",") + "}";
}

const isPlainObject = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

/** Validate the JSON-RPC 2.0 tools/call shape declared by the ontology. */
export function validateToolCall(msg) {
  const shapeFail = (detail) => {
    throw new AirlockRefusal(SHAPE_RULE, detail);
  };
  if (!isPlainObject(msg)) shapeFail("request must be a JSON object");
  const topNames = CALL_FIELDS.filter((f) => !f.name.includes(".")).map((f) => f.name);
  for (const key of Object.keys(msg)) {
    if (!topNames.includes(key)) shapeFail(`unexpected top-level member ${JSON.stringify(key)}`);
  }
  if (msg.jsonrpc !== CALL_SHAPE.jsonrpc) shapeFail(`jsonrpc must be ${JSON.stringify(CALL_SHAPE.jsonrpc)}`);
  if (msg.method !== CALL_SHAPE.method) shapeFail(`method must be ${JSON.stringify(CALL_SHAPE.method)}`);
  if (!(typeof msg.id === "string" || Number.isSafeInteger(msg.id))) {
    shapeFail("id must be a string or a safe integer");
  }
  if (!isPlainObject(msg.params)) shapeFail("params must be an object");
  const paramNames = CALL_FIELDS.filter((f) => f.name.startsWith("params.")).map((f) => f.name.slice(7));
  for (const key of Object.keys(msg.params)) {
    if (!paramNames.includes(key)) shapeFail(`unexpected params member ${JSON.stringify(key)}`);
  }
  for (const field of CALL_FIELDS) {
    if (!field.required) continue;
    const present = field.name.startsWith("params.")
      ? msg.params[field.name.slice(7)] !== undefined
      : msg[field.name] !== undefined;
    if (!present) shapeFail(`required member ${field.name} is missing`);
  }
  const name = msg.params.name;
  if (typeof name !== "string" || name.length === 0) shapeFail("params.name must be a non-empty string");
  const args = msg.params.arguments === undefined ? Object.create(null) : msg.params.arguments;
  if (!isPlainObject(args)) shapeFail("params.arguments must be an object");
  const meta = msg.params._meta;
  // An explicit null _meta is refused (isPlainObject(null) is false); Python refuses it too.
  if (meta !== undefined && !isPlainObject(meta)) shapeFail("params._meta must be an object");
  return Object.freeze({ id: msg.id, name, arguments: args, meta });
}

// Brand: only Maps minted by loadPolicy() are accepted by admitCall (a hand-built Map is not).
const POLICY_BRAND = new WeakSet();

/** Build the verb policy map from policy/mcp_verbs.json; hard-crashes on any law violation. */
export function loadPolicy(policy) {
  if (policy === null || typeof policy !== "object" || !Array.isArray(policy.tools)) {
    throw new Error("HARD_CRASH: policy.tools is missing");
  }
  const verbNames = VERB_CLASSES.map((v) => v.name);
  const byName = new Map();
  for (const tool of policy.tools) {
    if (byName.has(tool.name)) throw new Error(`HARD_CRASH: duplicate tool ${tool.name}`);
    if (!verbNames.includes(tool.verb)) throw new Error(`HARD_CRASH: tool ${tool.name} has unknown verb ${tool.verb}`);
    if (tool.verb === SEAT_CONTROL.verb && tool.requiresSeatApproval !== true) {
      throw new Error(`HARD_CRASH: ${SEAT_CONTROL.verb} tool ${tool.name} lacks requiresSeatApproval`);
    }
    byName.set(tool.name, Object.freeze(Object.assign({}, tool)));
  }
  POLICY_BRAND.add(byName);
  return byName;
}

/**
 * Admit one raw tools/call request.
 * Resolves to { id, tool, verb, arguments, approved }; rejects with AirlockRefusal.
 * verifySeatApproval({ seat, approval, tool, canonical, evidence }) must resolve to exactly true.
 * canonical = canonicalJson({ id, name, arguments }): the approval is bound to this call id.
 */
export async function admitCall(raw, options) {
  const opts = options === undefined ? {} : options;
  // Malformed input is refused with its typed rule before the policy is consulted.
  const call = validateToolCall(parseStrict(raw));
  if (!(opts.policy instanceof Map) || !POLICY_BRAND.has(opts.policy)) {
    throw new Error("HARD_CRASH: admitCall requires a policy built by loadPolicy()");
  }
  const entry = opts.policy.get(call.name);
  if (entry === undefined) {
    throw new AirlockRefusal(SHAPE_RULE, `tool ${JSON.stringify(call.name)} is not in the verb policy`);
  }
  // Every verb: a call whose canonical form cannot be built (non-integer number, key-order
  // ambiguity) is refused here, so nothing admitted can fail relayEnvelope later (Python parity).
  const canonical = canonicalJson({ id: call.id, name: call.name, arguments: call.arguments });
  let approved = false;
  if (entry.verb === SEAT_CONTROL.verb) {
    if (typeof opts.verifySeatApproval !== "function") {
      throw new AirlockRefusal(SEAT_RULE, `${call.name} needs a seat approval verifier; none supplied`);
    }
    // null and undefined both mean "no explicit approval" (Python's None), falling back to _meta.
    const evidence = opts.approval !== undefined && opts.approval !== null
      ? opts.approval
      : (call.meta === undefined ? undefined : call.meta[SEAT_APPROVAL_META_KEY]);
    if (evidence === undefined || evidence === null) {
      throw new AirlockRefusal(SEAT_RULE, `${call.name} needs ${SEAT_CONTROL.seat} ${SEAT_CONTROL.approval} approval evidence`);
    }
    let verdict;
    try {
      verdict = await opts.verifySeatApproval(Object.freeze({
        seat: SEAT_CONTROL.seat,
        approval: SEAT_CONTROL.approval,
        tool: call.name,
        canonical,
        evidence,
      }));
    } catch (error) {
      throw new AirlockRefusal(SEAT_RULE, `seat approval verifier threw: ${error instanceof Error ? error.message : String(error)}`);
    }
    if (verdict !== true) {
      throw new AirlockRefusal(SEAT_RULE, `seat approval for ${call.name} did not verify`);
    }
    approved = true;
  }
  return Object.freeze({ id: call.id, tool: call.name, verb: entry.verb, arguments: call.arguments, approved });
}

/** The exact JSON-RPC text relayed upstream for an admitted call (no _meta, canonical order). */
export function relayEnvelope(admitted) {
  return canonicalJson({
    jsonrpc: CALL_SHAPE.jsonrpc,
    id: admitted.id,
    method: CALL_SHAPE.method,
    params: { name: admitted.tool, arguments: admitted.arguments },
  });
}
