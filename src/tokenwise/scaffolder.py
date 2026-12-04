"""Scaffolding utilities for `tokenwise init`."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import List


GITHUB_WORKFLOW_TEMPLATE = """name: TokenWise LLM Cost Scan

on:
  pull_request:
  push:
    branches: [main, master]

jobs:
  tokenwise-scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install tokenwise
        run: pip install tokenwise
      - name: Run LLM FinOps Scan
        run: tokenwise scan . --markdown --fail-on-high
"""

PRE_COMMIT_TEMPLATE = """repos:
  - repo: local
    hooks:
      - id: tokenwise-scan
        name: TokenWise LLM Cost Scan
        entry: tokenwise scan --fail-on-high
        language: system
        pass_filenames: false
        always_run: true
"""

MCP_SERVER_ENTRY = {
    "command": "tokenwise",
    "args": ["mcp"],
}


@dataclass
class InitResult:
    path: str
    status: str  # "created", "updated", "skipped"
    detail: str


def _scaffold_mcp(root: Path, force: bool) -> InitResult:
    mcp_path = root / ".mcp.json"
    if mcp_path.exists():
        if force:
            payload = {"mcpServers": {"tokenwise": MCP_SERVER_ENTRY}}
            mcp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            return InitResult(str(mcp_path), "updated", "Overwrote .mcp.json with tokenwise MCP config")
        try:
            existing = json.loads(mcp_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return InitResult(str(mcp_path), "skipped", "Existing .mcp.json is not valid JSON (use --force to overwrite)")
        if isinstance(existing, dict):
            servers = existing.get("mcpServers")
            if isinstance(servers, dict):
                if "tokenwise" in servers:
                    return InitResult(str(mcp_path), "skipped", "tokenwise already configured in .mcp.json")
                servers["tokenwise"] = MCP_SERVER_ENTRY
                mcp_path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
                return InitResult(str(mcp_path), "updated", "Added tokenwise to existing .mcp.json")
        return InitResult(str(mcp_path), "skipped", "Existing .mcp.json has unexpected structure (use --force to overwrite)")

    payload = {"mcpServers": {"tokenwise": MCP_SERVER_ENTRY}}
    mcp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return InitResult(str(mcp_path), "created", "Created .mcp.json for Claude Code / Cursor / Windsurf")


def _scaffold_file(target: Path, content: str, force: bool, description: str) -> InitResult:
    if target.exists() and not force:
        return InitResult(str(target), "skipped", f"{target.name} already exists (use --force to overwrite)")
    status = "updated" if target.exists() else "created"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return InitResult(str(target), status, description)


def run_init(
    target_dir: str = ".",
    mcp: bool = False,
    ci: bool = False,
    pre_commit: bool = False,
    all_configs: bool = False,
    force: bool = False,
) -> List[InitResult]:
    """Generate CI, MCP, and/or pre-commit configuration files in target_dir."""
    root = Path(target_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)

    if all_configs:
        mcp = ci = pre_commit = True
    elif not (mcp or ci or pre_commit):
        mcp = True
        ci = True

    results: List[InitResult] = []
    if mcp:
        results.append(_scaffold_mcp(root, force=force))
    if ci:
        results.append(
            _scaffold_file(
                root / ".github" / "workflows" / "tokenwise.yml",
                GITHUB_WORKFLOW_TEMPLATE,
                force=force,
                description="Created GitHub Actions LLM cost-scan workflow",
            )
        )
    if pre_commit:
        results.append(
            _scaffold_file(
                root / ".pre-commit-config.yaml",
                PRE_COMMIT_TEMPLATE,
                force=force,
                description="Created .pre-commit-config.yaml with tokenwise-scan hook",
            )
        )
    return results
