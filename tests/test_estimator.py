import unittest
from tokenwise.estimator import count_tokens_approx, estimate_text_cost


class TestEstimator(unittest.TestCase):
    def test_count_tokens_empty(self):
        self.assertEqual(count_tokens_approx(""), 0)

    def test_count_tokens_nonzero(self):
        toks = count_tokens_approx("Hello world, this is a prompt for an LLM.")
        self.assertGreaterEqual(toks, 8)
        self.assertLessEqual(toks, 20)

    def test_estimate_text_cost(self):
        res = estimate_text_cost("Summarize this document.", output_tokens=200, monthly_requests=1000)
        self.assertGreater(res.estimated_input_tokens, 0)
        self.assertEqual(len(res.estimates), 6)
        # Sorted cheapest first
        costs = [e["monthly_cost_usd"] for e in res.estimates]
        self.assertEqual(costs, sorted(costs))


if __name__ == "__main__":
    unittest.main()
