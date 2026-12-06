#!/usr/bin/env node
// Days remaining until each ledger deadline, computed at runtime from docs/deadlines.json.
// Usage: node scripts/days_remaining.mjs [--md] [--now=YYYY-MM-DD] [--file=path]
// Ledger size at manufacture: 6 deadlines. Standing is read, never inferred.
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const arg = (name) => {
  const hit = process.argv.find((a) => a.startsWith("--" + name + "="));
  return hit ? hit.slice(name.length + 3) : null;
};
const fileArg = arg("file");
if (fileArg === "") {
  console.error("REFUSED: empty --file=");
  process.exit(2);
}
const file = fileArg ?? resolve(here, "..", "docs", "deadlines.json");
const nowArg = arg("now");
let now;
if (nowArg !== null) {
  const nm = /^(\d{4})-(\d{2})-(\d{2})$/.exec(nowArg);
  now = new Date(nowArg + "T00:00:00Z");
  if (
    !nm ||
    Number.isNaN(now.getTime()) ||
    now.getUTCFullYear() !== Number(nm[1]) ||
    now.getUTCMonth() + 1 !== Number(nm[2]) ||
    now.getUTCDate() !== Number(nm[3])
  ) {
    console.error("REFUSED: bad --now date: " + JSON.stringify(nowArg));
    process.exit(2);
  }
} else {
  now = new Date();
}
const today = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());

let ledger;
try {
  ledger = JSON.parse(readFileSync(file, "utf8"));
} catch (err) {
  console.error("REFUSED: cannot read ledger " + file + ": " + err.message);
  process.exit(2);
}

if (ledger === null || typeof ledger !== "object" || !Array.isArray(ledger.deadlines)) {
  console.error("REFUSED: ledger.deadlines is not an array");
  process.exit(2);
}

const rows = ledger.deadlines.map((d) => {
  const m = d && typeof d.date === "string" ? /^(\d{4})-(\d{2})-(\d{2})$/.exec(d.date) : null;
  if (!m) {
    console.error("REFUSED: non-ISO date for " + (d && d.id) + ": " + (d && d.date));
    process.exit(2);
  }
  const due = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  const chk = new Date(due);
  if (
    chk.getUTCFullYear() !== Number(m[1]) ||
    chk.getUTCMonth() + 1 !== Number(m[2]) ||
    chk.getUTCDate() !== Number(m[3])
  ) {
    console.error("REFUSED: impossible calendar date for " + d.id + ": " + d.date);
    process.exit(2);
  }
  return Object.assign({}, d, { days_remaining: Math.round((due - today) / 86400000) });
});

if (process.argv.includes("--md")) {
  console.log("| Id | Date | Days remaining | Standing |");
  console.log("|---|---|---|---|");
  for (const r of rows) {
    console.log("| " + r.id + " | " + r.date + " | " + r.days_remaining + " | " + r.verified + " |");
  }
} else {
  console.log(JSON.stringify({ as_of: new Date(today).toISOString().slice(0, 10), deadlines: rows }, null, 2));
}
