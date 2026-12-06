#!/usr/bin/env node
// Counterfactual replay driver. Projected by ggen from counterfactual-replay-pack. Do not hand-edit.
//
// Replays every *.aod fossil in --corpus through the REAL dist/fmam.wasm (hosts/js FmamWafer.callAod)
// twice: BEFORE with no policy, AFTER with the hypothetical-cartridge policy from --policy (JSON
// options object handed to callAod, for example {"requireReceipt":true}). The cartridge .ttl is
// bound to the run by digest; its enforcement is the policy file. Status wire values are
// fmam_abi::RefusalCode. No fallback: a missing wasm, empty corpus, missing policy or a status
// outside the table exits non-zero.
//
// usage: node replay_driver.mjs --corpus DIR --cartridge FILE.ttl --policy FILE.json --out FILE.json
//        [--wasm PATH] [--op 0x0404]
// env:   FMAM_HOST is REQUIRED: path to the host module (hosts/js/fmam_host.mjs); no default.

import { createHash } from "node:crypto";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { basename, join } from "node:path";
import { pathToFileURL } from "node:url";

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
  const out = { op: 0x0404 };
  for (let i = 0; i < argv.length; i += 2) {
    const key = argv[i];
    const val = argv[i + 1];
    if (val === undefined) refuse("flag " + key + " has no value");
    if (key === "--corpus") out.corpus = val;
    else if (key === "--cartridge") out.cartridge = val;
    else if (key === "--policy") out.policy = val;
    else if (key === "--out") out.out = val;
    else if (key === "--wasm") out.wasm = val;
    else if (key === "--op") out.op = Number(val);
    else refuse("unknown flag " + key);
  }
  for (const req of ["corpus", "cartridge", "policy", "out"]) {
    if (!out[req]) refuse("--" + req + " is required");
  }
  if (!Number.isInteger(out.op) || out.op < 0 || out.op > 0xffff) refuse("--op must be a u16");
  return out;
}

function sha256Hex(bytes) {
  return createHash("sha256").update(bytes).digest("hex");
}

function statusHex(status) {
  return "0x" + status.toString(16).toUpperCase().padStart(4, "0");
}

function statusKnown(status) {
  return typeof status === "number" && Object.prototype.hasOwnProperty.call(STATUS_NAMES, statusHex(status));
}

function classify(wafer, bytes, opts) {
  try {
    const env = wafer.callAod(bytes, opts);
    if (!statusKnown(env.status)) throw new Error("status " + statusHex(env.status) + " outside table");
    return env.status;
  } catch (err) {
    // Host guards throw typed refusals carrying the wire status; anything else is a crash.
    if (statusKnown(err && err.status)) return err.status;
    throw err;
  }
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const fossilNames = readdirSync(args.corpus).filter((n) => n.endsWith(".aod")).sort();
  if (fossilNames.length === 0) refuse("corpus " + args.corpus + " holds no .aod fossils");

  const cartridgeBytes = readFileSync(args.cartridge);
  const policyBytes = readFileSync(args.policy);
  const policy = JSON.parse(policyBytes.toString("utf8"));
  if (policy === null || typeof policy !== "object" || Array.isArray(policy)) {
    refuse("policy must be a JSON object");
  }

  const fossils = fossilNames.map((name) => {
    const bytes = readFileSync(join(args.corpus, name));
    return { id: basename(name, ".aod"), bytes, digest: sha256Hex(bytes) };
  });
  const corpusDigest = sha256Hex(
    Buffer.from(fossils.map((f) => f.id + ":" + f.digest).join("\n"), "utf8")
  );
  const cartridgeDigest = sha256Hex(cartridgeBytes);

  if (!process.env.FMAM_HOST) refuse("FMAM_HOST is required (path to hosts/js/fmam_host.mjs); no default host path");
  const host = await import(pathToFileURL(process.env.FMAM_HOST).href);
  const wasmPath = args.wasm || host.DEFAULT_WASM_PATH;

  const beforeOpts = Object.freeze({ op: args.op });
  const afterOpts = Object.freeze(Object.assign({}, policy, { op: args.op }));

  // A fresh FmamWafer per fossil per phase: stateful ops (0x0404 drain) cannot leak state
  // between fossils or between the BEFORE and AFTER phases.
  const diffs = [];
  for (const f of fossils) {
    const before = classify(await host.FmamWafer.load(wasmPath), f.bytes, beforeOpts);
    const after = classify(await host.FmamWafer.load(wasmPath), f.bytes, afterOpts);
    diffs.push({
      fossilId: f.id,
      fossilSha256: f.digest,
      before: statusHex(before),
      after: statusHex(after),
      beforeName: STATUS_NAMES[statusHex(before)],
      afterName: STATUS_NAMES[statusHex(after)],
      changed: before !== after,
    });
  }

  const changedCount = diffs.filter((d) => d.changed).length;
  const result = {
    schema: "counterfactual-replay/1",
    run: {
      corpusDigest,
      cartridgeDigest,
      policyDigest: sha256Hex(policyBytes),
      op: statusHex(args.op),
      wasmPath,
      fossilCount: diffs.length,
      changedCount,
      unchangedCount: diffs.length - changedCount,
    },
    diffs,
  };
  writeFileSync(args.out, JSON.stringify(result, null, 2) + "\n");
  process.stdout.write(
    "REPLAY fossils=" + diffs.length + " changed=" + changedCount +
    " corpus=" + corpusDigest + " cartridge=" + cartridgeDigest + "\n"
  );
}

main().catch((err) => {
  process.stderr.write("REFUSED: replay crashed: " + (err && err.stack ? err.stack : String(err)) + "\n");
  process.exit(1);
});
