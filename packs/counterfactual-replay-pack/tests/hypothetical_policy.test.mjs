// Chicago integration: counterfactual-replay-pack driver fed the REAL policy projected by
// hypothetical-rule-cartridge-pack (policy/hypothetical_policy.json). Real subprocesses, real
// dist/fmam.wasm, real fossil. No mocks, no skips: an absent policy FAILS with the sync command.
import { test, before } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdtempSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const DRIVER = join(HERE, "..", "replay", "replay_driver.mjs");
const REPORT = join(HERE, "..", "replay", "diff_report.mjs");
const CARTRIDGE_PACK = join(HERE, "..", "..", "hypothetical-rule-cartridge-pack");
const POLICY = join(CARTRIDGE_PACK, "policy", "hypothetical_policy.json");
const CARTRIDGE = join(CARTRIDGE_PACK, "ontology.ttl");
const HOST = "/Users/sac/fmam/hosts/js/fmam_host.mjs";
const WASM = "/Users/sac/fmam/dist/fmam.wasm";
const FOSSIL = "/Users/sac/fmam/dist/fibo-2026q3-actus.aod";
const FLAG_SHACL_RECEIPTED = 0x0040; // u16 LE at header offset 0x08

const sha256 = (bytes) => createHash("sha256").update(bytes).digest("hex");

let work;
let fossilBytes;
let policyBytes;
let policy;
let out;
let doc;
let corpus;

function run(script, args, env) {
  const e = { ...process.env };
  delete e.FMAM_HOST;
  return spawnSync(process.execPath, [script, ...args], {
    env: { ...e, ...(env || {}) },
    encoding: "utf8",
  });
}

before(() => {
  assert.ok(
    existsSync(POLICY),
    "policy file absent: " + POLICY + ". Run the sync: cd " + CARTRIDGE_PACK +
      " && ggen sync run   (projects policy/hypothetical_policy.json)"
  );
  assert.ok(existsSync(CARTRIDGE), "cartridge ontology.ttl is missing: " + CARTRIDGE);
  assert.ok(existsSync(WASM), "dist/fmam.wasm is missing: real wafer required (no skip)");
  assert.ok(existsSync(HOST), "fmam_host.mjs is missing");
  assert.ok(existsSync(FOSSIL), "ALIVE fossil is missing: " + FOSSIL);

  work = mkdtempSync(join(tmpdir(), "hypopolicy-"));
  fossilBytes = readFileSync(FOSSIL);
  policyBytes = readFileSync(POLICY);
  policy = JSON.parse(policyBytes.toString("utf8"));

  // Corpus: two copies of the real fossil plus a receiptless variant (SHACL_RECEIPTED cleared).
  const flags = fossilBytes.readUInt16LE(0x08);
  const receiptless = Buffer.from(fossilBytes);
  receiptless.writeUInt16LE(flags & ~FLAG_SHACL_RECEIPTED, 0x08);
  corpus = join(work, "corpus");
  mkdirSync(corpus);
  writeFileSync(join(corpus, "copy1.aod"), fossilBytes);
  writeFileSync(join(corpus, "copy2.aod"), fossilBytes);
  writeFileSync(join(corpus, "receiptless.aod"), receiptless);

  out = join(work, "out.json");
  const r = run(
    DRIVER,
    ["--corpus", corpus, "--cartridge", CARTRIDGE, "--policy", POLICY, "--out", out, "--wasm", WASM],
    { FMAM_HOST: HOST }
  );
  assert.equal(r.status, 0, "driver failed: " + r.stderr);
  doc = JSON.parse(readFileSync(out, "utf8"));
});

test("projected policy is a JSON object carrying requireReceipt:true", () => {
  assert.equal(policy.requireReceipt, true, "policy must enforce requireReceipt:true");
});

test("recorded policyDigest equals sha256 of the policy file bytes", () => {
  assert.equal(doc.run.policyDigest, sha256(policyBytes));
  assert.equal(doc.run.cartridgeDigest, sha256(readFileSync(CARTRIDGE)));
  assert.equal(doc.run.fossilCount, 3);
});

test("requireReceipt:true from the policy reaches callAod: statuses per phase recorded", () => {
  const byId = Object.fromEntries(doc.diffs.map((d) => [d.fossilId, d]));
  for (const d of doc.diffs) {
    assert.match(d.before, /^0x[0-9A-F]{4}$/);
    assert.match(d.after, /^0x[0-9A-F]{4}$/);
  }
  // BEFORE has no policy: the receiptless copy is not quarantined. AFTER, the policy's
  // requireReceipt:true makes the host guard quarantine it with exactly 0xE50A.
  assert.notEqual(byId.receiptless.before, "0xE50A");
  assert.equal(byId.receiptless.after, "0xE50A");
  assert.equal(byId.receiptless.afterName, "REFUSED_QUARANTINE");
  assert.equal(byId.receiptless.changed, true);
  const flags = fossilBytes.readUInt16LE(0x08);
  if ((flags & FLAG_SHACL_RECEIPTED) !== 0) {
    assert.equal(byId.copy1.after, byId.copy1.before);
    assert.equal(byId.copy2.after, byId.copy2.before);
  } else {
    assert.equal(byId.copy1.after, "0xE50A");
  }
  assert.equal(doc.run.changedCount, doc.diffs.filter((d) => d.changed).length);
});

test("diff_report CSV and markdown carry the same policy digest", () => {
  const prefix = join(work, "report");
  const rep = run(REPORT, ["--in", out, "--out-prefix", prefix]);
  assert.equal(rep.status, 0, rep.stderr);
  const csv = readFileSync(prefix + ".csv", "utf8");
  const md = readFileSync(prefix + ".md", "utf8");
  assert.ok(csv.startsWith("fossil_id,before,before_name,after,after_name,changed"));
  for (const id of ["copy1", "copy2", "receiptless"]) assert.ok(csv.includes(id + ","), "csv missing " + id);
  assert.ok(csv.includes("receiptless,") && csv.includes("0xE50A,REFUSED_QUARANTINE,true"));
  assert.ok(md.includes(sha256(policyBytes)), "report must carry the policy file digest");
});
