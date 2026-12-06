// Chicago-style tests: spawn the real scripts/days_remaining.mjs and assert on its output.
import { test, after } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync, rmSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const pack = resolve(here, "..");
const script = join(pack, "scripts", "days_remaining.mjs");
const ledgerPath = join(pack, "docs", "deadlines.json");
const ledger = JSON.parse(readFileSync(ledgerPath, "utf8"));

const scratch = mkdtempSync(join(tmpdir(), "dcl-days-"));
after(() => rmSync(scratch, { recursive: true, force: true }));

const run = (...args) =>
  spawnSync(process.execPath, [script, ...args], { encoding: "utf8" });

const daysFor = (args, id) => {
  const r = run(...args);
  assert.equal(r.status, 0, r.stderr);
  const out = JSON.parse(r.stdout);
  const row = out.deadlines.find((d) => d.id === id);
  assert.ok(row, "missing deadline " + id);
  return row.days_remaining;
};

const BIZTALK = "DL-BIZTALK-2016-EOL";

test("BizTalk deadline day itself is 0 days remaining", () => {
  assert.equal(daysFor(["--now=2027-01-11"], BIZTALK), 0);
});

test("one day before BizTalk deadline is 1", () => {
  assert.equal(daysFor(["--now=2027-01-10"], BIZTALK), 1);
});

test("one day after BizTalk deadline is -1 (past, negative)", () => {
  assert.equal(daysFor(["--now=2027-01-12"], BIZTALK), -1);
});

test("leap-day boundary matches independent Date.UTC arithmetic", () => {
  const file = join(scratch, "leap.json");
  writeFileSync(
    file,
    JSON.stringify({
      deadlines: [
        { id: "LEAP", date: "2028-03-01", verified: "UNVERIFIED" },
        { id: "LEAP-DAY", date: "2028-02-29", verified: "UNVERIFIED" },
      ],
    }),
  );
  const expected = (now, due) => {
    const [ny, nm, nd] = now;
    const [dy, dm, dd] = due;
    return (Date.UTC(dy, dm - 1, dd) - Date.UTC(ny, nm - 1, nd)) / 86400000;
  };
  for (const now of [
    [2028, 2, 28],
    [2028, 2, 29],
    [2028, 3, 1],
    [2027, 2, 28],
  ]) {
    const iso = now.map((n, i) => (i === 0 ? String(n) : String(n).padStart(2, "0"))).join("-");
    for (const [id, due] of [
      ["LEAP", [2028, 3, 1]],
      ["LEAP-DAY", [2028, 2, 29]],
    ]) {
      assert.equal(daysFor(["--now=" + iso, "--file=" + file], id), expected(now, due), id + " @ " + iso);
    }
  }
  // Feb 28 -> Mar 1 in a leap year spans two days, not one.
  assert.equal(daysFor(["--now=2028-02-28", "--file=" + file], "LEAP"), 2);
});

test("leap-day literal day counts are pinned", () => {
  const file = join(scratch, "leap-literal.json");
  writeFileSync(
    file,
    JSON.stringify({ deadlines: [{ id: "LEAP-DAY", date: "2028-02-29", verified: "UNVERIFIED" }] }),
  );
  const at = (now) => daysFor(["--now=" + now, "--file=" + file], "LEAP-DAY");
  assert.equal(at("2027-02-28"), 366); // 365 to 2028-02-28, plus the leap day
  assert.equal(at("2028-02-28"), 1);
  assert.equal(at("2028-02-29"), 0);
  assert.equal(at("2028-03-01"), -1);
});

test("ledger row with an invalid date is refused with exit 2", () => {
  for (const [name, date] of [
    ["rollover", "2027-02-31"],
    ["garbage", "not-a-date"],
    ["missing", undefined],
  ]) {
    const file = join(scratch, "bad-date-" + name + ".json");
    writeFileSync(
      file,
      JSON.stringify({
        deadlines: [
          { id: "OK", date: "2027-01-11", verified: "UNVERIFIED" },
          { id: "BAD", date, verified: "UNVERIFIED" },
        ],
      }),
    );
    const r = run("--now=2027-01-11", "--file=" + file);
    assert.equal(r.status, 2, name);
    assert.match(r.stderr, /REFUSED/, name);
    assert.equal(r.stdout, "", name);
  }
});

test("invalid --now date is refused with exit 2", () => {
  const r = run("--now=2027-13-45");
  assert.equal(r.status, 2);
  assert.match(r.stderr, /REFUSED/);
  assert.equal(r.stdout, "");
});

test("rollover --now (2027-02-31) is refused with exit 2", () => {
  const r = run("--now=2027-02-31");
  assert.equal(r.status, 2);
  assert.match(r.stderr, /REFUSED/);
  assert.equal(r.stdout, "");
});

test("empty --now= is refused, not silently today", () => {
  const r = run("--now=");
  assert.equal(r.status, 2);
  assert.match(r.stderr, /REFUSED/);
  assert.equal(r.stdout, "");
});

test("empty --file= is refused, not silently the default ledger", () => {
  const r = run("--now=2027-01-11", "--file=");
  assert.equal(r.status, 2);
  assert.match(r.stderr, /REFUSED/);
  assert.equal(r.stdout, "");
});

test("non-array ledger.deadlines is refused with exit 2", () => {
  for (const [name, body] of [
    ["obj", { deadlines: { a: 1 } }],
    ["missing", {}],
    ["str", { deadlines: "x" }],
  ]) {
    const file = join(scratch, "bad-" + name + ".json");
    writeFileSync(file, JSON.stringify(body));
    const r = run("--now=2027-01-11", "--file=" + file);
    assert.equal(r.status, 2, name);
    assert.match(r.stderr, /REFUSED/, name);
    assert.equal(r.stdout, "", name);
  }
});

test("ledger has 6 deadlines with CRA reporting split from CE marking", () => {
  assert.equal(ledger.deadlines.length, 6);
  const byId = Object.fromEntries(ledger.deadlines.map((d) => [d.id, d]));
  assert.equal(byId["DL-EU-CRA-REPORTING"].date, "2026-09-11");
  assert.equal(byId["DL-EU-CRA-CE-MARKING"].date, "2027-12-11");
  assert.equal(byId["DL-EU-CRA-REPORTING-CE"], undefined);
});

test("unreadable --file is refused with exit 2", () => {
  const r = run("--now=2027-01-11", "--file=" + join(scratch, "does-not-exist.json"));
  assert.equal(r.status, 2);
  assert.match(r.stderr, /REFUSED/);
});

test("--md prints one table row per deadline in the ledger", () => {
  const r = run("--md", "--now=2027-01-11");
  assert.equal(r.status, 0, r.stderr);
  const lines = r.stdout.split("\n").filter((l) => l.trim() !== "");
  const dataRows = lines.slice(2);
  assert.equal(dataRows.length, ledger.deadlines.length);
  for (const d of ledger.deadlines) {
    assert.ok(dataRows.some((l) => l.startsWith("| " + d.id + " |")), d.id);
  }
  const expected = {
    "DL-EU-CRA-REPORTING": -122,
    "DL-SAP-SMP32-WORKMANAGER-END": -11,
    "DL-BIZTALK-2016-EOL": 0,
    "DL-EU-DATA-ACT-SWITCHING": 1,
    "DL-EU-CRA-CE-MARKING": 334,
    "DL-SAP-ECC-MAINSTREAM-END": 354,
  };
  for (const d of ledger.deadlines) {
    const cells = dataRows
      .find((l) => l.startsWith("| " + d.id + " |"))
      .split("|")
      .map((c) => c.trim());
    // cells: "", id, date, days_remaining, standing, ""
    assert.equal(cells[2], d.date, d.id);
    assert.equal(cells[3], String(expected[d.id]), d.id + " days_remaining");
  }
});

test("every deadline is UNVERIFIED unless evidence is present", () => {
  assert.ok(ledger.deadlines.length > 0);
  for (const d of ledger.deadlines) {
    const hasEvidence = typeof d.evidence === "string" && d.evidence.trim() !== "";
    assert.ok(hasEvidence || d.verified === "UNVERIFIED", d.id + " claims " + d.verified + " without evidence");
  }
});
