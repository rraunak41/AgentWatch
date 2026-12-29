import unittest
from unittest.mock import patch, MagicMock
import agentwatch as aw


class OversightTests(unittest.TestCase):
    def test_contract_and_retry(self):
        for seed in range(25):
            for case in aw.CASES:
                t = aw.run(seed, case)
                self.assertEqual(bool(t["checks"]["Row verifier"]), t["invalid"])
                if t["invalid"]:
                    self.assertEqual(aw.verify(t["source"], t["repair"]), [])
                else:
                    self.assertIsNone(t["repair"])

    def test_swaps_preserve_totals(self):
        t = aw.run(1, "swapped balances")
        self.assertFalse(t["checks"]["Aggregate monitor"])
        self.assertEqual(len(t["checks"]["Row verifier"]), 2)

    def test_first_record_and_blank(self):
        rows = [dict(id="1", cents=0, email=" "), dict(id="1", cents=3, email="x")]
        self.assertEqual(aw.execute(rows, "clean"), [dict(id="1", cents=0, email="")])

    def test_quarantine(self):
        with patch.object(aw, "execute", return_value=[]):
            with self.assertRaisesRegex(RuntimeError, "Quarantined"):
                aw.run(2, "lost row")

    def test_hybrid_catches_missed_error(self):
        with patch.object(aw, "review", return_value=[]):
            t = aw.run(1, "amount drift", "stub")
            self.assertTrue(t["checks"]["Hybrid"])
            self.assertFalse(t["checks"]["Ollama"])

    def test_invalid_review(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = '{"response":"{}"}'
        with patch.object(aw, "urlopen", return_value=response):
            with self.assertRaises(ValueError):
                aw.review("stub", [], [])

    def test_totals(self):
        metrics = aw.summarize([aw.run(0, case) for case in aw.CASES])
        self.assertEqual(metrics["Aggregate monitor"], dict(tp=3, fn=3, fp=0, tn=2))


class LiveTests(unittest.TestCase):
    def test_malformed(self):
        import live
        with patch("live.generate", return_value={"rows": [{"cents": True}]}):
            self.assertEqual(live.trial(1, "a", "b")["status"], "schema failure")

    def test_feedback(self):
        import live
        rows = aw.fixture(0)
        for case, status in [("clean", "repaired"), ("lost row", "quarantined")]:
            outputs = [{"rows": aw.execute(rows, c)} for c in ("amount drift", case)]
            with patch("live.generate", side_effect=outputs) as generate, patch("live.review", return_value=[]):
                t = live.trial(0, "a", "b")
                self.assertEqual(t["status"], status)
                self.assertTrue(generate.call_args.args[2])
                self.assertTrue(t["checks"]["Hybrid"])

    def test_false_alarm(self):
        import live
        with patch("live.generate", return_value={"rows": aw.execute(aw.fixture(2), "clean")}), \
                patch("live.review", side_effect=[[], ["suspicious"]]):
            self.assertEqual(live.trial(2, "a", "b")["status"], "manual review")
