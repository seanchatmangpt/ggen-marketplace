// n8n community node (HTTP upstream)
// Projected by ggen from langsec-mcp-pack (ontology.ttl). Do not hand-edit.
//
// One n8n item in, one admitted and relayed tools/call out. The tool arguments and the optional
// approval evidence are parsed by the StrictJson airlock. DO tools need Seat AS-01
// passkey evidence plus a verifier endpoint (Seat verifier URL) that answers {"approved": true};
// without both the item is refused. Admitted calls are POSTed as JSON-RPC to the upstream URL.
// Build with allowJs because ../src/mcp_airlock.mjs is plain ESM.

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { NodeOperationError } from "n8n-workflow";
import type { IDataObject, IExecuteFunctions, INodeExecutionData, INodeType, INodeTypeDescription } from "n8n-workflow";
import * as airlock from "../src/mcp_airlock.mjs";

function loadVerbPolicy(): ReturnType<typeof airlock.loadPolicy> {
  const path = fileURLToPath(new URL("../policy/mcp_verbs.json", import.meta.url));
  return airlock.loadPolicy(JSON.parse(readFileSync(path, "utf8")));
}

export class LangsecMcpGate implements INodeType {
  description: INodeTypeDescription = {
    displayName: "Langsec MCP Gate",
    name: "langsecMcpGate",
    group: ["transform"],
    version: 1,
    description: "Admit an MCP tools/call through the StrictJson airlock and verb policy, then relay it upstream",
    defaults: { name: "Langsec MCP Gate" },
    inputs: ["main"] as unknown as INodeTypeDescription["inputs"],
    outputs: ["main"] as unknown as INodeTypeDescription["outputs"],
    properties: [
      { displayName: "Upstream URL", name: "upstreamUrl", type: "string", default: "", required: true, description: "HTTP endpoint that accepts JSON-RPC 2.0 tools/call" },
      { displayName: "Seat Verifier URL", name: "seatVerifierUrl", type: "string", default: "", description: "Endpoint that verifies AS-01 approval evidence; required for DO tools" },
      { displayName: "Tool", name: "tool", type: "string", default: "", required: true, description: "Exact MCP tool name" },
      { displayName: "Arguments (JSON)", name: "argumentsJson", type: "string", default: "{}", description: "Tool arguments as one JSON object" },
      { displayName: "Approval Evidence (JSON)", name: "approvalJson", type: "string", default: "", description: "AS-01 passkey evidence for DO tools" },
    ],
  };

  async execute(this: IExecuteFunctions): Promise<INodeExecutionData[][]> {
    const policy = loadVerbPolicy();
    const items = this.getInputData();
    const out: INodeExecutionData[] = [];
    for (let i = 0; i < items.length; i++) {
      try {
        const upstreamUrl = this.getNodeParameter("upstreamUrl", i) as string;
        const verifierUrl = this.getNodeParameter("seatVerifierUrl", i, "") as string;
        const tool = this.getNodeParameter("tool", i) as string;
        const argumentsJson = this.getNodeParameter("argumentsJson", i, "{}") as string;
        const approvalJson = this.getNodeParameter("approvalJson", i, "") as string;

        const args = airlock.parseStrict(argumentsJson);
        const approval = approvalJson === "" ? undefined : airlock.parseStrict(approvalJson);
        const raw = airlock.canonicalJson({
          jsonrpc: airlock.CALL_SHAPE.jsonrpc,
          id: i + 1,
          method: airlock.CALL_SHAPE.method,
          params: { name: tool, arguments: args },
        });
        const admitted = await airlock.admitCall(raw, {
          policy,
          approval,
          verifySeatApproval: verifierUrl === ""
            ? undefined
            : async (request: unknown): Promise<boolean> => {
                const verdict = (await this.helpers.httpRequest({ method: "POST", url: verifierUrl, body: request as IDataObject, json: true })) as IDataObject;
                return verdict.approved === true;
              },
        });
        const result = await this.helpers.httpRequest({
          method: "POST",
          url: upstreamUrl,
          body: JSON.parse(airlock.relayEnvelope(admitted)) as IDataObject,
          json: true,
        });
        out.push({ json: result as IDataObject, pairedItem: { item: i } });
      } catch (error) {
        if (this.continueOnFail()) {
          const refusal = error instanceof airlock.AirlockRefusal ? { refused: true, code: error.code, rule: error.ruleId } : { refused: false };
          out.push({ json: { ...refusal, error: error instanceof Error ? error.message : String(error) }, pairedItem: { item: i } });
          continue;
        }
        throw new NodeOperationError(this.getNode(), error instanceof Error ? error : new Error(String(error)), { itemIndex: i });
      }
    }
    return [out];
  }
}
