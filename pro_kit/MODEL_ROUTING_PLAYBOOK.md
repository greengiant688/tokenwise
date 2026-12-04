# LLM Model-Routing & FinOps Playbook

## 1. The 80/20 Routing Matrix

| Task Type | Expensive Default | Recommended Route | Typical Savings |
| :--- | :--- | :--- | :--- |
| Classification / Tagging / Intent | `gpt-4o` / `claude-3-5-sonnet` | `gpt-4o-mini` / `gemini-2.0-flash` | **90–94%** |
| JSON Extraction / Formatting | `gpt-4o` | `gpt-4o-mini` | **~94%** |
| Summarization (Short/Medium) | `claude-3-5-sonnet` | `claude-3-5-haiku` / `gemini-2.0-flash` | **73–96%** |
| Hard Multi-Step Reasoning / Code | `o1` / `claude-3-opus` | `o3-mini` / `claude-3-5-sonnet` | **80–92%** |

## 2. Three Non-Negotiable Production Guardrails
1. **Always set `max_tokens`**: Unbounded completions are the #1 cause of runaway agent bills.
2. **Gate PRs in CI**: Run `tokenwise scan . --fail-on-high` on every PR touching LLM call sites.
3. **Audit logs daily**: Run `tokenwise audit usage.jsonl --max-cost <DAILY_CAP>` in cron or GitHub Actions.
