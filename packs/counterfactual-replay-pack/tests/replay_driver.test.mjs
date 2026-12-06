// Chicago tests for replay/replay_driver.mjs and replay/diff_report.mjs.
// Real subprocesses, real /Users/sac/fmam/dist/fmam.wasm, real fossil. No mocks, no skips:
// a missing wasm or fossil FAILS the suite.
import { test, before } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, mkdirSync, readFileSync, writeFileSync, copyFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const DRIVER = join(HERE, "..", "replay", "replay_driver.mjs");
const REPORT = join(HERE, "..", "replay", "diff_report.mjs");
const HOST = "/Users/sac/fmam/hosts/js/fmam_host.mjs";
const WASM = "/Users/sac/fmam/dist/fmam.wasm";
const FOSSIL = "/Users/sac/fmam/dist/fibo-2026q3-actus.aod";
const FLAG_SHACL_RECEIPTED = 0x0040; // fmam_host.mjs export; flags are u16 LE at header offset 0x08

let work;
let fossilBytes;

function run(script, args, env) {
  const e = { ...process.env };
  delete e.FMAM_HOST;
  return spawnSync(process.execPath, [script, ...args], {
    env: { ...e, ...(env || {}) },
    encoding: "utf8",
  });
}

function replay(corpus, policyObj, name) {
  const policy = join(work, name + ".policy.json");
  const out = join(work, name + ".out.json");
  writeFileSync(policy, JSON.stringify(policyObj));
  const r = run(
    DRIVER,
    ["--corpus", corpus, "--cartridge", join(work, "cart.ttl"), "--policy", policy, "--out", out, "--wasm", WASM],
    { FMAM_HOST: HOST }
  );
  return { r, out, policy };
}

function mkCorpus(name, files) {
  const dir = join(work, name);
  mkdirSync(dir);
  for (const [fname, bytes] of Object.entries(files)) writeFileSync(join(dir, fname), bytes);
  return dir;
}

before(() => {
  assert.ok(existsSync(WASM), "dist/fmam.wasm is missing: real wafer required (no skip)");
  assert.ok(existsSync(HOST), "fmam_host.mjs is missing");
  assert.ok(existsSync(FOSSIL), "ALIVE fossil is missing: " + FOSSIL);
  work = mkdtempSync(join(tmpdir(), "cfreplay-"));
  writeFileSync(join(work, "cart.ttl"), "@prefix ex: <http://example.org/> . ex:c a ex:Cartridge .\n");
  fossilBytes = readFileSync(FOSSIL);
});

test("missing FMAM_HOST => exit 2 REFUSED", () => {
  const corpus = mkCorpus("c-nohost", { "real.aod": fossilBytes });
  const policy = join(work, "nohost.policy.json");
  writeFileSync(policy, "{}");
  const r = run(DRIVER, [
    "--corpus", corpus, "--cartridge", join(work, "cart.ttl"),
    "--policy", policy, "--out", join(work, "nohost.out.json"), "--wasm", WASM,
  ]);
  assert.equal(r.status, 2, r.stderr);
  assert.match(r.stderr, /REFUSED: FMAM_HOST is required/);
  assert.equal(existsSync(join(work, "nohost.out.json")), false);
});

test("real fossil recorded; 1-bit-flipped copy refused in 0xE501..0xE50A", () => {
  const flipped = Buffer.from(fossilBytes);
  flipped[0] ^= 0x01; // corrupt AOD magic
  const corpus = mkCorpus("c-flip", { "real.aod": fossilBytes, "flipped.aod": flipped });
  const { r, out } = replay(corpus, { requireReceipt: false }, "flip");
  assert.equal(r.status, 0, r.stderr);
  const doc = JSON.parse(readFileSync(out, "utf8"));
  assert.equal(doc.run.fossilCount, 2);
  const byId = Object.fromEntries(doc.diffs.map((d) => [d.fossilId, d]));
  assert.ok(byId.real && byId.flipped);
  assert.match(byId.real.before, /^0x[0-9A-F]{4}$/);
  assert.match(byId.real.after, /^0x[0-9A-F]{4}$/);
  for (const phase of ["before", "after"]) {
    const code = parseInt(byId.flipped[phase], 16);
    assert.ok(code >= 0xe501 && code <= 0xe50a, "flipped " + phase + " = " + byId.flipped[phase]);
  }
  // Observed (coordinator run of this suite): the real fossil under driver op 0x0404 passes the host
  // guards (magic, length) and the wasm answers 0xE502 REFUSED_BAD_ENVELOPE: the fossil is a
  // fibo-actus envelope, not an op-0x0404 drain payload, so it is recorded, not ALIVE, for this op.
  // The flipped copy dies earlier, in the host magic guard, with the same wire status family, so
  // no BEFORE inequality between the two is lawful; the pinned facts are exact recorded statuses.
  assert.equal(byId.real.before, "0xE502");
  assert.equal(byId.real.beforeName, "REFUSED_BAD_ENVELOPE");
  assert.equal(byId.real.after, byId.real.before, "requireReceipt:false must not change the real verdict");
  assert.equal(byId.real.changed, false);
  assert.equal(byId.flipped.changed, false);
});

test("requireReceipt policy: receiptless fossil is quarantined 0xE50A in AFTER", () => {
  const flags = fossilBytes.readUInt16LE(0x08);
  const receiptless = Buffer.from(fossilBytes);
  receiptless.writeUInt16LE(flags & ~FLAG_SHACL_RECEIPTED, 0x08);
  const corpus = mkCorpus("c-receipt", { "orig.aod": fossilBytes, "receiptless.aod": receiptless });
  const { r, out } = replay(corpus, { requireReceipt: true }, "receipt");
  assert.equal(r.status, 0, r.stderr);
  const doc = JSON.parse(readFileSync(out, "utf8"));
  const byId = Object.fromEntries(doc.diffs.map((d) => [d.fossilId, d]));
  // guard throws before wasm: AFTER for the receiptless copy is exactly QUARANTINE
  assert.equal(byId.receiptless.after, "0xE50A");
  assert.equal(byId.receiptless.afterName, "REFUSED_QUARANTINE");
  assert.notEqual(byId.receiptless.before, "0xE50A");
  assert.equal(byId.receiptless.changed, true);
  if ((flags & FLAG_SHACL_RECEIPTED) !== 0) {
    assert.equal(byId.orig.after, byId.orig.before, "receipted fossil verdict must not change");
    assert.equal(byId.orig.changed, false);
  } else {
    assert.equal(byId.orig.after, "0xE50A");
  }
  assert.equal(doc.run.changedCount, doc.diffs.filter((d) => d.changed).length);
});

test("diff_report emits CSV + markdown containing fossil ids", () => {
  const corpus = mkCorpus("c-report", { "alpha.aod": fossilBytes, "beta.aod": fossilBytes });
  const { r, out } = replay(corpus, { requireReceipt: true }, "report");
  assert.equal(r.status, 0, r.stderr);
  const prefix = join(work, "report-out");
  const rep = run(REPORT, ["--in", out, "--out-prefix", prefix]);
  assert.equal(rep.status, 0, rep.stderr);
  const csv = readFileSync(prefix + ".csv", "utf8");
  const md = readFileSync(prefix + ".md", "utf8");
  assert.ok(csv.startsWith("fossil_id,before,before_name,after,after_name,changed"));
  const doc = JSON.parse(readFileSync(out, "utf8"));
  assert.match(md, new RegExp(doc.run.policyDigest));
  for (const id of ["alpha", "beta"]) assert.ok(csv.includes(id + ","), "csv missing " + id);
  // md lists ids only under "Changed verdicts"; transitions table always present
  assert.match(md, /## Transitions/);
  for (const d of doc.diffs.filter((x) => x.changed)) assert.ok(md.includes(d.fossilId));
});

test("policyDigest removed => diff_report exit 2", () => {
  const corpus = mkCorpus("c-nodigest", { "real.aod": fossilBytes });
  const { r, out } = replay(corpus, {}, "nodigest");
  assert.equal(r.status, 0, r.stderr);
  const doc = JSON.parse(readFileSync(out, "utf8"));
  delete doc.run.policyDigest;
  const tampered = join(work, "nodigest.tampered.json");
  writeFileSync(tampered, JSON.stringify(doc));
  const rep = run(REPORT, ["--in", tampered, "--out-prefix", join(work, "nodigest-out")]);
  assert.equal(rep.status, 2, rep.stderr);
  assert.match(rep.stderr, /policyDigest is not sha256 hex/);
  assert.equal(existsSync(join(work, "nodigest-out.csv")), false);
});
