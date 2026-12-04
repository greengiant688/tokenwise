"""Zero-dependency Model Context Protocol (MCP) stdio server for tokenwise.

Allows AI coding agents (Claude Code, Cursor, Windsurf, etc.) to self-check
prompt costs, scan codebases for LLM cost risks, audit usage logs, and query
model pricing over standard JSON-RPC 2.0 stdio transport.
"""

import json
import sys
from dataclasses import asdict
from typing import Any, Dict, List, Optional, TextIO

from . import __version__
from .auditor import audit_usage_log
from .estimator import estimate_text_cost
from .pricing import list_models
from .scanner import scan_path

PROTOCOL_VERSION = "2024-11-05"

TOOLS_DEFINITION: List[Dict[str, Any]] = [
    {
        "name": "estimate_prompt_cost",
        "description": (
            "Estimate token count and USD cost (per request, per 1k requests, and monthly) "
            "for a prompt before sending it to an LLM."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Prompt or text to estimate."},
                "models": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional list of model IDs to compare.",
                },
                "output_tokens": {
                    "type": "integer",
                    "description": "Expected output tokens per request (default: 500).",
                    "default": 500,
                },
                "monthly_requests": {
                    "type": "integer",
                    "description": "Projected monthly request volume (default: 10000).",
                    "default": 10000,
                },
            },
            "required": ["text"],
        },
    },
    {
        "name": "scan_codebase_costs",
        "description": (
            "Scan a file or directory for expensive/legacy LLM model references, "
            "missing max_tokens caps, and bloated inline prompts."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "File or directory path to scan (default: '.').",
                    "default": ".",
                },
                "include_info": {
                    "type": "boolean",
                    "description": "Include info-level model references (default: false).",
                    "default": False,
                },
            },
        },
    },
    {
        "name": "audit_usage_log",
        "description": (
            "Audit a JSONL, JSON, or CSV LLM usage log to compute total spend, "
            "per-model breakdown, and potential savings via model routing."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "logfile": {"type": "string", "description": "Path to JSONL, JSON, or CSV usage log."},
                "top_n": {
                    "type": "integer",
                    "description": "Number of top expensive requests to return (default: 5).",
                    "default": 5,
                },
            },
            "required": ["logfile"],
        },
    },
    {
        "name": "list_model_pricing",
        "description": "List supported LLM models, per-1M token prices, context windows, and cheaper alternatives.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "provider": {
                    "type": "string",
                    "description": "Optional provider filter (openai, anthropic, google).",
                },
            },
        },
    },
]


def _call_tool(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    try:
        if name == "estimate_prompt_cost":
            text = arguments.get("text")
            if not isinstance(text, str):
                return _tool_error("Missing required string parameter: text")
            res = estimate_text_cost(
                text=text,
                model_ids=arguments.get("models"),
                output_tokens=int(arguments.get("output_tokens", 500)),
                monthly_requests=int(arguments.get("monthly_requests", 10_000)),
            )
            return _tool_ok(asdict(res))

        if name == "scan_codebase_costs":
            target = str(arguments.get("path") or ".")
            include_info = bool(arguments.get("include_info", False))
            report = scan_path(target)
            data = asdict(report)
            if not include_info:
                data["findings"] = [f for f in data["findings"] if f["severity"] != "info"]
            return _tool_ok(data)

        if name == "audit_usage_log":
            logfile = arguments.get("logfile")
            if not isinstance(logfile, str) or not logfile:
                return _tool_error("Missing required string parameter: logfile")
            top_n = int(arguments.get("top_n", 5))
            report = audit_usage_log(logfile, top_n=top_n)
            return _tool_ok(asdict(report))

        if name == "list_model_pricing":
            provider = arguments.get("provider")
            models = list_models(provider=provider)
            return _tool_ok([asdict(m) for m in models])

        return _tool_error(f"Unknown tool: {name}")
    except Exception as exc:  # pragma: no cover - defensive boundary
        return _tool_error(str(exc))


def _tool_ok(payload: Any) -> Dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
        "isError": False,
    }


def _tool_error(message: str) -> Dict[str, Any]:
    return {
        "content": [{"type": "text", "text": message}],
        "isError": True,
    }


def handle_message(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Process a single JSON-RPC 2.0 request/notification and return a response (or None for notifications)."""
    req_id = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}

    # Notifications have no id and expect no response
    if req_id is None:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "tokenwise", "version": __version__},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": TOOLS_DEFINITION},
        }

    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            arguments = {}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": _call_tool(tool_name, arguments),
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio(stdin: Optional[TextIO] = None, stdout: Optional[TextIO] = None) -> int:
    """Run the MCP stdio JSON-RPC loop until EOF."""
    in_stream = stdin or sys.stdin
    out_stream = stdout or sys.stdout

    for raw_line in in_stream:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            out_stream.write(json.dumps(err_resp) + "\n")
            out_stream.flush()
            continue

        if not isinstance(msg, dict):
            continue

        resp = handle_message(msg)
        if resp is not None:
            out_stream.write(json.dumps(resp) + "\n")
            out_stream.flush()

    return 0
