import tempfile
import unittest
from pathlib import Path
from tokenwise.scanner import scan_path


class TestScanner(unittest.TestCase):
    def test_scan_detects_expensive_model_and_missing_max_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "app.py"
            p.write_text(
                'resp = client.chat.completions.create(model="gpt-4", messages=[])\n',
                encoding="utf-8",
            )
            report = scan_path(tmp)
            self.assertEqual(report.files_scanned, 1)
            kinds = {f.kind for f in report.findings}
            self.assertIn("expensive_model", kinds)
            self.assertIn("missing_max_tokens", kinds)

    def test_scan_efficient_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fast.py"
            p.write_text(
                'resp = client.chat.completions.create(model="gpt-4o-mini", max_tokens=200)\n',
                encoding="utf-8",
            )
            report = scan_path(tmp)
            actionable = [f for f in report.findings if f.severity != "info"]
            self.assertEqual(len(actionable), 0)


if __name__ == "__main__":
    unittest.main()
