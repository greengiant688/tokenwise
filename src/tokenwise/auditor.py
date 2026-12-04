"""JSONL and CSV LLM usage log auditor."""

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .pricing import estimate_cost, get_model


@dataclass
class ModelUsageSummary:
    model: str
    requests: int
    input_tokens: int
    output_tokens: int
    total_cost_usd: float
    potential_savings_usd: float
    recommended_alternative: Optional[str]


@dataclass
class AuditReport:
    source_file: str
    total_requests: int
    unknown_model_requests: int
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float
    potential_savings_usd: float
    by_model: List[ModelUsageSummary] = field(default_factory=list)
    top_expensive_requests: List[Dict[str, object]] = field(default_factory=list)


def _parse_int(val: object, default: int = 0) -> int:
    if val is None or val == "":
        return default
    try:
        return int(float(str(val)))
    except (ValueError, TypeError):
        return default


def _load_records(path: Path) -> List[Dict[str, object]]:
    suffix = path.suffix.lower()
    records: List[Dict[str, object]] = []
    if suffix == ".csv":
        with path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                records.append(dict(row))
    else:
        # Treat as JSONL (or JSON array)
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            return []
        if text.startswith("["):
            data = json.loads(text)
            if isinstance(data, list):
                records = [r for r in data if isinstance(r, dict)]
        else:
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                if isinstance(obj, dict):
                    records.append(obj)
    return records


def audit_usage_log(file_path: str, top_n: int = 5) -> AuditReport:
    """Audit a JSONL/JSON/CSV LLM API usage log and compute costs + savings."""
    path = Path(file_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Usage log not found: {file_path}")

    records = _load_records(path)
    report = AuditReport(
        source_file=str(path),
        total_requests=len(records),
        unknown_model_requests=0,
        total_input_tokens=0,
        total_output_tokens=0,
        total_cost_usd=0.0,
        potential_savings_usd=0.0,
    )

    agg: Dict[str, Dict[str, object]] = {}
    scored_requests: List[Dict[str, object]] = []

    for idx, rec in enumerate(records, start=1):
        model_raw = str(rec.get("model") or rec.get("model_id") or "").strip()
        in_tok = _parse_int(rec.get("input_tokens") or rec.get("prompt_tokens") or rec.get("input"))
        out_tok = _parse_int(rec.get("output_tokens") or rec.get("completion_tokens") or rec.get("output"))

        report.total_input_tokens += in_tok
        report.total_output_tokens += out_tok

        pricing = get_model(model_raw) if model_raw else None
        if not pricing:
            report.unknown_model_requests += 1
            continue

        cost = estimate_cost(pricing.model_id, in_tok, out_tok) or 0.0
        alt_cost = cost
        if pricing.recommended_alternative:
            alt_est = estimate_cost(pricing.recommended_alternative, in_tok, out_tok)
            if alt_est is not None:
                alt_cost = alt_est

        savings = max(0.0, cost - alt_cost)
        report.total_cost_usd += cost
        report.potential_savings_usd += savings

        bucket = agg.setdefault(
            pricing.model_id,
            {
                "requests": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "cost": 0.0,
                "savings": 0.0,
                "alt": pricing.recommended_alternative,
            },
        )
        bucket["requests"] = int(bucket["requests"]) + 1  # type: ignore[arg-type]
        bucket["input_tokens"] = int(bucket["input_tokens"]) + in_tok  # type: ignore[arg-type]
        bucket["output_tokens"] = int(bucket["output_tokens"]) + out_tok  # type: ignore[arg-type]
        bucket["cost"] = float(bucket["cost"]) + cost  # type: ignore[arg-type]
        bucket["savings"] = float(bucket["savings"]) + savings  # type: ignore[arg-type]

        scored_requests.append(
            {
                "row": idx,
                "model": pricing.model_id,
                "task": rec.get("task") or rec.get("endpoint") or "-",
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "cost_usd": round(cost, 6),
            }
        )

    for model_id, b in agg.items():
        report.by_model.append(
            ModelUsageSummary(
                model=model_id,
                requests=int(b["requests"]),  # type: ignore[arg-type]
                input_tokens=int(b["input_tokens"]),  # type: ignore[arg-type]
                output_tokens=int(b["output_tokens"]),  # type: ignore[arg-type]
                total_cost_usd=round(float(b["cost"]), 6),  # type: ignore[arg-type]
                potential_savings_usd=round(float(b["savings"]), 6),  # type: ignore[arg-type]
                recommended_alternative=b["alt"],  # type: ignore[arg-type]
            )
        )

    report.by_model.sort(key=lambda s: s.total_cost_usd, reverse=True)
    report.total_cost_usd = round(report.total_cost_usd, 6)
    report.potential_savings_usd = round(report.potential_savings_usd, 6)
    scored_requests.sort(key=lambda r: float(r["cost_usd"]), reverse=True)  # type: ignore[arg-type]
    report.top_expensive_requests = scored_requests[:top_n]
    return report


def export_audit_html(report: AuditReport) -> str:
    """Generate a standalone HTML executive report from an AuditReport."""
    import html as html_lib

    by_model_rows = ""
    for m in report.by_model:
        alt = html_lib.escape(m.recommended_alternative or "-")
        model_esc = html_lib.escape(m.model)
        savings_class = "savings" if m.potential_savings_usd > 0 else ""
        by_model_rows += f"""
        <tr>
            <td><code>{model_esc}</code></td>
            <td style="text-align:right">{m.requests:,}</td>
            <td style="text-align:right">${m.total_cost_usd:,.4f}</td>
            <td style="text-align:right" class="{savings_class}">${m.potential_savings_usd:,.4f}</td>
            <td><code>{alt}</code></td>
        </tr>"""

    top_rows = ""
    for r in report.top_expensive_requests:
        model_esc = html_lib.escape(str(r['model']))
        task_esc = html_lib.escape(str(r['task']))
        top_rows += f"""
        <tr>
            <td>{r['row']}</td>
            <td><code>{model_esc}</code></td>
            <td>{task_esc}</td>
            <td style="text-align:right">{r['input_tokens']:,}</td>
            <td style="text-align:right">{r['output_tokens']:,}</td>
            <td style="text-align:right">${r['cost_usd']:.6f}</td>
        </tr>"""

    source_esc = html_lib.escape(report.source_file)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>TokenWise FinOps Audit Report</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; line-height: 1.5; color: #24292e; max-width: 1000px; margin: 40px auto; padding: 0 20px; background: #f6f8fa; }}
        .card {{ background: white; border: 1px solid #e1e4e8; border-radius: 6px; padding: 24px; margin-bottom: 24px; box-shadow: 0 1px 3px rgba(0,0,0,0.04); }}
        h1, h2 {{ border-bottom: 1px solid #eaecef; padding-bottom: 0.3em; }}
        table {{ width: 100%; border-collapse: collapse; margin: 16px 0; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #e1e4e8; }}
        th {{ background: #f6f8fa; font-weight: 600; }}
        code {{ background: #f3f4f4; padding: 2px 4px; border-radius: 3px; font-family: ui-monospace, SFMono-Regular, SF Mono, Menlo, Consolas, Liberation Mono, monospace; font-size: 85%; }}
        .summary-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 24px; }}
        .stat-card {{ background: #fff; border: 1px solid #e1e4e8; border-radius: 6px; padding: 16px; text-align: center; }}
        .stat-value {{ font-size: 24px; font-weight: bold; color: #0366d6; }}
        .stat-label {{ font-size: 12px; color: #586069; text-transform: uppercase; }}
        .savings {{ color: #28a745; font-weight: bold; }}
        .footer {{ text-align: center; color: #6a737d; font-size: 12px; margin-top: 40px; }}
    </style>
</head>
<body>
    <h1>TokenWise FinOps Audit</h1>
    <p>Source: <code>{source_esc}</code></p>

    <div class="summary-grid">
        <div class="stat-card">
            <div class="stat-label">Total Requests</div>
            <div class="stat-value">{report.total_requests:,}</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">Estimated Cost</div>
            <div class="stat-value">${report.total_cost_usd:,.2f}</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">Potential Savings</div>
            <div class="stat-value" style="color: #28a745;">${report.potential_savings_usd:,.2f}</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">Total Tokens</div>
            <div class="stat-value">{report.total_input_tokens + report.total_output_tokens:,}</div>
        </div>
    </div>

    <div class="card">
        <h2>Spend by Model</h2>
        <table>
            <thead>
                <tr>
                    <th>Model</th>
                    <th style="text-align:right">Requests</th>
                    <th style="text-align:right">Cost (USD)</th>
                    <th style="text-align:right">Potential Savings</th>
                    <th>Recommended Alternative</th>
                </tr>
            </thead>
            <tbody>
                {by_model_rows}
            </tbody>
        </table>
    </div>

    <div class="card">
        <h2>Top Expensive Requests</h2>
        <table>
            <thead>
                <tr>
                    <th>Row</th>
                    <th>Model</th>
                    <th>Task/Endpoint</th>
                    <th style="text-align:right">In Tokens</th>
                    <th style="text-align:right">Out Tokens</th>
                    <th style="text-align:right">Cost (USD)</th>
                </tr>
            </thead>
            <tbody>
                {top_rows}
            </tbody>
        </table>
    </div>

    <div class="footer">
        Generated by <a href="https://github.com/tokenwise" style="color: inherit;">TokenWise</a> &bull; Zero-dependency LLM FinOps
    </div>
</body>
</html>
"""
    return html
