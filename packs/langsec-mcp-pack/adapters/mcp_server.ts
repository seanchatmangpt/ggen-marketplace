// MCP server gateway (JSON-RPC 2.0, newline-delimited stdio)
// Projected by ggen from langsec-mcp-pack (ontology.ttl). Do not hand-edit.
//
// A gateway between an agent and the fmam MCP server. Each line on the input stream is parsed by
// the StrictJson airlock; tools/call requests are checked against policy/mcp_verbs.json and
// relayed upstream only when admitted. DO tools need Seat AS-01 passkey
// evidence in params._meta["langsec.dev/seat_approval"] that the supplied verifier accepts.
// Build with allowJs (or run under bun/tsx) because ../src/mcp_airlock.mjs is plain ESM.

import { spawn } from "node:child_process";
import type { ChildProcess } from "node:child_process";
import { readFileSync } from "node:fs";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import * as airlock from "../src/mcp_airlock.mjs";

export type Invoke = (tool: string, args: Record<string, unknown>) => Promise<unknown>;

export interface SeatApprovalRequest {
  seat: string;
  approval: string;
  tool: string;
  canonical: string;
  evidence: unknown;
}

export type SeatVerifier = (request: SeatApprovalRequest) => boolean | Promise<boolean>;

export interface GatewayOptions {
  invoke: Invoke;
  verifySeatApproval?: SeatVerifier;
  policy?: ReturnType<typeof airlock.loadPolicy>;
}

export function loadVerbPolicy(): ReturnType<typeof airlock.loadPolicy> {
  const path = fileURLToPath(new URL("../policy/mcp_verbs.json", import.meta.url));
  return airlock.loadPolicy(JSON.parse(readFileSync(path, "utf8")));
}

/** Real upstream: spawns an MCP server speaking newline-delimited JSON-RPC 2.0 on stdio. */
export function spawnStdioInvoker(argv: string[], timeoutMs = 30_000): Invoke & { close(): void } {
  const child: ChildProcess = spawn(argv[0], argv.slice(1), { stdio: ["pipe", "pipe", "inherit"] });
  type Pending = { resolve: (value: unknown) => void; reject: (error: Error) => void; timer: ReturnType<typeof setTimeout> };
  const pending = new Map<number, Pending>();
  let nextId = 1;
  let ready: Promise<unknown> | null = null;

  const rejectAll = (error: Error): void => {
    for (const [id, entry] of pending) {
      clearTimeout(entry.timer);
      entry.reject(error);
      pending.delete(id);
    }
  };
  createInterface({ input: child.stdout! }).on("line", (line) => {
    let message: any;
    try {
      message = JSON.parse(line);
    } catch {
      return;
    }
    const entry = pending.get(message?.id);
    if (entry === undefined) return;
    pending.delete(message.id);
    clearTimeout(entry.timer);
    if (message.error !== undefined) entry.reject(new Error("upstream error: " + JSON.stringify(message.error)));
    else entry.resolve(message.result);
  });
  child.stdin!.on("error", (error) => rejectAll(new Error("upstream stdin error: " + error.message)));
  child.on("exit", (code) => rejectAll(new Error("upstream exited with status " + String(code))));

  const request = (method: string, params: unknown): Promise<unknown> =>
    new Promise((resolve, reject) => {
      const id = nextId++;
      const timer = setTimeout(() => {
        pending.delete(id);
        reject(new Error("upstream " + method + " timed out after " + timeoutMs + " ms"));
      }, timeoutMs);
      pending.set(id, { resolve, reject, timer });
      child.stdin!.write(JSON.stringify({ jsonrpc: "2.0", id, method, params }) + "\n");
    });

  const ensureReady = (): Promise<unknown> => {
    ready ??= request("initialize", {
      protocolVersion: "2024-11-05",
      capabilities: {},
      clientInfo: { name: "langsec-mcp-gateway", version: "1" },
    }).then(() => {
      child.stdin!.write(JSON.stringify({ jsonrpc: "2.0", method: "notifications/initialized" }) + "\n");
    });
    return ready;
  };

  const invoke: Invoke = async (tool, args) => {
    await ensureReady();
    return request("tools/call", { name: tool, arguments: args });
  };
  return Object.assign(invoke, { close: (): void => { child.kill(); } });
}

type JsonRpcId = string | number | null;

function errorResponse(id: JsonRpcId, code: number, message: string, data?: unknown): string {
  return JSON.stringify({ jsonrpc: "2.0", id, error: { code, message, data } });
}

export class McpGatewayServer {
  private readonly policy: ReturnType<typeof airlock.loadPolicy>;

  constructor(private readonly options: GatewayOptions) {
    this.policy = options.policy ?? loadVerbPolicy();
  }

  /** Handle one input line; resolves to the response line, or null for notifications. */
  async handleLine(line: string): Promise<string | null> {
    let parsed: any;
    try {
      parsed = airlock.parseStrict(line);
    } catch (error) {
      return this.refusal(null, error);
    }
    const id: JsonRpcId = typeof parsed?.id === "string" || Number.isSafeInteger(parsed?.id) ? parsed.id : null;
    const method: unknown = parsed?.method;
    if (typeof method === "string" && method.startsWith("notifications/")) return null;
    if (method === airlock.CALL_SHAPE.method) return this.handleToolCall(id, line);
    if (method === "initialize") {
      const version = typeof parsed.params?.protocolVersion === "string" ? parsed.params.protocolVersion : "2024-11-05";
      return JSON.stringify({
        jsonrpc: "2.0",
        id,
        result: { protocolVersion: version, capabilities: { tools: {} }, serverInfo: { name: "langsec-mcp-gateway", version: "1" } },
      });
    }
    if (method === "ping") return JSON.stringify({ jsonrpc: "2.0", id, result: {} });
    if (method === "tools/list") {
      const tools = [...this.policy.values()].map((entry: any) => ({
        name: entry.name,
        description: entry.verb + " tool",
        inputSchema: { type: "object", additionalProperties: true },
      }));
      return JSON.stringify({ jsonrpc: "2.0", id, result: { tools } });
    }
    return errorResponse(id, -32601, "method not found");
  }

  private async handleToolCall(id: JsonRpcId, line: string): Promise<string> {
    try {
      const admitted = await airlock.admitCall(line, {
        policy: this.policy,
        verifySeatApproval: this.options.verifySeatApproval,
      });
      const result = await this.options.invoke(admitted.tool, { ...admitted.arguments });
      return JSON.stringify({
        jsonrpc: "2.0",
        id: admitted.id,
        result: { content: [{ type: "text", text: JSON.stringify(result) }], isError: false },
      });
    } catch (error) {
      return this.refusal(id, error);
    }
  }

  private refusal(id: JsonRpcId, error: unknown): string {
    if (error instanceof airlock.AirlockRefusal) {
      return errorResponse(id, -32001, error.message, { refusal: error.code, rule: error.ruleId });
    }
    return errorResponse(id, -32000, error instanceof Error ? error.message : String(error));
  }

  /** Serve newline-delimited JSON-RPC; responses keep request order. */
  async serve(input: NodeJS.ReadableStream = process.stdin, output: NodeJS.WritableStream = process.stdout): Promise<void> {
    let chain: Promise<void> = Promise.resolve();
    const rl = createInterface({ input });
    rl.on("line", (line) => {
      if (line.trim() === "") return;
      chain = chain.then(async () => {
        const response = await this.handleLine(line);
        if (response !== null) output.write(response + "\n");
      });
    });
    await new Promise<void>((resolve) => rl.once("close", resolve));
    await chain;
  }
}
