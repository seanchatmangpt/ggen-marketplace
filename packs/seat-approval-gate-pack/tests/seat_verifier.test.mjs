// Chicago-style tests for the synced node/seat_verifier.mjs (real module, real state, no doubles
// beyond the injected verifyAssertion, which is the module's documented caller-supplied seam).
// If node/seat_verifier.mjs is absent (ggen sync run --skip-ea-admission not yet run) the suite
// SKIPS LOUDLY with a reason; it never passes vacuously.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const modPath = join(here, "..", "node", "seat_verifier.mjs");
const present = existsSync(modPath);
const skip = present
  ? false
  : `SKIP: ${modPath} absent; run 'ggen sync run --skip-ea-admission' in the pack to generate it`;
if (!present) console.error(`[SKIP] ${skip}`);

const m = present ? await import(pathToFileURL(modPath).href) : null;

const hex = (c) => c.repeat(64);
const DO_ACTION = "otp.spawn_actor";

function receiptFor(action, nonce, over = {}) {
  return {
    seatId: "AS-01",
    assertionDigest: hex("a"),
    leaseNullifier: hex("d"),
    credentialId: hex("e"),
    nonce,
    action,
    ...over,
  };
}
function doRequest(nonce, over = {}) {
  return { action: DO_ACTION, nonce, receipt: receiptFor(DO_ACTION, nonce), ...over };
}

test("DO with no receipt is refused 0xE503; with bound receipt and true verifier it is admitted", { skip }, () => {
  const state = m.createState({ verifyAssertion: () => true });
  const refused = m.verifyActuation({ action: DO_ACTION, nonce: hex("1") }, state);
  assert.equal(refused.ok, false);
  assert.equal(refused.status, 0xe503);
  assert.equal(state.replaySet.size, 0);

  const ok = m.verifyActuation(doRequest(hex("1")), state);
  assert.equal(ok.ok, true);
  assert.equal(ok.status, 0);
  assert.equal(ok.admitted, true);
  assert.equal(ok.seatId, "AS-01");
});

test("unknown action is refused 0xE501; known action passes the same gate", { skip }, () => {
  const state = m.createState({ verifyAssertion: () => true });
  const bad = m.verifyActuation({ action: "no.such_action", nonce: hex("2") }, state);
  assert.equal(bad.status, 0xe501);
  const proto = m.verifyActuation({ action: "toString", nonce: hex("2") }, state);
  assert.equal(proto.status, 0xe501);
  const good = m.verifyActuation({ action: "core.registry_lookup", nonce: hex("2") }, state);
  assert.equal(good.ok, true);
  assert.equal(good.admitted, false);
});

test("malformed nonce is refused 0xE502; 64 lowercase hex is accepted", { skip }, () => {
  const state = m.createState({ verifyAssertion: () => true });
  for (const nonce of ["abc", hex("A"), hex("g"), undefined, 12345, hex("a") + "0"]) {
    const r = m.verifyActuation(doRequest(nonce, { receipt: receiptFor(DO_ACTION, nonce) }), state);
    assert.equal(r.status, 0xe502, `nonce ${String(nonce)}`);
  }
  assert.equal(m.verifyActuation(doRequest(hex("b")), state).ok, true);
});

test("SELECT and CONSTRUCT with actuate:true are refused 0xE50A; without it they are admitted unactuated", { skip }, () => {
  const state = m.createState({ verifyAssertion: () => true });
  for (const action of ["core.registry_lookup", "plan.ferroplan_step"]) {
    const refused = m.verifyActuation({ action, nonce: hex("3"), actuate: true }, state);
    assert.equal(refused.ok, false);
    assert.equal(refused.status, 0xe50a, action);
    const ok = m.verifyActuation({ action, nonce: hex("3") }, state);
    assert.equal(ok.ok, true, action);
    assert.equal(ok.admitted, false);
  }
  assert.equal(state.replaySet.size, 0);
});

test("nonce enters replay set only after success; same request again is refused 0xE50A", { skip }, () => {
  const state = m.createState({ verifyAssertion: () => true });
  const nonce = hex("4");
  assert.equal(state.replaySet.has(nonce), false);
  const first = m.verifyActuation(doRequest(nonce), state);
  assert.equal(first.ok, true);
  assert.equal(state.replaySet.has(nonce), true);
  const second = m.verifyActuation(doRequest(nonce), state);
  assert.equal(second.ok, false);
  assert.equal(second.status, 0xe50a);
  // a fresh nonce is still admitted: replay refusal is per-nonce, not global
  assert.equal(m.verifyActuation(doRequest(hex("5")), state).ok, true);
});

test("verifier returning non-true is refused 0xE503 and nonce is NOT consumed; retry with true verifier succeeds", { skip }, () => {
  const nonce = hex("6");
  for (const verdict of [false, undefined, "true", 1, null]) {
    const state = m.createState({ verifyAssertion: () => verdict });
    const r = m.verifyActuation(doRequest(nonce), state);
    assert.equal(r.ok, false, `verdict ${String(verdict)}`);
    assert.equal(r.status, 0xe503);
    assert.equal(state.replaySet.has(nonce), false);
  }
  const state = m.createState({ verifyAssertion: () => false });
  assert.equal(m.verifyActuation(doRequest(nonce), state).status, 0xe503);
  state.verifyAssertion = () => true;
  assert.equal(m.verifyActuation(doRequest(nonce), state).ok, true);
  assert.equal(state.replaySet.has(nonce), true);
});

test("no injected verifier fails closed 0xE503", { skip }, () => {
  const state = m.createState();
  const r = m.verifyActuation(doRequest(hex("7")), state);
  assert.equal(r.status, 0xe503);
  assert.equal(state.replaySet.size, 0);
});

test("receipt binding: wrong nonce/action/seat/digest each refused 0xE503; bound receipt admitted", { skip }, () => {
  const state = m.createState({ verifyAssertion: () => true });
  const nonce = hex("8");
  const variants = [
    receiptFor(DO_ACTION, hex("9")),
    receiptFor("otp.ash_pplan_step", nonce),
    receiptFor(DO_ACTION, nonce, { seatId: "AS-99" }),
    receiptFor(DO_ACTION, nonce, { assertionDigest: "zz" }),
    receiptFor(DO_ACTION, nonce, { assertionDigest: "" }),
  ];
  for (const receipt of variants) {
    const r = m.verifyActuation({ action: DO_ACTION, nonce, receipt }, state);
    assert.equal(r.status, 0xe503);
  }
  assert.equal(state.replaySet.size, 0);
  assert.equal(m.verifyActuation(doRequest(nonce), state).ok, true);
});

test("receipt missing leaseNullifier or credentialId (or empty/non-string) is refused 0xE503", { skip }, () => {
  const state = m.createState({ verifyAssertion: () => true });
  const nonce = hex("c");
  for (const field of ["leaseNullifier", "credentialId"]) {
    for (const value of [undefined, "", 7]) {
      const receipt = receiptFor(DO_ACTION, nonce, { [field]: value });
      const r = m.verifyActuation({ action: DO_ACTION, nonce, receipt }, state);
      assert.equal(r.ok, false, `${field}=${String(value)}`);
      assert.equal(r.status, 0xe503, `${field}=${String(value)}`);
    }
  }
  assert.equal(state.replaySet.size, 0);
  assert.equal(m.verifyActuation(doRequest(nonce), state).ok, true);
});

test("burned leaseNullifier is refused 0xE50A, nonce not consumed; other nullifier admitted", { skip }, () => {
  const burned = hex("1");
  const state = m.createState({ verifyAssertion: () => true, burned: [burned] });
  const nonce = hex("f");
  const r = m.verifyActuation(
    { action: DO_ACTION, nonce, receipt: receiptFor(DO_ACTION, nonce, { leaseNullifier: burned }) },
    state,
  );
  assert.equal(r.ok, false);
  assert.equal(r.status, 0xe50a);
  assert.equal(state.replaySet.has(nonce), false);
  // keyed on leaseNullifier: a burned value in credentialId does not trip the burned set
  const crossed = m.verifyActuation(
    { action: DO_ACTION, nonce, receipt: receiptFor(DO_ACTION, nonce, { credentialId: burned }) },
    state,
  );
  assert.equal(crossed.ok, true);
});

test("revoked credentialId is refused 0xE50A, nonce not consumed; revocation keyed on credentialId only", { skip }, () => {
  const revoked = hex("2");
  const state = m.createState({ verifyAssertion: () => true, revoked: [revoked] });
  const nonce = hex("f");
  const r = m.verifyActuation(
    { action: DO_ACTION, nonce, receipt: receiptFor(DO_ACTION, nonce, { credentialId: revoked }) },
    state,
  );
  assert.equal(r.ok, false);
  assert.equal(r.status, 0xe50a);
  assert.equal(state.replaySet.has(nonce), false);
  const crossed = m.verifyActuation(
    { action: DO_ACTION, nonce, receipt: receiptFor(DO_ACTION, nonce, { leaseNullifier: revoked }) },
    state,
  );
  assert.equal(crossed.ok, true);
});

test("burned/revoked is checked before seat_known (E50A beats E503) and before assertion verify", { skip }, () => {
  const burned = hex("3");
  // verifier would refuse (E503) and seat is unknown (E503); burned wins with E50A
  const state = m.createState({ burned: [burned], verifyAssertion: () => false });
  const nonce = hex("f");
  const receipt = receiptFor(DO_ACTION, nonce, { leaseNullifier: burned, seatId: "AS-99" });
  const r = m.verifyActuation({ action: DO_ACTION, nonce, receipt }, state);
  assert.equal(r.status, 0xe50a);
});

test("STEP_ORDER places burned_or_revoked after receipt_present and before seat_known", { skip }, () => {
  const names = m.STEP_ORDER.map((s) => s.step);
  assert.ok(names.indexOf("receipt_present") < names.indexOf("burned_or_revoked"));
  assert.ok(names.indexOf("burned_or_revoked") < names.indexOf("seat_known"));
  assert.ok(m.REQUIRED_RECEIPT_FIELDS.includes("leaseNullifier"));
  assert.ok(m.REQUIRED_RECEIPT_FIELDS.includes("credentialId"));
});
