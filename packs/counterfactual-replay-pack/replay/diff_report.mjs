#!/usr/bin/env node
// Verdict diff report generator. Projected by ggen from counterfactual-replay-pack. Do not hand-edit.
//
// Reads the JSON written by replay_driver.mjs and writes <prefix>.csv and <prefix>.md. Refuses
// (exit 2) when a diff lacks a before or after status, a status is outside the RefusalCode table,
// a run digest (corpus, cartridge, policy) is not 64 lowercase hex, or the summary counts disagree with the diffs.
//
// usage: node diff_report.mjs --in results.json --out-prefix PATH

import { readFileSync, writeFileSync } from "node:fs";

const STATUS_NAMES = Object.freeze(Object.fromEntries([
  ["0x0000", "ALIVE"],
  ["0xE501", "REFUSED_UNKNOWN_OP"],
  ["0xE502", "REFUSED_BAD_ENVELOPE"],
  ["0xE503", "REFUSED_WITNESS_INVALID"],
  ["0xE504", "REFUSED_CAPACITY"],
  ["0xE505", "REFUSED_UNSUPPORTED_DIALECT"],
  ["0xE506", "REFUSED_BUDGET_EXCEEDED"],
  ["0xE507", "REFUSED_NOT_IMPLEMENTED"],
  ["0xE508", "REFUSED_EXECUTION_ERROR"],
  ["0xE509", "REFUSED_UNKNOWN_SESSION"],
  ["0xE50A", "REFUSED_QUARANTINE"],
]));

function refuse(reason) {
  process.stderr.write("REFUSED: " + reason + "\n");
  process.exit(2);
}

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i += 2) {
    if (argv[i + 1] === undefined) refuse("flag " + argv[i] + " has no value");
    if (argv[i] === "--in") out.input = argv[i + 1];
    else if (argv[i] === "--out-prefix") out.prefix = argv[i + 1];
    else refuse("unknown flag " + argv[i]);
  }
  if (!out.input || !out.prefix) refuse("--in and --out-prefix are required");
  return out;
}

function csvCell(value) {
  const text = String(value);
  return /[",\n]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
}

const args = parseArgs(process.argv.slice(2));
const doc = JSON.parse(readFileSync(args.input, "utf8"));
const run = doc.run;
const diffs = doc.diffs;
if (!run || !Array.isArray(diffs) || diffs.length === 0) refuse("results hold no run or no diffs");
for (const key of ["corpusDigest", "cartridgeDigest", "policyDigest"]) {
  if (typeof run[key] !== "string" || !/^[0-9a-f]{64}$/.test(run[key])) refuse("run." + key + " is not sha256 hex");
}
for (const d of diffs) {
  if (typeof d.fossilId !== "string" || d.fossilId === "") refuse("diff without fossilId");
  for (const side of ["before", "after"]) {
    if (typeof d[side] !== "string") refuse("diff " + d.fossilId + " has no " + side + " status");
    if (!Object.prototype.hasOwnProperty.call(STATUS_NAMES, d[side])) {
      refuse("diff " + d.fossilId + " " + side + " status " + d[side] + " outside RefusalCode table");
    }
  }
}
const changed = diffs.filter((d) => d.before !== d.after);
if (run.fossilCount !== diffs.length) refuse("fossilCount " + run.fossilCount + " != diffs " + diffs.length);
if (run.changedCount !== changed.length) refuse("changedCount " + run.changedCount + " != " + changed.length);
if (run.unchangedCount !== diffs.length - changed.length) refuse("unchangedCount disagrees with diffs");

const csvLines = ["fossil_id,before,before_name,after,after_name,changed"];
for (const d of diffs) {
  csvLines.push([
    d.fossilId, d.before, STATUS_NAMES[d.before], d.after, STATUS_NAMES[d.after], d.before !== d.after,
  ].map(csvCell).join(","));
}
writeFileSync(args.prefix + ".csv", csvLines.join("\n") + "\n");

const transitions = new Map();
for (const d of diffs) {
  const key = d.before + " -> " + d.after;
  transitions.set(key, (transitions.get(key) || 0) + 1);
}
const md = [];
md.push("# Counterfactual replay verdict diff");
md.push("");
md.push("- corpus digest: `" + run.corpusDigest + "`");
md.push("- cartridge digest: `" + run.cartridgeDigest + "`");
md.push("- policy digest: `" + run.policyDigest + "`");
md.push("- fossils: " + run.fossilCount + ", changed: " + run.changedCount + ", unchanged: " + run.unchangedCount);
md.push("");
md.push("## Transitions");
md.push("");
md.push("| before -> after | count |");
md.push("|---|---|");
for (const key of Array.from(transitions.keys()).sort()) md.push("| " + key + " | " + transitions.get(key) + " |");
md.push("");
md.push("## Changed verdicts");
md.push("");
if (changed.length === 0) {
  md.push("None.");
} else {
  md.push("| fossil | before | after |");
  md.push("|---|---|---|");
  for (const d of changed) {
    md.push("| " + d.fossilId + " | " + d.before + " " + STATUS_NAMES[d.before] + " | " + d.after + " " + STATUS_NAMES[d.after] + " |");
  }
}
md.push("");
writeFileSync(args.prefix + ".md", md.join("\n"));
process.stdout.write("REPORT fossils=" + diffs.length + " changed=" + changed.length + "\n");
