"""Codebase & prompt scanner for expensive LLM model references and cost risks."""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Set

from .estimator import count_tokens_approx
from .pricing import MODEL_REGISTRY, get_model

SCANNABLE_EXTENSIONS: Set[str] = {
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".md",
    ".txt",
    ".env",
}

IGNORE_DIRS: Set[str] = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    ".mypy_cache",
    ".pytest_cache",
}

# Build regex matching known model IDs in quotes or assignments
_SORTED_MODELS = sorted(MODEL_REGISTRY.keys(), key=len, reverse=True)
MODEL_PATTERN = re.compile(
    r"""(?<![a-zA-Z0-9_-])(""" + "|".join(re.escape(m) for m in _SORTED_MODELS) + r""")(?![a-zA-Z0-9_-])""",
    re.IGNORECASE,
)

# Detect large multiline string literals (potential bloated system prompts)
MULTILINE_PROMPT_RE = re.compile(r'("""[\s\S]{800,}?"""|\'\'\'[\s\S]{800,}?\'\'\'|`[\s\S]{800,}?`)')


@dataclass
class Finding:
    file: str
    line: int
    severity: str  # "high", "medium", "info"
    kind: str  # "expensive_model", "model_reference", "large_prompt", "missing_max_tokens"
    model: str
    message: str
    recommendation: str


@dataclass
class ScanReport:
    root: str
    files_scanned: int
    findings: List[Finding] = field(default_factory=list)
    model_counts: Dict[str, int] = field(default_factory=dict)


def _should_scan(path: Path) -> bool:
    if path.suffix.lower() in SCANNABLE_EXTENSIONS:
        return True
    if path.name.startswith(".env"):
        return True
    return False


def scan_path(target: str) -> ScanReport:
    """Scan a file or directory for LLM cost optimization opportunities."""
    root_path = Path(target).resolve()
    report = ScanReport(root=str(root_path), files_scanned=0)

    if not root_path.exists():
        raise FileNotFoundError(f"Path not found: {target}")

    files: List[Path] = []
    if root_path.is_file():
        files = [root_path]
    else:
        for dirpath, dirnames, filenames in os.walk(root_path):
            dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS and not d.startswith(".")]
            for fname in filenames:
                fpath = Path(dirpath) / fname
                if _should_scan(fpath):
                    files.append(fpath)

    for fpath in sorted(files):
        try:
            content = fpath.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        report.files_scanned += 1
        rel_path = str(fpath.relative_to(root_path)) if root_path.is_dir() else fpath.name
        lines = content.splitlines()

        has_completion_call = any(
            kw in content for kw in ("chat.completions.create", "messages.create", "generate_content", "ChatOpenAI", "ChatAnthropic")
        )
        has_max_tokens = any(kw in content for kw in ("max_tokens", "max_output_tokens", "max_completion_tokens"))

        if has_completion_call and not has_max_tokens:
            report.findings.append(
                Finding(
                    file=rel_path,
                    line=1,
                    severity="medium",
                    kind="missing_max_tokens",
                    model="-",
                    message="LLM API call detected without explicit max_tokens / max_output_tokens cap.",
                    recommendation="Set max_tokens / max_output_tokens to bound worst-case output spend.",
                )
            )

        for idx, line_text in enumerate(lines, start=1):
            for match in MODEL_PATTERN.finditer(line_text):
                raw_model = match.group(1)
                pricing = get_model(raw_model)
                if not pricing:
                    continue
                report.model_counts[pricing.model_id] = report.model_counts.get(pricing.model_id, 0) + 1

                if pricing.recommended_alternative:
                    alt = get_model(pricing.recommended_alternative)
                    alt_str = (
                        f"Switch routine/non-frontier calls to `{alt.model_id}` "
                        f"(${alt.input_per_1m:.2f}/${alt.output_per_1m:.2f} per 1M vs "
                        f"${pricing.input_per_1m:.2f}/${pricing.output_per_1m:.2f})."
                        if alt
                        else pricing.notes
                    )
                    sev = "high" if pricing.input_per_1m >= 10.0 else "medium"
                    report.findings.append(
                        Finding(
                            file=rel_path,
                            line=idx,
                            severity=sev,
                            kind="expensive_model",
                            model=pricing.model_id,
                            message=f"Frontier/legacy model `{pricing.model_id}` referenced.",
                            recommendation=alt_str,
                        )
                    )
                else:
                    report.findings.append(
                        Finding(
                            file=rel_path,
                            line=idx,
                            severity="info",
                            kind="model_reference",
                            model=pricing.model_id,
                            message=f"Cost-efficient model `{pricing.model_id}` referenced.",
                            recommendation=pricing.notes or "Already using an efficient model tier.",
                        )
                    )

        for m in MULTILINE_PROMPT_RE.finditer(content):
            block = m.group(0)
            toks = count_tokens_approx(block)
            if toks >= 600:
                line_num = content[: m.start()].count("\n") + 1
                report.findings.append(
                    Finding(
                        file=rel_path,
                        line=line_num,
                        severity="medium" if toks < 1500 else "high",
                        kind="large_prompt",
                        model="-",
                        message=f"Large inline prompt literal (~{toks} tokens).",
                        recommendation="Trim redundant instructions, minify schemas, or enable prompt caching.",
                    )
                )

    return report
