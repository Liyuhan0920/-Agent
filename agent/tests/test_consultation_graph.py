import os
import unittest

from consultation_graph import evaluate_synthetic


class SyntheticGraphTest(unittest.TestCase):
    def test_success_requires_review_and_never_releases_text(self):
        calls = []
        result = evaluate_synthetic("fictional sample", True, lambda text, records: calls.append(text) or "private candidate")
        self.assertEqual(calls, ["fictional sample"])
        self.assertEqual(result, {"status": "REVIEW_REQUIRED", "record_count": 0})

    def test_admission_rejects_without_invoking_provider(self):
        calls = []
        for text, confirmed in [("fictional", False), ("", True), ("x" * 1001, True)]:
            self.assertEqual(evaluate_synthetic(text, confirmed, lambda value, records: calls.append(value)), {"status": "REJECTED", "record_count": 0})
        self.assertEqual(calls, [])

    def test_provider_failure_or_invalid_response_fails_closed(self):
        def fail(_text, _records):
            raise RuntimeError("secret should not escape")
        for provider in (fail, lambda _text, _records: "", lambda _text, _records: "x" * 8001, lambda _text, _records: None):
            self.assertEqual(evaluate_synthetic("fictional", True, provider), {"status": "PROVIDER_UNAVAILABLE", "record_count": 0})

    def test_selected_records_require_confirmation_and_are_minimized(self):
        records = [{"item": "fictional", "value": "fictional value", "observedOn": None}]
        seen = []
        provider = lambda text, selected: seen.append((text, selected)) or "candidate"
        self.assertEqual(evaluate_synthetic("fictional question", True, provider, records, False), {"status": "REJECTED", "record_count": 0})
        self.assertEqual(seen, [])
        result = evaluate_synthetic("fictional question", True, provider, records, True)
        self.assertEqual(result, {"status": "REVIEW_REQUIRED", "record_count": 1})
        self.assertEqual(seen, [("fictional question", records)])
        self.assertNotIn("fictional value", str(result))
        self.assertEqual(evaluate_synthetic("fictional", True, provider, [{**records[0], "memberId": "forged"}], True)["status"], "REJECTED")

    def test_tracing_environment_is_rejected_before_provider(self):
        calls = []
        previous = os.environ.get("LANGSMITH_TRACING")
        try:
            os.environ["LANGSMITH_TRACING"] = "true"
            with self.assertRaisesRegex(RuntimeError, "refuses enabled tracing"):
                evaluate_synthetic("fictional", True, lambda value, records: calls.append(value))
            self.assertEqual(calls, [])
        finally:
            if previous is None:
                os.environ.pop("LANGSMITH_TRACING", None)
            else:
                os.environ["LANGSMITH_TRACING"] = previous


if __name__ == "__main__":
    unittest.main()
