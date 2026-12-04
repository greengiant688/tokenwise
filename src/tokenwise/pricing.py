"""Offline-first LLM model pricing registry and cheaper-alternative recommendations."""

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class ModelPricing:
    model_id: str
    provider: str
    input_per_1m: float  # USD per 1M input tokens
    output_per_1m: float  # USD per 1M output tokens
    context_window: int
    tier: str  # "frontier", "balanced", "fast"
    recommended_alternative: Optional[str] = None
    notes: str = ""


# Prices in USD per 1M tokens (representative public API list prices)
MODEL_REGISTRY: Dict[str, ModelPricing] = {
    # OpenAI
    "gpt-4o": ModelPricing(
        model_id="gpt-4o",
        provider="openai",
        input_per_1m=2.50,
        output_per_1m=10.00,
        context_window=128_000,
        tier="frontier",
        recommended_alternative="gpt-4o-mini",
        notes="Consider gpt-4o-mini for classification, extraction, and routine formatting (~94% cheaper).",
    ),
    "gpt-4o-mini": ModelPricing(
        model_id="gpt-4o-mini",
        provider="openai",
        input_per_1m=0.15,
        output_per_1m=0.60,
        context_window=128_000,
        tier="fast",
        recommended_alternative=None,
        notes="High-efficiency default for structured tasks and routing.",
    ),
    "gpt-4-turbo": ModelPricing(
        model_id="gpt-4-turbo",
        provider="openai",
        input_per_1m=10.00,
        output_per_1m=30.00,
        context_window=128_000,
        tier="frontier",
        recommended_alternative="gpt-4o",
        notes="Legacy high-cost model; gpt-4o is ~75% cheaper and faster.",
    ),
    "gpt-4": ModelPricing(
        model_id="gpt-4",
        provider="openai",
        input_per_1m=30.00,
        output_per_1m=60.00,
        context_window=8_192,
        tier="frontier",
        recommended_alternative="gpt-4o",
        notes="Legacy model; migrating to gpt-4o saves ~90%.",
    ),
    "o1": ModelPricing(
        model_id="o1",
        provider="openai",
        input_per_1m=15.00,
        output_per_1m=60.00,
        context_window=200_000,
        tier="frontier",
        recommended_alternative="o3-mini",
        notes="Reserve for hard multi-step reasoning; use o3-mini or gpt-4o-mini for simpler tasks.",
    ),
    "o3-mini": ModelPricing(
        model_id="o3-mini",
        provider="openai",
        input_per_1m=1.10,
        output_per_1m=4.40,
        context_window=200_000,
        tier="balanced",
        recommended_alternative=None,
        notes="Cost-effective reasoning model.",
    ),
    "gpt-4.1": ModelPricing(
        model_id="gpt-4.1",
        provider="openai",
        input_per_1m=2.00,
        output_per_1m=8.00,
        context_window=1_000_000,
        tier="frontier",
        recommended_alternative="gpt-4.1-mini",
        notes="Use gpt-4.1-mini for routine coding/extraction (~80% cheaper).",
    ),
    "gpt-4.1-mini": ModelPricing(
        model_id="gpt-4.1-mini",
        provider="openai",
        input_per_1m=0.40,
        output_per_1m=1.60,
        context_window=1_000_000,
        tier="balanced",
        recommended_alternative=None,
        notes="Balanced coding and structured output model.",
    ),
    "gpt-4.1-nano": ModelPricing(
        model_id="gpt-4.1-nano",
        provider="openai",
        input_per_1m=0.10,
        output_per_1m=0.40,
        context_window=1_000_000,
        tier="fast",
        recommended_alternative=None,
        notes="Ultra-low-cost OpenAI classification/routing model.",
    ),
    "o4-mini": ModelPricing(
        model_id="o4-mini",
        provider="openai",
        input_per_1m=1.10,
        output_per_1m=4.40,
        context_window=200_000,
        tier="balanced",
        recommended_alternative=None,
        notes="Cost-effective reasoning model.",
    ),
    # Anthropic
    "claude-sonnet-4": ModelPricing(
        model_id="claude-sonnet-4",
        provider="anthropic",
        input_per_1m=3.00,
        output_per_1m=15.00,
        context_window=200_000,
        tier="frontier",
        recommended_alternative="claude-3-5-haiku-20241022",
        notes="Use claude-3-5-haiku for sub-tasks, routing, and summarization (~73% cheaper).",
    ),
    "claude-opus-4": ModelPricing(
        model_id="claude-opus-4",
        provider="anthropic",
        input_per_1m=15.00,
        output_per_1m=75.00,
        context_window=200_000,
        tier="frontier",
        recommended_alternative="claude-sonnet-4",
        notes="Reserve for hardest reasoning; claude-sonnet-4 is ~80% cheaper.",
    ),
    "claude-3-7-sonnet": ModelPricing(
        model_id="claude-3-7-sonnet",
        provider="anthropic",
        input_per_1m=3.00,
        output_per_1m=15.00,
        context_window=200_000,
        tier="frontier",
        recommended_alternative="claude-3-5-haiku-20241022",
        notes="Use claude-3-5-haiku for sub-tasks, routing, and summarization (~73% cheaper).",
    ),
    "claude-3-5-sonnet-20241022": ModelPricing(
        model_id="claude-3-5-sonnet-20241022",
        provider="anthropic",
        input_per_1m=3.00,
        output_per_1m=15.00,
        context_window=200_000,
        tier="frontier",
        recommended_alternative="claude-3-5-haiku-20241022",
        notes="Use claude-3-5-haiku for sub-tasks, routing, and summarization (~73% cheaper).",
    ),
    "claude-3-5-sonnet": ModelPricing(
        model_id="claude-3-5-sonnet",
        provider="anthropic",
        input_per_1m=3.00,
        output_per_1m=15.00,
        context_window=200_000,
        tier="frontier",
        recommended_alternative="claude-3-5-haiku-20241022",
        notes="Use claude-3-5-haiku for sub-tasks, routing, and summarization (~73% cheaper).",
    ),
    "claude-3-5-haiku-20241022": ModelPricing(
        model_id="claude-3-5-haiku-20241022",
        provider="anthropic",
        input_per_1m=0.80,
        output_per_1m=4.00,
        context_window=200_000,
        tier="fast",
        recommended_alternative=None,
        notes="Fast, low-cost Anthropic model.",
    ),
    "claude-3-opus-20240229": ModelPricing(
        model_id="claude-3-opus-20240229",
        provider="anthropic",
        input_per_1m=15.00,
        output_per_1m=75.00,
        context_window=200_000,
        tier="frontier",
        recommended_alternative="claude-3-5-sonnet-20241022",
        notes="Legacy high-cost model; claude-3-5-sonnet is ~80% cheaper.",
    ),
    # Google Gemini
    "gemini-2.5-pro": ModelPricing(
        model_id="gemini-2.5-pro",
        provider="google",
        input_per_1m=1.25,
        output_per_1m=10.00,
        context_window=1_000_000,
        tier="frontier",
        recommended_alternative="gemini-2.5-flash",
        notes="Use gemini-2.5-flash for routine reasoning and high-volume workloads.",
    ),
    "gemini-2.5-flash": ModelPricing(
        model_id="gemini-2.5-flash",
        provider="google",
        input_per_1m=0.15,
        output_per_1m=0.60,
        context_window=1_000_000,
        tier="fast",
        recommended_alternative=None,
        notes="Fast, cost-efficient reasoning and multimodal default.",
    ),
    "gemini-1.5-pro": ModelPricing(
        model_id="gemini-1.5-pro",
        provider="google",
        input_per_1m=1.25,
        output_per_1m=5.00,
        context_window=2_000_000,
        tier="frontier",
        recommended_alternative="gemini-2.0-flash",
        notes="Use gemini-2.0-flash for high-volume or latency-sensitive tasks (~92% cheaper).",
    ),
    "gemini-2.0-flash": ModelPricing(
        model_id="gemini-2.0-flash",
        provider="google",
        input_per_1m=0.10,
        output_per_1m=0.40,
        context_window=1_000_000,
        tier="fast",
        recommended_alternative=None,
        notes="Ultra-low-cost, high-throughput default.",
    ),
    "gemini-1.5-flash": ModelPricing(
        model_id="gemini-1.5-flash",
        provider="google",
        input_per_1m=0.075,
        output_per_1m=0.30,
        context_window=1_000_000,
        tier="fast",
        recommended_alternative=None,
        notes="Low-cost high-throughput model.",
    ),
}


def get_model(model_id: str) -> Optional[ModelPricing]:
    """Look up a model by exact or case-insensitive prefix match."""
    if model_id in MODEL_REGISTRY:
        return MODEL_REGISTRY[model_id]
    lower = model_id.lower().strip()
    if lower in MODEL_REGISTRY:
        return MODEL_REGISTRY[lower]
    for key, val in MODEL_REGISTRY.items():
        if lower.startswith(key) or key.startswith(lower):
            return val
    return None


def list_models(provider: Optional[str] = None) -> List[ModelPricing]:
    """Return all registered models, optionally filtered by provider."""
    models = list(MODEL_REGISTRY.values())
    if provider:
        p = provider.lower().strip()
        models = [m for m in models if m.provider == p]
    return sorted(models, key=lambda m: (m.provider, m.input_per_1m))


def estimate_cost(model_id: str, input_tokens: int, output_tokens: int) -> Optional[float]:
    """Calculate USD cost for given token counts."""
    m = get_model(model_id)
    if not m:
        return None
    return (input_tokens / 1_000_000.0) * m.input_per_1m + (output_tokens / 1_000_000.0) * m.output_per_1m
