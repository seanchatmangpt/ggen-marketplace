// Differential court: synced airlock vectors vs the real TS and Python scanners.
import test, { before, after } from "node:test";
import assert from "node:assert/strict";
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const VECTORS = join(HERE, "..", "vectors", "airlock_vectors.json");
const PKG = "/Users/sac/langsec-moved-from-fmam/packages";
const SRC_SCANNER = join(PKG, "langsec-zod", "airlock.mjs");
// airlock.mjs imports ../../hosts/js/fmam_host.mjs, which imports ../browser/aleph_browser.mjs.
const FMAM_HOSTS = "/Users/sac/fmam/hosts";
const HOST_FILES = ["js/fmam_host.mjs", "browser/aleph_browser.mjs"];
let TMP = null;
let TS_SCANNER = SRC_SCANNER;

before(() => {
  assert.ok(existsSync(SRC_SCANNER), `FAIL: TS scanner missing: ${SRC_SCANNER}`);
  for (const f of HOST_FILES) {
    assert.ok(existsSync(join(FMAM_HOSTS, f)), `FAIL: real fmam host file absent: ${join(FMAM_HOSTS, f)}`);
  }
  TMP = mkdtempSync(join(tmpdir(), "langsec-airlock-"));
  mkdirSync(join(TMP, "packages", "langsec-zod"), { recursive: true });
  TS_SCANNER = join(TMP, "packages", "langsec-zod", "airlock.mjs");
  copyFileSync(SRC_SCANNER, TS_SCANNER);
  for (const f of HOST_FILES) {
    const dest = join(TMP, "hosts", f);
    mkdirSync(dirname(dest), { recursive: true });
    copyFileSync(join(FMAM_HOSTS, f), dest);
  }
});

after(() => {
  if (TMP) rmSync(TMP, { recursive: true, force: true });
});
const PY_PKG = join(PKG, "langsec-pydantic");

function materialize(v) {
  return Buffer.from(
    v.head + v.unit.repeat(v.count) + v.mid + v.tailUnit.repeat(v.tailCount) + v.tail,
    "utf8",
  );
}

function load() {
  assert.ok(
    existsSync(VECTORS),
    `FAIL: ${VECTORS} absent; run \`ggen sync run --skip-ea-admission\` in the pack`,
  );
  return JSON.parse(readFileSync(VECTORS, "utf8")).vectors;
}

const PY_DRIVER = `
import sys, json, base64
sys.path.insert(0, sys.argv[1])
from langsec_pydantic.airlock import scan_json_bytes
inp = json.load(sys.stdin)
out = {}
for k, b in inp.items():
    ok, _ = scan_json_bytes(base64.b64decode(b))
    out[k] = "accept" if ok else "refuse"
json.dump(out, sys.stdout)
`;

test("TS scanner agrees with scannerExpect.ts for every vector", async () => {
  const vectors = load();
  assert.ok(vectors.length > 0, "no vectors in file");
  const { scanJsonBytes } = await import(pathToFileURL(TS_SCANNER).href);
  const bad = [];
  for (const v of vectors) {
    const got = scanJsonBytes(new Uint8Array(materialize(v))).ok ? "accept" : "refuse";
    if (got !== v.scannerExpect.ts) bad.push(`${v.id}(want ${v.scannerExpect.ts}, got ${got})`);
  }
  assert.deepEqual(bad, [], `TS mismatches: ${bad.join(", ")}`);
});

test("Python scanner agrees with scannerExpect.python for every vector", (t) => {
  const vectors = load();
  const probe = spawnSync("python3", ["--version"]);
  if (probe.error || probe.status !== 0) {
    t.skip("SKIP: python3 unavailable");
    return;
  }
  const inp = {};
  for (const v of vectors) inp[v.id] = materialize(v).toString("base64");
  const r = spawnSync("python3", ["-c", PY_DRIVER, PY_PKG], {
    input: JSON.stringify(inp),
    maxBuffer: 1 << 28,
    encoding: "utf8",
  });
  assert.equal(r.status, 0, `python scanner failed: ${r.stderr}`);
  const got = JSON.parse(r.stdout);
  const bad = [];
  for (const v of vectors) {
    if (got[v.id] !== v.scannerExpect.python) {
      bad.push(`${v.id}(want ${v.scannerExpect.python}, got ${got[v.id]})`);
    }
  }
  assert.deepEqual(bad, [], `Python mismatches: ${bad.join(", ")}`);
});
