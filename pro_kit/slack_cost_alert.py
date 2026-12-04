#!/usr/bin/env python3
"""Zero-dependency Slack/Discord webhook alert for daily TokenWise usage audits."""

import argparse
import json
import os
import subprocess
import sys
import urllib.request


def main() -> int:
    parser = argparse.ArgumentParser(description="Send TokenWise audit alert to Slack/Discord.")
    parser.add_argument("logfile", help="Path to JSONL/JSON/CSV usage log")
    parser.add_argument("--max-cost", type=float, default=25.0, help="Alert threshold in USD")
    parser.add_argument("--webhook-url", default=os.environ.get("SLACK_WEBHOOK_URL", ""), help="Slack or Discord webhook URL")
    args = parser.parse_args()

    proc = subprocess.run(
        [sys.executable, "-m", "tokenwise", "audit", args.logfile, "--json"],
        capture_output=True,
        text=True,
        check=True,
    )
    report = json.loads(proc.stdout)
    total = report["total_cost_usd"]
    savings = report["potential_savings_usd"]

    if total <= args.max_cost:
        print(f"OK: ${total:.4f} <= ${args.max_cost:.2f} threshold.")
        return 0

    msg = (
        f":warning: *TokenWise Budget Alert*: `{args.logfile}` reached *${total:.2f}* "
        f"(threshold: ${args.max_cost:.2f}). Potential routing savings: *${savings:.2f}*."
    )
    if not args.webhook_url:
        print(msg)
        return 2

    req = urllib.request.Request(
        args.webhook_url,
        data=json.dumps({"text": msg, "content": msg}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        print(f"Alert sent (HTTP {resp.status}).")
    return 2


if __name__ == "__main__":
    sys.exit(main())
