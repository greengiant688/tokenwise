import json
from pathlib import Path
from tokenwise.cli import main


def test_cli_scan_markdown_and_fail_on_high(capsys):
    examples_dir = Path(__file__).resolve().parent.parent / "examples"
    rc = main(["scan", str(examples_dir), "--markdown", "--fail-on-high"])
    out = capsys.readouterr().out
    assert "## tokenwise Scan Report" in out
    assert rc in (0, 2)


def test_cli_audit_max_cost_gate(capsys):
    sample_log = Path(__file__).resolve().parent.parent / "examples" / "sample_usage.jsonl"
    rc_ok = main(["audit", str(sample_log), "--max-cost", "1000.0", "--json"])
    out_ok = json.loads(capsys.readouterr().out)
    assert rc_ok == 0
    assert out_ok["total_requests"] > 0

    rc_fail = main(["audit", str(sample_log), "--max-cost", "0.000001"])
    assert rc_fail == 2


def test_cli_models_json(capsys):
    rc = main(["models", "--provider", "openai", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert len(data) >= 3
    assert all(m["provider"] == "openai" for m in data)
