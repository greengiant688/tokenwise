"""CLI entrypoint for tokenwise."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import List, Optional

from . import __version__
from .auditor import audit_usage_log, export_audit_html
from .estimator import estimate_text_cost
from .mcp_server import serve_stdio
from .pricing import list_models
from .scaffolder import run_init
from .scanner import scan_path


def _print_scan_text(report, show_info: bool = False) -> None:
    print(f"tokenwise scan: {report.root}")
    print(f"Files scanned: {report.files_scanned}")
    if report.model_counts:
        counts_str = ", ".join(f"{k} ({v})" for k, v in sorted(report.model_counts.items()))
        print(f"Models detected: {counts_str}")
    print()

    findings = [f for f in report.findings if show_info or f.severity != "info"]
    if not findings:
        print("No optimization warnings found.")
        return

    for f in findings:
        tag = f"[{f.severity.upper()}]"
        print(f"{tag:8} {f.file}:{f.line} — {f.message}")
        print(f"         -> {f.recommendation}")


def _print_scan_markdown(report, show_info: bool = False) -> None:
    findings = [f for f in report.findings if show_info or f.severity != "info"]
    print("## tokenwise Scan Report\n")
    print(f"- **Target**: `{report.root}`")
    print(f"- **Files scanned**: {report.files_scanned}")
    print(f"- **Actionable findings**: {len(findings)}\n")
    if findings:
        print("| Severity | Location | Finding | Recommendation |")
        print("| :--- | :--- | :--- | :--- |")
        for f in findings:
            print(f"| {f.severity.upper()} | `{f.file}:{f.line}` | {f.message} | {f.recommendation} |")


def _print_estimate_text(res) -> None:
    print(f"Estimated Input Tokens: ~{res.estimated_input_tokens} ({res.char_count} chars, {res.word_count} words)")
    print(f"Assumed Output Tokens:  {res.estimated_output_tokens}")
    print(f"Monthly Volume:         {res.monthly_requests:,} requests\n")
    print(f"{'Model':30} {'Provider':10} {'$/1k req':>10} {'$/month':>12}")
    print("-" * 66)
    for row in res.estimates:
        print(
            f"{row['model']:30} {row['provider']:10} "
            f"${row['cost_per_1k_requests_usd']:>9.4f} ${row['monthly_cost_usd']:>11,.2f}"
        )


def _print_audit_text(report) -> None:
    print(f"tokenwise audit: {report.source_file}")
    print(f"Total requests:       {report.total_requests:,} (unknown models: {report.unknown_model_requests})")
    print(f"Total input tokens:   {report.total_input_tokens:,}")
    print(f"Total output tokens:  {report.total_output_tokens:,}")
    print(f"Total estimated cost: ${report.total_cost_usd:,.4f}")
    print(f"Potential savings:    ${report.potential_savings_usd:,.4f} (via model routing)\n")

    if report.by_model:
        print(f"{'Model':30} {'Reqs':>8} {'Cost ($)':>12} {'Savings ($)':>12} {'Alt Model'}")
        print("-" * 86)
        for m in report.by_model:
            alt = m.recommended_alternative or "-"
            print(f"{m.model:30} {m.requests:>8,} {m.total_cost_usd:>12.4f} {m.potential_savings_usd:>12.4f} {alt}")

    if report.top_expensive_requests:
        print("\nTop expensive requests:")
        for r in report.top_expensive_requests:
            print(
                f"  row {r['row']}: {r['model']} task={r['task']} "
                f"in={r['input_tokens']} out={r['output_tokens']} cost=${r['cost_usd']:.6f}"
            )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tokenwise",
        description="Zero-dependency LLM & AI Agent FinOps CLI.",
    )
    parser.add_argument("--version", action="version", version=f"tokenwise {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    # scan
    p_scan = sub.add_parser("scan", help="Scan a codebase or prompt directory for LLM cost risks.")
    p_scan.add_argument("path", nargs="?", default=".", help="File or directory to scan (default: .)")
    p_scan.add_argument("--json", action="store_true", help="Output JSON")
    p_scan.add_argument("--markdown", action="store_true", help="Output Markdown table (great for PR comments)")
    p_scan.add_argument("--all", action="store_true", help="Include info-level findings")
    p_scan.add_argument("--fail-on-high", action="store_true", help="Exit with code 2 if any HIGH severity finding exists")

    # estimate
    p_est = sub.add_parser("estimate", help="Estimate token count and monthly cost for a prompt file or string.")
    group = p_est.add_mutually_exclusive_group(required=True)
    group.add_argument("--file", "-f", help="Path to prompt/text file")
    group.add_argument("--text", "-t", help="Inline prompt text")
    p_est.add_argument("--output-tokens", type=int, default=500, help="Expected output tokens per request (default: 500)")
    p_est.add_argument("--monthly-requests", type=int, default=10_000, help="Monthly request volume (default: 10000)")
    p_est.add_argument("--models", nargs="*", help="Specific model IDs to compare")
    p_est.add_argument("--json", action="store_true", help="Output JSON")

    # audit
    p_audit = sub.add_parser("audit", help="Audit a JSONL/JSON/CSV LLM usage log for cost & routing savings.")
    p_audit.add_argument("logfile", help="Path to JSONL, JSON, or CSV usage log")
    p_audit.add_argument("--top", type=int, default=5, help="Show top N expensive requests (default: 5)")
    p_audit.add_argument("--max-cost", type=float, default=None, help="Exit with code 2 if total estimated cost exceeds this USD threshold")
    p_audit.add_argument("--json", action="store_true", help="Output JSON")
    p_audit.add_argument("--html", help="Export audit report to HTML file")

    # models
    p_models = sub.add_parser("models", help="List supported LLM models and reference pricing.")
    p_models.add_argument("--provider", help="Filter by provider (openai, anthropic, google)")
    p_models.add_argument("--json", action="store_true", help="Output JSON")

    # mcp
    sub.add_parser("mcp", help="Run as a Model Context Protocol (MCP) stdio server.")

    # init
    p_init = sub.add_parser("init", help="Scaffold CI, MCP, and pre-commit configuration files.")
    p_init.add_argument("--dir", default=".", help="Target repository directory (default: .)")
    p_init.add_argument("--mcp", action="store_true", help="Generate/update .mcp.json")
    p_init.add_argument("--ci", action="store_true", help="Generate .github/workflows/tokenwise.yml")
    p_init.add_argument("--pre-commit", action="store_true", help="Generate .pre-commit-config.yaml")
    p_init.add_argument("--all", action="store_true", help="Generate MCP, CI, and pre-commit configs")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing config files")
    p_init.add_argument("--json", action="store_true", help="Output JSON")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "scan":
        report = scan_path(args.path)
        if args.json:
            print(json.dumps(asdict(report), indent=2))
        elif args.markdown:
            _print_scan_markdown(report, show_info=args.all)
        else:
            _print_scan_text(report, show_info=args.all)
        if args.fail_on_high and any(f.severity == "high" for f in report.findings):
            return 2
        return 0

    if args.command == "estimate":
        text = Path(args.file).read_text(encoding="utf-8") if args.file else args.text
        res = estimate_text_cost(
            text=text,
            model_ids=args.models,
            output_tokens=args.output_tokens,
            monthly_requests=args.monthly_requests,
        )
        if args.json:
            print(json.dumps(asdict(res), indent=2))
        else:
            _print_estimate_text(res)
        return 0

    if args.command == "audit":
        report = audit_usage_log(args.logfile, top_n=args.top)
        if args.json:
            print(json.dumps(asdict(report), indent=2))
        elif args.html:
            html_content = export_audit_html(report)
            Path(args.html).write_text(html_content, encoding="utf-8")
            print(f"Audit report exported to {args.html}")
        else:
            _print_audit_text(report)
        if args.max_cost is not None and report.total_cost_usd > args.max_cost:
            return 2
        return 0

    if args.command == "models":
        models = list_models(provider=args.provider)
        if args.json:
            print(json.dumps([asdict(m) for m in models], indent=2))
        else:
            print(f"{'Model ID':30} {'Provider':10} {'In $/1M':>9} {'Out $/1M':>9} {'Tier':10} {'Alt'}")
            print("-" * 92)
            for m in models:
                alt = m.recommended_alternative or "-"
                print(f"{m.model_id:30} {m.provider:10} {m.input_per_1m:>9.3f} {m.output_per_1m:>9.3f} {m.tier:10} {alt}")
        return 0

    if args.command == "mcp":
        return serve_stdio()

    if args.command == "init":
        results = run_init(
            target_dir=args.dir,
            mcp=args.mcp,
            ci=args.ci,
            pre_commit=args.pre_commit,
            all_configs=args.all,
            force=args.force,
        )
        if args.json:
            print(json.dumps([asdict(r) for r in results], indent=2))
        else:
            for r in results:
                print(f"[{r.status.upper():7}] {r.path} — {r.detail}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
