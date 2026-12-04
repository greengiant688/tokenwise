"""Zero-dependency token and cost estimator for prompts and files."""

import math
import re
from dataclasses import dataclass
from typing import Dict, List, Optional

from .pricing import MODEL_REGISTRY, estimate_cost, get_model


@dataclass
class EstimateResult:
    char_count: int
    word_count: int
    estimated_input_tokens: int
    estimated_output_tokens: int
    monthly_requests: int
    estimates: List[Dict[str, object]]


def count_tokens_approx(text: str) -> int:
    """
    Approximate token count without external tokenizer dependencies.
    Uses a hybrid character + whitespace/punctuation heuristic calibrated
    against cl100k_base (~3.8-4.0 chars/token for English/code).
    """
    if not text:
        return 0
    chars = len(text)
    words = len(re.findall(r"\S+", text))
    # Blend char-based (chars/4) and word-based (words*1.33)
    char_est = chars / 4.0
    word_est = words * 1.33
    return max(1, int(math.ceil(0.6 * char_est + 0.4 * word_est)))


def estimate_text_cost(
    text: str,
    model_ids: Optional[List[str]] = None,
    output_tokens: int = 500,
    monthly_requests: int = 10_000,
) -> EstimateResult:
    """Estimate token count and costs for a given prompt/text."""
    input_tokens = count_tokens_approx(text)
    words = len(re.findall(r"\S+", text))

    if model_ids:
        targets = [m for mid in model_ids if (m := get_model(mid)) is not None]
    else:
        targets = [
            MODEL_REGISTRY["gpt-4o"],
            MODEL_REGISTRY["gpt-4o-mini"],
            MODEL_REGISTRY["claude-3-5-sonnet-20241022"],
            MODEL_REGISTRY["claude-3-5-haiku-20241022"],
            MODEL_REGISTRY["gemini-1.5-pro"],
            MODEL_REGISTRY["gemini-2.0-flash"],
        ]

    rows: List[Dict[str, object]] = []
    for m in targets:
        per_req = estimate_cost(m.model_id, input_tokens, output_tokens) or 0.0
        monthly = per_req * monthly_requests
        rows.append(
            {
                "model": m.model_id,
                "provider": m.provider,
                "tier": m.tier,
                "cost_per_request_usd": round(per_req, 6),
                "cost_per_1k_requests_usd": round(per_req * 1000, 4),
                "monthly_cost_usd": round(monthly, 2),
            }
        )

    rows.sort(key=lambda r: float(r["monthly_cost_usd"]))  # type: ignore[arg-type]

    return EstimateResult(
        char_count=len(text),
        word_count=words,
        estimated_input_tokens=input_tokens,
        estimated_output_tokens=output_tokens,
        monthly_requests=monthly_requests,
        estimates=rows,
    )
