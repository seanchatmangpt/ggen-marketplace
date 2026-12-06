"""Shared gate for the langsec-mcp framework adapters.

Projected by ggen from langsec-mcp-pack (ontology.ttl via policy/mcp_verbs.json). Do not hand-edit.

Law: SELECT != CONSTRUCT != DO. Every tool of the DO verb is relayed only after a Seat approval
(from the policy control) verifies against the canonical call. The StrictJson airlock rules
(duplicate keys, big integers, depth cap, size cap) are read from the policy, never hard-coded.

Adapters sharing this gate:
  - crewai: adapters/crewai_adapter.py
  - langgraph: adapters/langgraph_adapter.py
  - mcp-server: adapters/mcp_server.ts
  - n8n: adapters/n8n_node.ts
"""

from __future__ import annotations

import itertools
import json
import math
import os
import selectors
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Sequence

POLICY_PATH = Path(__file__).resolve().parents[1] / "policy" / "mcp_verbs.json"
_REQUIRED_RULES = ("duplicate_keys", "big_ints", "depth_cap", "size_cap", "call_shape")


class AirlockRefusal(Exception):
    """A typed refusal: code is the 0xE5xx wire value, rule_id the ontology rule."""

    def __init__(self, code: str, rule_id: str, name: str, detail: str) -> None:
        super().__init__(name + " [" + rule_id + "] " + detail)
        self.code = code
        self.rule_id = rule_id
        self.name = name
        self.detail = detail


class Policy:
    """policy/mcp_verbs.json, validated. Any law violation is a hard crash, not a refusal."""

    def __init__(self, doc: Mapping[str, Any]) -> None:
        self.rules = {r["kind"]: r for r in doc["strictJson"]}
        for kind in _REQUIRED_RULES:
            if kind not in self.rules:
                raise RuntimeError("HARD_CRASH: policy lacks StrictJson rule " + kind)
        for kind in ("big_ints", "depth_cap", "size_cap"):
            limit = self.rules[kind]["limit"]
            if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
                raise RuntimeError("HARD_CRASH: StrictJson rule " + kind + " has no positive limit")
        self.control = dict(doc["control"])
        self.verbs = {v["name"]: v["rank"] for v in doc["verbs"]}
        if len(set(self.verbs.values())) != len(self.verbs) or len(self.verbs) != 3:
            raise RuntimeError("HARD_CRASH: verb classes must be three distinct ranks")
        self.call_jsonrpc = doc["call"]["jsonrpc"]
        self.call_method = doc["call"]["method"]
        self.call_fields = [(f["name"], bool(f["required"])) for f in doc["call"]["fields"]]
        self.tools: dict[str, dict[str, Any]] = {}
        for tool in doc["tools"]:
            name = tool["name"]
            if name in self.tools:
                raise RuntimeError("HARD_CRASH: duplicate tool " + name)
            if tool["verb"] not in self.verbs:
                raise RuntimeError("HARD_CRASH: tool " + name + " has unknown verb " + str(tool["verb"]))
            if tool["verb"] == self.control["verb"] and tool["requiresSeatApproval"] is not True:
                raise RuntimeError("HARD_CRASH: " + tool["verb"] + " tool " + name + " lacks requiresSeatApproval")
            self.tools[name] = dict(tool)

    def limit(self, kind: str) -> int:
        return int(self.rules[kind]["limit"])

    def rule_refusal(self, kind: str, detail: str) -> AirlockRefusal:
        rule = self.rules[kind]
        return AirlockRefusal(rule["code"], rule["id"], rule["name"], detail)

    def shape_refusal(self, detail: str) -> AirlockRefusal:
        rule = self.rules["call_shape"]
        return AirlockRefusal(rule["code"], rule["id"], rule["name"], detail)

    def seat_refusal(self, detail: str) -> AirlockRefusal:
        control = self.control
        return AirlockRefusal(control["code"], "SEAT-" + control["seat"], control["name"], detail)


def load_policy(path: Path = POLICY_PATH) -> Policy:
    return Policy(json.loads(Path(path).read_text(encoding="utf-8")))


def _has_lone_surrogate(text: str) -> bool:
    return any(0xD800 <= ord(ch) <= 0xDFFF for ch in text)


def _walk(value: Any, policy: Policy, extra: "Mapping[int, Sequence[Any]]" = {}) -> "tuple[Optional[AirlockRefusal], Optional[AirlockRefusal]]":
    """Iterative depth and Unicode scan; a top-level container has depth 1.

    Returns (depth_refusal, surrogate_refusal), either may be None. Nothing is raised here so the
    caller applies the shared precedence (depth, big int, surrogate, duplicate key). `extra` maps
    id(container dict) to the members dropped by duplicate-key collapsing in that container; they
    are scanned at the container's depth, exactly as the JS airlock parses them (depth + surrogates)."""
    depth_limit = policy.limit("depth_cap")
    depth_refusal: Optional[AirlockRefusal] = None
    surrogate_refusal: Optional[AirlockRefusal] = None
    stack = [(value, 0)]
    while stack:
        current, depth = stack.pop()
        if isinstance(current, str):
            if surrogate_refusal is None and _has_lone_surrogate(current):
                surrogate_refusal = policy.shape_refusal("string contains a lone surrogate")
        elif isinstance(current, dict):
            depth += 1
            if depth > depth_limit and depth_refusal is None:
                depth_refusal = policy.rule_refusal("depth_cap", "nesting exceeds depth " + str(depth_limit))
            for dropped_member in extra.get(id(current), ()):
                stack.append((dropped_member, depth))
            for key, member in current.items():
                if surrogate_refusal is None and _has_lone_surrogate(key):
                    surrogate_refusal = policy.shape_refusal("key contains a lone surrogate")
                stack.append((member, depth))
        elif isinstance(current, list):
            depth += 1
            if depth > depth_limit and depth_refusal is None:
                depth_refusal = policy.rule_refusal("depth_cap", "nesting exceeds depth " + str(depth_limit))
            for member in current:
                stack.append((member, depth))
    return depth_refusal, surrogate_refusal


_PRESCAN_DEPTH = 256


def _exceeds_prescan_depth(text: str) -> bool:
    """Iterative bracket-depth pre-scan (string/escape aware, no recursion). True when nesting passes
    _PRESCAN_DEPTH, far above the depth cap, so no recursive parse is attempted: stack exhaustion
    maps to SJ-03 identically in both gates, even for unterminated input."""
    depth = 0
    in_string = False
    escaped = False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch == "{" or ch == "[":
            depth += 1
            if depth > _PRESCAN_DEPTH:
                return True
        elif (ch == "}" or ch == "]") and depth > 0:
            depth -= 1
    return False


def strict_parse(raw: Any, policy: Policy) -> Any:
    """Strict JSON parse: size cap, duplicate keys, big integers, non-finite, depth, surrogates.

    raw is str, bytes or bytearray; anything else is a typed CALL-SHAPE refusal (hence Any)."""
    size_limit = policy.limit("size_cap")
    big_limit = policy.limit("big_ints")
    if isinstance(raw, str):
        try:
            size = len(raw.encode("utf-8"))
        except UnicodeEncodeError:
            raise policy.shape_refusal("input contains a lone surrogate") from None
    elif isinstance(raw, (bytes, bytearray)):
        size = len(raw)
    else:
        raise policy.shape_refusal("input must be str or bytes")
    if size > size_limit:
        raise policy.rule_refusal("size_cap", str(size) + " bytes exceeds the " + str(size_limit) + " byte cap")
    if isinstance(raw, str):
        text = raw
    else:
        try:
            text = bytes(raw).decode("utf-8")
        except UnicodeDecodeError:
            raise policy.shape_refusal("input is not valid UTF-8") from None

    # Refusal precedence (identical in mcp_airlock.mjs): size/encoding, then JSON syntax, then for
    # syntactically valid input: depth (SJ-03), big integer (SJ-02), lone-surrogate escape
    # (CALL-SHAPE), duplicate key (SJ-01). Hooks record the first violation; none raises.
    # Two regimes (iterative bracket-depth pre-scan, bound 256): bracket depth <= 256 is syntax
    # first (CALL-SHAPE before SJ-03); bracket depth > 256 is SJ-03 first, even with a syntax error.
    if _exceeds_prescan_depth(text):
        raise policy.rule_refusal("depth_cap", "nesting exceeds depth " + str(policy.limit("depth_cap")))
    found: dict = {}
    dropped: dict = {}

    def on_pairs(pairs: list) -> dict:
        seen: dict = {}
        for key, member in pairs:
            if key in seen:
                found.setdefault("dup", policy.rule_refusal("duplicate_keys", "duplicate key " + json.dumps(key)))
                dropped.setdefault(id(seen), []).append(seen[key])
            seen[key] = member
        return seen

    def on_int(token: str) -> int:
        try:
            value = int(token)
        except ValueError:
            found.setdefault("big", policy.rule_refusal("big_ints", "integer literal is not representable"))
            return 0
        if abs(value) > big_limit:
            found.setdefault("big", policy.rule_refusal("big_ints", "integer " + token + " exceeds magnitude " + str(big_limit)))
            return 0
        return value

    def on_float(token: str) -> float:
        value = float(token)
        if not math.isfinite(value):
            found.setdefault("big", policy.rule_refusal("big_ints", "number " + token + " is not finite"))
            return 0.0
        if value.is_integer() and abs(value) > big_limit:
            found.setdefault("big", policy.rule_refusal("big_ints", "number " + token + " is an integer beyond magnitude " + str(big_limit)))
            return 0.0
        return value

    def on_constant(token: str) -> Any:
        raise policy.shape_refusal("non-finite literal " + token)

    try:
        value = json.loads(
            text,
            object_pairs_hook=on_pairs,
            parse_int=on_int,
            parse_float=on_float,
            parse_constant=on_constant,
        )
    except AirlockRefusal:
        raise
    except RecursionError:
        raise policy.rule_refusal("depth_cap", "nesting exceeds the interpreter recursion limit") from None
    except ValueError as error:
        raise policy.shape_refusal("invalid JSON: " + str(error)) from None
    depth_refusal, surrogate_refusal = _walk(value, policy, dropped)
    for refusal in (depth_refusal, found.get("big"), surrogate_refusal, found.get("dup")):
        if refusal is not None:
            raise refusal
    return value


def _canon(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _canon(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_canon(v) for v in value]
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return int(value)
    return value


def canonical_json(value: Any) -> str:
    """Deterministic JSON: keys sorted, no whitespace, integral floats written as integers."""
    return json.dumps(_canon(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _canon_strict(value: Any, policy: Policy) -> Any:
    if isinstance(value, dict):
        # Code point order (Python, Rust) and UTF-16 unit order (RFC 8785, JS default sort)
        # disagree when astral and high-BMP keys mix; the text would differ across runtimes.
        by_code_point = sorted(value)
        by_utf16 = sorted(value, key=lambda k: k.encode("utf-16-be"))
        if by_code_point != by_utf16:
            raise policy.shape_refusal("canonical call has object keys whose code point order differs from UTF-16 order")
        return {k: _canon_strict(v, policy) for k, v in value.items()}
    if isinstance(value, list):
        return [_canon_strict(v, policy) for v in value]
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        raise policy.shape_refusal("canonical call carries a non-integer-valued number")
    return value


def canonical_call_json(value: Any, policy: Policy) -> str:
    """Canonical form of a call (approval binding, relay). Non-integer-valued numbers refuse, so
    this text is byte-identical to the JS airlock (no float formatting divergence). Keys sort by
    code point, as in JS."""
    return json.dumps(_canon_strict(value, policy), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


_UNSET: Any = object()


@dataclass(frozen=True)
class ToolCall:
    id: Any
    name: str
    arguments: dict
    meta: Optional[dict]


def validate_tool_call(msg: Any, policy: Policy) -> ToolCall:
    if not isinstance(msg, dict):
        raise policy.shape_refusal("request must be a JSON object")
    top = [n for n, _ in policy.call_fields if "." not in n]
    for key in msg:
        if key not in top:
            raise policy.shape_refusal("unexpected top-level member " + json.dumps(key))
    if msg.get("jsonrpc") != policy.call_jsonrpc:
        raise policy.shape_refusal("jsonrpc must be " + json.dumps(policy.call_jsonrpc))
    if msg.get("method") != policy.call_method:
        raise policy.shape_refusal("method must be " + json.dumps(policy.call_method))
    call_id = msg.get("id")
    if isinstance(call_id, bool) or not isinstance(call_id, (str, int)):
        raise policy.shape_refusal("id must be a string or an integer")
    params = msg.get("params")
    if not isinstance(params, dict):
        raise policy.shape_refusal("params must be an object")
    inner = [n[len("params."):] for n, _ in policy.call_fields if n.startswith("params.")]
    for key in params:
        if key not in inner:
            raise policy.shape_refusal("unexpected params member " + json.dumps(key))
    for name, required in policy.call_fields:
        if not required:
            continue
        present = (name[len("params."):] in params) if name.startswith("params.") else (name in msg)
        if not present:
            raise policy.shape_refusal("required member " + name + " is missing")
    tool = params["name"]
    if not isinstance(tool, str) or tool == "":
        raise policy.shape_refusal("params.name must be a non-empty string")
    arguments = params.get("arguments", {})
    if not isinstance(arguments, dict):
        raise policy.shape_refusal("params.arguments must be an object")
    # An explicit null _meta is refused, as in the JS airlock; only an absent _meta means none.
    meta = params.get("_meta", None) if "_meta" not in params else params["_meta"]
    if "_meta" in params and not isinstance(meta, dict):
        raise policy.shape_refusal("params._meta must be an object")
    return ToolCall(call_id, tool, arguments, meta)


@dataclass(frozen=True)
class Admitted:
    id: Any
    tool: str
    verb: str
    arguments: dict
    approved: bool


SeatVerifier = Callable[[Mapping[str, Any]], bool]


def admit_call(
    raw: "str | bytes",
    policy: Policy,
    verify_seat_approval: Optional[SeatVerifier] = None,
    approval: Any = _UNSET,
) -> Admitted:
    """Admit one raw tools/call request or raise AirlockRefusal."""
    call = validate_tool_call(strict_parse(raw, policy), policy)
    entry = policy.tools.get(call.name)
    if entry is None:
        raise policy.shape_refusal("tool " + json.dumps(call.name) + " is not in the verb policy")
    # Every verb: refuse a call whose canonical form cannot be built (non-integer number, key-order
    # ambiguity) so nothing admitted can fail relay; identical to the JS airlock.
    canonical = canonical_call_json({"id": call.id, "name": call.name, "arguments": call.arguments}, policy)
    approved = False
    control = policy.control
    if entry["verb"] == control["verb"]:
        if verify_seat_approval is None:
            raise policy.seat_refusal(call.name + " needs a seat approval verifier; none supplied")
        # An explicit non-None approval wins over _meta; the sentinel and None (JS undefined/null)
        # both fall back to _meta, so both gates resolve evidence identically.
        if approval is not _UNSET and approval is not None:
            evidence = approval
        else:
            evidence = None if call.meta is None else call.meta.get(control["metaKey"])
        if evidence is None:
            raise policy.seat_refusal(call.name + " needs " + control["seat"] + " " + control["approval"] + " approval evidence")
        request = {
            "seat": control["seat"],
            "approval": control["approval"],
            "tool": call.name,
            "canonical": canonical,
            "evidence": evidence,
        }
        try:
            verdict = verify_seat_approval(request)
        except Exception as error:  # noqa: BLE001 - any verifier failure is a refusal
            raise policy.seat_refusal("seat approval verifier raised: " + str(error)) from None
        if verdict is not True:
            raise policy.seat_refusal("seat approval for " + call.name + " did not verify")
        approved = True
    return Admitted(call.id, call.name, entry["verb"], call.arguments, approved)


Invoke = Callable[[str, dict], Any]


class ToolGate:
    """Admits calls through the airlock and verb policy, then relays them via `invoke`."""

    def __init__(
        self,
        invoke: Invoke,
        verify_seat_approval: Optional[SeatVerifier] = None,
        policy: Optional[Policy] = None,
    ) -> None:
        self.policy = policy if policy is not None else load_policy()
        self.invoke = invoke
        self.verify_seat_approval = verify_seat_approval
        self._ids = itertools.count(1)

    @property
    def tools(self) -> Mapping[str, Mapping[str, Any]]:
        return self.policy.tools

    def parse_arguments(self, text: str) -> dict:
        value = strict_parse(text, self.policy)
        if not isinstance(value, dict):
            raise self.policy.shape_refusal("tool arguments must be a JSON object")
        return value

    def call(self, raw: "str | bytes", approval: Any = _UNSET) -> Any:
        admitted = admit_call(raw, self.policy, self.verify_seat_approval, approval)
        return self.invoke(admitted.tool, dict(admitted.arguments))

    def call_tool(self, name: str, arguments: Mapping[str, Any], approval: Any = _UNSET) -> Any:
        envelope = {
            "jsonrpc": self.policy.call_jsonrpc,
            "id": next(self._ids),
            "method": self.policy.call_method,
            "params": {"name": name, "arguments": dict(arguments)},
        }
        return self.call(canonical_call_json(envelope, self.policy), approval)


class StdioJsonRpcInvoker:
    """Real upstream: spawns an MCP server speaking newline-delimited JSON-RPC 2.0 on stdio."""

    def __init__(self, argv: Sequence[str], timeout_s: float = 30.0) -> None:
        self._timeout_s = timeout_s
        self._ids = itertools.count(1)
        self._buffer = b""
        self._ready = False
        self._proc = subprocess.Popen(list(argv), stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        assert self._proc.stdin is not None and self._proc.stdout is not None
        self._selector = selectors.DefaultSelector()
        self._selector.register(self._proc.stdout, selectors.EVENT_READ)

    def _send(self, message: Mapping[str, Any]) -> None:
        assert self._proc.stdin is not None
        self._proc.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
        self._proc.stdin.flush()

    def _request(self, method: str, params: Mapping[str, Any]) -> Any:
        request_id = next(self._ids)
        self._send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
        deadline = time.monotonic() + self._timeout_s
        assert self._proc.stdout is not None
        fd = self._proc.stdout.fileno()
        while True:
            while b"\n" in self._buffer:
                line, self._buffer = self._buffer.split(b"\n", 1)
                if not line.strip():
                    continue
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if isinstance(message, dict) and message.get("id") == request_id:
                    if "error" in message:
                        raise RuntimeError("upstream " + method + " error: " + json.dumps(message["error"]))
                    return message.get("result")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("upstream " + method + " timed out after " + str(self._timeout_s) + " s")
            if self._proc.poll() is not None and not self._selector.select(0):
                raise RuntimeError("upstream exited with status " + str(self._proc.returncode))
            if self._selector.select(remaining):
                chunk = os.read(fd, 65536)
                if not chunk:
                    raise RuntimeError("upstream closed stdout")
                self._buffer += chunk

    def __call__(self, tool: str, arguments: dict) -> Any:
        if not self._ready:
            self._request(
                "initialize",
                {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "langsec-mcp-gate", "version": "1"}},
            )
            self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            self._ready = True
        return self._request("tools/call", {"name": tool, "arguments": arguments})

    def close(self) -> None:
        self._selector.close()
        if self._proc.poll() is None:
            self._proc.terminate()
        self._proc.wait(timeout=self._timeout_s)
