// Chicago-style refusal-ladder tests for the synced node/seat_verifier.mjs (real module, real state;
// verifyAssertion is the module's documented caller-supplied seam). If the module is absent this
// suite FAILS (never skips, never passes vacuously): run `ggen sync run --skip-ea-admission` in the pack.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const modPath = join(here, "..", "node", "seat_verifier.mjs");

test("synced node/seat_verifier.mjs is present", () => {
  assert.ok(
    existsSync(modPath),
    `${modPath} absent: run 'ggen sync run --skip-ea-admission' in the pack to generate it`,
  );
});

const m = existsSync(modPath) ? await import(pathToFileURL(modPath).href) : null;
const must = () => assert.ok(m, "verifier module absent; run 'ggen sync run --skip-ea-admission'");

const hex = (c) => c.repeat(64);
const ACTION = "otp.spawn_actor";
const NONCE = hex("1");
const NULLIFIER = hex("c");
const CRED = hex("d");

function receipt(over = {}) {
  return {
    seatId: "AS-01",
    assertionDigest: hex("a"),
    nonce: NONCE,
    action: ACTION,
    leaseNullifier: NULLIFIER,
    credentialId: CRED,
    ...over,
  };
}
function req(rcpt = receipt()) {
  return { action: ACTION, nonce: NONCE, receipt: rcpt };
}

test("valid approval is admitted and consumes the nonce", () => {
  must();
  const state = m.createState({ verifyAssertion: () => true });
  const r = m.verifyActuation(req(), state);
  assert.equal(r.ok, true);
  assert.equal(r.status, 0);
  assert.equal(r.admitted, true);
  assert.equal(r.seatId, "AS-01");
  assert.equal(state.replaySet.has(NONCE), true);
});

test("burned lease nullifier is refused 0xE50A and nonce is not consumed", () => {
  must();
  const state = m.createState({ burned: [NULLIFIER], verifyAssertion: () => true });
  const r = m.verifyActuation(req(), state);
  assert.equal(r.ok, false);
  assert.equal(r.status, 0xe50a);
  assert.equal(state.replaySet.size, 0);
  // a different nullifier on the same seat id is admitted: burn is keyed on leaseNullifier
  const ok = m.verifyActuation(req(receipt({ leaseNullifier: hex("e") })), state);
  assert.equal(ok.ok, true);
});

test("burned set is not keyed by seatId", () => {
  must();
  const state = m.createState({ burned: ["AS-01"], verifyAssertion: () => true });
  assert.equal(m.verifyActuation(req(), state).ok, true);
});

test("revoked credentialId is refused 0xE50A, keyed per slot not per assertion digest", () => {
  must();
  const state = m.createState({ revoked: [CRED], verifyAssertion: () => true });
  const r = m.verifyActuation(req(), state);
  assert.equal(r.ok, false);
  assert.equal(r.status, 0xe50a);
  assert.equal(state.replaySet.size, 0);
  // a different credential id is admitted by the same state
  const ok = m.verifyActuation(req(receipt({ credentialId: hex("f") })), state);
  assert.equal(ok.ok, true);
  // revoking by assertion digest has no effect
  const byDigest = m.createState({ revoked: [hex("a")], verifyAssertion: () => true });
  assert.equal(m.verifyActuation(req(), byDigest).ok, true);
});

test("receipt schema carries leaseNullifier and credentialId", () => {
  must();
  assert.ok(m.REQUIRED_RECEIPT_FIELDS.includes("leaseNullifier"));
  assert.ok(m.REQUIRED_RECEIPT_FIELDS.includes("credentialId"));
});

test("every STEP_ORDER step refuses with a defined REFUSAL key and order is unique", () => {
  must();
  assert.ok(m.STEP_ORDER.length >= 9);
  const names = m.STEP_ORDER.map((s) => s.step);
  assert.equal(new Set(names).size, names.length);
  for (const s of m.STEP_ORDER) assert.ok(Object.hasOwn(m.REFUSAL, s.refusal), s.step);
});

test("unknown seat is refused 0xE503", () => {
  must();
  const state = m.createState({ verifyAssertion: () => true });
  const r = m.verifyActuation(req(receipt({ seatId: "AS-99" })), state);
  assert.equal(r.ok, false);
  assert.equal(r.status, 0xe503);
  assert.equal(state.replaySet.size, 0);
});

test("missing receipt slot is refused 0xE503 for every required field", () => {
  must();
  assert.ok(m.REQUIRED_RECEIPT_FIELDS.length > 0);
  for (const field of m.REQUIRED_RECEIPT_FIELDS) {
    const state = m.createState({ verifyAssertion: () => true });
    const rcpt = receipt();
    delete rcpt[field];
    const r = m.verifyActuation(req(rcpt), state);
    assert.equal(r.ok, false, field);
    assert.equal(r.status, 0xe503, field);
    assert.equal(state.replaySet.size, 0, field);
  }
});

test("commitment mismatch (nonce, action, malformed digest) is refused 0xE503", () => {
  must();
  const variants = [
    receipt({ nonce: hex("2") }),
    receipt({ action: "otp.ash_pplan_step" }),
    receipt({ assertionDigest: "not-hex" }),
  ];
  for (const rcpt of variants) {
    const state = m.createState({ verifyAssertion: () => true });
    const r = m.verifyActuation(req(rcpt), state);
    assert.equal(r.ok, false);
    assert.equal(r.status, 0xe503);
    assert.equal(state.replaySet.size, 0);
  }
});

test("order: seat that is both burned and unknown reports burned_or_revoked (0xE50A) first", () => {
  must();
  const order = m.STEP_ORDER.map((s) => s.step);
  assert.ok(order.indexOf("burned_or_revoked") < order.indexOf("seat_known"));
  // seats registry excludes AS-01 (unknown) while AS-01 is also burned
  const state = m.createState({ seats: ["AS-02"], burned: [NULLIFIER], verifyAssertion: () => true });
  const r = m.verifyActuation(req(), state);
  assert.equal(r.ok, false);
  assert.equal(r.status, 0xe50a);
  // same seat, not burned: falls through to seat_known -> 0xE503
  const unburned = m.createState({ seats: ["AS-02"], verifyAssertion: () => true });
  assert.equal(m.verifyActuation(req(), unburned).status, 0xe503);
});
