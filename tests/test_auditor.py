import tempfile
import unittest
from pathlib import Path
from tokenwise.auditor import audit_usage_log


class TestAuditor(unittest.TestCase):
    def test_audit_jsonl(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "usage.jsonl"
            log.write_text(
                '{"model": "gpt-4", "input_tokens": 1000, "output_tokens": 500, "task": "t1"}\n'
                '{"model": "gpt-4o-mini", "input_tokens": 1000, "output_tokens": 500, "task": "t2"}\n',
                encoding="utf-8",
            )
            report = audit_usage_log(str(log))
            self.assertEqual(report.total_requests, 2)
            self.assertEqual(report.unknown_model_requests, 0)
            self.assertGreater(report.total_cost_usd, 0.05)
            self.assertGreater(report.potential_savings_usd, 0.04)

    def test_audit_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "usage.csv"
            log.write_text(
                "model,input_tokens,output_tokens,task\n"
                "claude-3-5-sonnet,2000,1000,review\n",
                encoding="utf-8",
            )
            report = audit_usage_log(str(log))
            self.assertEqual(report.total_requests, 1)
            self.assertAlmostEqual(report.total_cost_usd, 0.021, places=4)

    def test_export_audit_html(self):
        from tokenwise.auditor import export_audit_html

        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "usage.jsonl"
            log.write_text(
                '{"model": "gpt-4", "input_tokens": 1000, "output_tokens": 500, "task": "<script>alert(1)</script>"}\n',
                encoding="utf-8",
            )
            report = audit_usage_log(str(log))
            html = export_audit_html(report)
            self.assertIn("<!DOCTYPE html>", html)
            self.assertIn("TokenWise FinOps Audit", html)
            self.assertNotIn("<script>alert(1)</script>", html)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)


if __name__ == "__main__":
    unittest.main()
