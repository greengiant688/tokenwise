import io
import json
from pathlib import Path
from tokenwise.mcp_server import handle_message, serve_stdio


def test_mcp_initialize_and_ping():
    init_resp = handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "tokenwise"
    assert "tools" in init_resp["result"]["capabilities"]

    ping_resp = handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"})
    assert ping_resp == {"jsonrpc": "2.0", "id": 2, "result": {}}

    # Notification (no id) returns None
    assert handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_mcp_tools_list_and_calls():
    list_resp = handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    tools = list_resp["result"]["tools"]
    names = {t["name"] for t in tools}
    assert names == {
        "estimate_prompt_cost",
        "scan_codebase_costs",
        "audit_usage_log",
        "list_model_pricing",
    }

    est_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {
            "name": "estimate_prompt_cost",
            "arguments": {"text": "Summarize this quarterly report.", "output_tokens": 200},
        },
    })
    assert est_resp["result"]["isError"] is False
    payload = json.loads(est_resp["result"]["content"][0]["text"])
    assert payload["estimated_input_tokens"] > 0
    assert len(payload["estimates"]) > 0

    models_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 5,
        "method": "tools/call",
        "params": {"name": "list_model_pricing", "arguments": {"provider": "anthropic"}},
    })
    assert models_resp["result"]["isError"] is False
    models_payload = json.loads(models_resp["result"]["content"][0]["text"])
    assert any(m["model_id"] == "claude-sonnet-4" for m in models_payload)

    examples_dir = Path(__file__).resolve().parent.parent / "examples"
    scan_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 6,
        "method": "tools/call",
        "params": {"name": "scan_codebase_costs", "arguments": {"path": str(examples_dir)}},
    })
    assert scan_resp["result"]["isError"] is False
    scan_payload = json.loads(scan_resp["result"]["content"][0]["text"])
    assert scan_payload["files_scanned"] >= 1

    sample_log = examples_dir / "sample_usage.jsonl"
    audit_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 7,
        "method": "tools/call",
        "params": {"name": "audit_usage_log", "arguments": {"logfile": str(sample_log)}},
    })
    assert audit_resp["result"]["isError"] is False
    audit_payload = json.loads(audit_resp["result"]["content"][0]["text"])
    assert audit_payload["total_requests"] > 0


def test_mcp_serve_stdio_roundtrip():
    requests = "\n".join([
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        "{invalid json",
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "unknown/method"}),
    ]) + "\n"
    stdin = io.StringIO(requests)
    stdout = io.StringIO()
    rc = serve_stdio(stdin=stdin, stdout=stdout)
    assert rc == 0
    lines = [json.loads(line) for line in stdout.getvalue().strip().splitlines()]
    assert len(lines) == 3
    assert lines[0]["result"] == {}
    assert lines[1]["error"]["code"] == -32700
    assert lines[2]["error"]["code"] == -32601
