import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from scientific_memory import ScientificMemory, IntegrityError, canonical


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "experiments.sqlite"
        self.store = ScientificMemory(self.path)

    def test_cache_hit(self):
        first = self.store.run("describe", values=[1, 2, 3])
        second = self.store.run("describe", values=[1, 2, 3])
        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertEqual(first["result"], second["result"])
        self.assertEqual(first["key"], second["key"])

    def test_persistence(self):
        first = self.store.run("describe", values=[4, 5])
        self.assertEqual(ScientificMemory(self.path).restore(first["key"])["result"], first["result"])

    def test_parameter_order(self):
        a = self.store.run("monte_carlo_pi", samples=100, seed=7)
        b = self.store.run("monte_carlo_pi", seed=7, samples=100)
        self.assertEqual(a["key"], b["key"])

    def test_version_namespace(self):
        a = self.store.run("describe", values=[1])
        with patch("scientific_memory.ENGINE", "future"):
            b = self.store.run("describe", values=[1])
        self.assertNotEqual(a["key"], b["key"])

    def test_history_filter(self):
        self.store.run("describe", values=[1])
        self.store.run("monte_carlo_pi", samples=100)
        self.assertEqual(len(self.store.history()), 2)
        self.assertEqual(len(self.store.history(operation="describe")), 1)

    def test_corrupt_result(self):
        a = self.store.run("describe", values=[1])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE experiments SET result = '{}'")
        with self.assertRaises(IntegrityError):
            self.store.restore(a["key"])

    def test_corrupt_request(self):
        self.store.run("describe", values=[1])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE experiments SET request = '{}'") 
        with self.assertRaises(IntegrityError):
            self.store.history()

    def test_retention(self):
        with patch("scientific_memory.MAX_RECORDS", 3):
            for n in range(5):
                self.store.run("describe", values=[n])
        self.assertEqual(len(self.store.history()), 3)
        self.assertEqual(self.store.history()[0]["result"]["mean"], 4)

    def test_unknown_operation(self):
        with self.assertRaises(ValueError):
            self.store.run("unknown")

    def test_invalid_history_limit(self):
        with self.assertRaises(ValueError):
            self.store.history(0)

    def test_nonfinite(self):
        with self.assertRaises(ValueError):
            self.store.run("describe", values=[float("nan")])

    def test_budget(self):
        with self.assertRaises(ValueError):
            canonical("x" * 131073)

    def test_failed_calculation_not_cached(self):
        with self.assertRaises(ValueError):
            self.store.run("describe", values=[])
        self.assertEqual(self.store.history(), [])

    def test_restore_missing(self):
        with self.assertRaises(KeyError):
            self.store.restore("0" * 64)

    def test_corrupt_operation(self):
        self.store.run("describe", values=[1])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE experiments SET operation = 'regression'")
        with self.assertRaises(IntegrityError):
            self.store.history()

    def test_future_schema(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA user_version = 99")
        with self.assertRaises(RuntimeError):
            ScientificMemory(self.path)

    def test_exact_math_cache(self):
        first = self.store.run("exact_evaluate", coefficients=["1/3", "2/3"], x="1/2")
        second = self.store.run("exact_evaluate", coefficients=["1/3", "2/3"], x="1/2")
        self.assertEqual(first["result"], "2/3")
        self.assertTrue(second["cached"])
        self.assertEqual(self.store.restore(first["key"])["result"], "2/3")

    def test_numerical_math_cache(self):
        result = self.store.run("bisect_root", coefficients=[-2, 0, 1], lower=0, upper=2)
        self.assertTrue(result["result"]["converged"])
        self.assertAlmostEqual(result["result"]["root"], 2**0.5, places=8)
