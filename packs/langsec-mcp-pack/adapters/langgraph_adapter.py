"""LangGraph (langchain_core Tool nodes) adapter.

Projected by ggen from langsec-mcp-pack (ontology.ttl). Do not hand-edit.

Every tool is exposed as a langchain_core Tool whose single input is the tool's arguments as JSON
text. The text goes through the StrictJson airlock before anything is relayed. DO tools
additionally call `approval_for(tool_name, arguments)` to obtain Seat AS-01 passkey
evidence, which the gate's verifier must accept; with no verifier the call is refused.
"""

from __future__ import annotations

import json
from typing import Any, Callable, Optional

try:
    from .langsec_mcp_gate import ToolGate, canonical_json
except ImportError:  # executed as a plain script directory
    from langsec_mcp_gate import ToolGate, canonical_json

ApprovalProvider = Callable[[str, dict], Any]


def build_langgraph_tools(gate: ToolGate, approval_for: Optional[ApprovalProvider] = None) -> list:
    """Return one langchain_core Tool per policy tool, all routed through `gate`."""
    try:
        from langchain_core.tools import Tool
    except ImportError as error:
        raise RuntimeError("REFUSED: langchain_core is not importable (pip install langchain-core)") from error

    control_verb = gate.policy.control["verb"]
    tools = []
    for name in sorted(gate.tools):
        entry = gate.tools[name]

        def run(arguments_json: str, _name: str = name, _verb: str = entry["verb"]) -> str:
            arguments = gate.parse_arguments(arguments_json)
            approval = None
            if _verb == control_verb:
                if approval_for is None:
                    raise gate.policy.seat_refusal(_name + " needs an approval provider; none supplied")
                approval = approval_for(_name, arguments)
            result = gate.call_tool(_name, arguments, approval)
            return canonical_json(result) if isinstance(result, (dict, list)) else json.dumps(result)

        tools.append(
            Tool(
                name=name,
                description=entry["verb"] + " tool " + name + ". Input: the tool arguments as one JSON object.",
                func=run,
            )
        )
    return tools
