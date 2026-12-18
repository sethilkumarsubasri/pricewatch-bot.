import csv
import os
import tempfile
import unittest

from pricewatch.cli import main
from pricewatch.engine import check_once, is_triggered
from pricewatch.notifiers import Notifier
from pricewatch.providers import MockProvider, PriceProvider, ProviderError
from pricewatch.report import export_csv, summarize
from pricewatch.scheduler import Scheduler
from pricewatch.storage import Storage


class FixedProvider(PriceProvider):
    def __init__(self, prices):
        self.prices = prices

    def get_prices(self, assets, currency):
        return {a: self.prices[a] for a in assets if a in self.prices}


class FailingProvider(PriceProvider):
    def get_prices(self, assets, currency):
        raise ProviderError("boom")


class Capture(Notifier):
    def __init__(self):
        self.sent = []

    def send(self, subject, body):
        self.sent.append((subject, body))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "t.db")
        self.storage = Storage(self.db)

    def tearDown(self):
        self.storage.close()
        self.tmp.cleanup()


class TestEngine(Base):
    def test_above_triggers_and_deactivates(self):
        self.storage.add_alert("bitcoin", "above", 100)
        cap = Capture()
        fired = check_once(self.storage, FixedProvider({"bitcoin": 150}), [cap])
        self.assertEqual(len(fired), 1)
        self.assertEqual(len(cap.sent), 1)
        self.assertEqual(self.storage.list_alerts(only_active=True), [])
        # second cycle must not re-fire
        self.assertEqual(check_once(self.storage, FixedProvider({"bitcoin": 150}), [cap]), [])

    def test_below_and_not_triggered(self):
        a = self.storage.add_alert("ethereum", "below", 50)
        self.assertFalse(is_triggered(a, 60))
        self.assertTrue(is_triggered(a, 50))

    def test_provider_failure_is_survivable(self):
        self.storage.add_alert("bitcoin", "above", 1)
        self.assertEqual(check_once(self.storage, FailingProvider(), [Capture()]), [])
        self.assertEqual(len(self.storage.list_alerts(only_active=True)), 1)

    def test_broken_notifier_does_not_block_others(self):
        class Bad(Notifier):
            def send(self, s, b):
                raise RuntimeError("x")

        self.storage.add_alert("bitcoin", "above", 1)
        cap = Capture()
        check_once(self.storage, FixedProvider({"bitcoin": 5}), [Bad(), cap])
        self.assertEqual(len(cap.sent), 1)


class TestStorageAndReport(Base):
    def test_validation(self):
        with self.assertRaises(ValueError):
            self.storage.add_alert("bitcoin", "sideways", 5)
        with self.assertRaises(ValueError):
            self.storage.add_alert("bitcoin", "above", -1)

    def test_summary_and_csv(self):
        for p in (10, 20, 30):
            self.storage.record_price("bitcoin", "usd", p)
        row = summarize(self.storage)[0]
        self.assertEqual((row["min"], row["max"], row["avg"]), (10, 30, 20))
        self.assertAlmostEqual(row["change_pct"], 200.0)
        path = os.path.join(self.tmp.name, "o.csv")
        self.assertEqual(export_csv(self.storage, path), 3)
        with open(path) as fh:
            self.assertEqual(len(list(csv.reader(fh))), 4)


class TestSchedulerAndProvider(unittest.TestCase):
    def test_scheduler_runs_n_times(self):
        calls = []
        runs = Scheduler(lambda: calls.append(1), 0.1, sleep=lambda s: None).run(
            max_runs=3, install_signals=False)
        self.assertEqual((runs, len(calls)), (3, 3))

    def test_scheduler_survives_crash(self):
        def bad():
            raise RuntimeError("x")
        self.assertEqual(Scheduler(bad, 0.1, sleep=lambda s: None).run(max_runs=2, install_signals=False), 2)

    def test_mock_provider_deterministic(self):
        a = MockProvider(seed=1).get_prices(["bitcoin"], "usd")
        b = MockProvider(seed=1).get_prices(["bitcoin"], "usd")
        self.assertEqual(a, b)


class TestCLI(Base):
    def test_end_to_end(self):
        base = ["--db", self.db, "--provider", "mock"]
        self.assertEqual(main(base + ["add", "bitcoin", "above", "1"]), 0)
        self.assertEqual(main(base + ["check"]), 0)
        self.assertEqual(self.storage.list_alerts(only_active=True), [])
        self.assertEqual(main(base + ["history", "bitcoin"]), 0)
        self.assertEqual(main(base + ["report"]), 0)
        self.assertEqual(main(base + ["remove", "999"]), 1)

    def test_bad_input_returns_error(self):
        self.assertEqual(main(["--db", self.db, "add", "bitcoin", "above", "-5"]), 2)


if __name__ == "__main__":
    unittest.main()
