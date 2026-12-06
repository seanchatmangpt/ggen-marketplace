"""CrewAI (crewai.tools BaseTool) adapter.

Projected by ggen from langsec-mcp-pack (ontology.ttl). Do not hand-edit.

Every tool is exposed as a crewai.tools BaseTool whose single input is the tool's arguments as JSON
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


def _tool_class(base: type, gate: ToolGate, approval_for: Optional[ApprovalProvider], tool_name: str, verb: str) -> type:
    control_verb = gate.policy.control["verb"]
    tool_description = verb + " tool " + tool_name + ". Input: the tool arguments as one JSON object."

    class GatedTool(base):  # type: ignore[misc, valid-type]
        name: str = tool_name
        description: str = tool_description

        def _run(self, arguments_json: str) -> str:
            arguments = gate.parse_arguments(arguments_json)
            approval = None
            if verb == control_verb:
                if approval_for is None:
                    raise gate.policy.seat_refusal(tool_name + " needs an approval provider; none supplied")
                approval = approval_for(tool_name, arguments)
            result = gate.call_tool(tool_name, arguments, approval)
            return canonical_json(result) if isinstance(result, (dict, list)) else json.dumps(result)

    GatedTool.__name__ = "Gated_" + "".join(ch if ch.isalnum() else "_" for ch in tool_name)
    return GatedTool


def build_crewai_tools(gate: ToolGate, approval_for: Optional[ApprovalProvider] = None) -> list:
    """Return one crewai BaseTool instance per policy tool, all routed through `gate`."""
    try:
        from crewai.tools import BaseTool
    except ImportError as error:
        raise RuntimeError("REFUSED: crewai is not importable (pip install crewai)") from error

    return [
        _tool_class(BaseTool, gate, approval_for, name, gate.tools[name]["verb"])()
        for name in sorted(gate.tools)
    ]
