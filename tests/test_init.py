import json
from pathlib import Path
from tokenwise.cli import main
from tokenwise.scaffolder import run_init


def test_init_defaults_creates_mcp_and_ci(tmp_path):
    results = run_init(str(tmp_path))
    assert len(results) == 2
    assert all(r.status == "created" for r in results)

    mcp_file = tmp_path / ".mcp.json"
    ci_file = tmp_path / ".github" / "workflows" / "tokenwise.yml"
    assert mcp_file.exists()
    assert ci_file.exists()

    mcp_data = json.loads(mcp_file.read_text(encoding="utf-8"))
    assert mcp_data["mcpServers"]["tokenwise"]["command"] == "tokenwise"
    assert mcp_data["mcpServers"]["tokenwise"]["args"] == ["mcp"]
    assert "tokenwise scan . --markdown --fail-on-high" in ci_file.read_text(encoding="utf-8")


def test_init_merges_existing_mcp_json(tmp_path):
    mcp_file = tmp_path / ".mcp.json"
    mcp_file.write_text(
        json.dumps({"mcpServers": {"other": {"command": "other-mcp"}}}),
        encoding="utf-8",
    )

    results = run_init(str(tmp_path), mcp=True)
    assert len(results) == 1
    assert results[0].status == "updated"

    mcp_data = json.loads(mcp_file.read_text(encoding="utf-8"))
    assert "other" in mcp_data["mcpServers"]
    assert "tokenwise" in mcp_data["mcpServers"]

    # Second run skips when already present
    results2 = run_init(str(tmp_path), mcp=True)
    assert results2[0].status == "skipped"


def test_init_all_and_force_cli(tmp_path, capsys):
    rc = main(["init", "--dir", str(tmp_path), "--all", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert len(out) == 3
    assert (tmp_path / ".pre-commit-config.yaml").exists()

    # Without --force, second run skips all 3
    rc2 = main(["init", "--dir", str(tmp_path), "--all", "--json"])
    assert rc2 == 0
    out2 = json.loads(capsys.readouterr().out)
    assert all(item["status"] == "skipped" for item in out2)

    # With --force, overwrites
    rc3 = main(["init", "--dir", str(tmp_path), "--all", "--force", "--json"])
    assert rc3 == 0
    out3 = json.loads(capsys.readouterr().out)
    assert all(item["status"] == "updated" for item in out3)


def test_pre_commit_hooks_yaml_valid():
    hooks_file = Path(__file__).resolve().parent.parent / ".pre-commit-hooks.yaml"
    assert hooks_file.exists()
    content = hooks_file.read_text(encoding="utf-8")
    assert "id: tokenwise-scan" in content
    assert "pass_filenames: false" in content
