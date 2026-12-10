import statistics
import unittest
from omega_bridge import summarize
from omega_test_support import require_rust_cli

class TestBridge(unittest.TestCase):
    def test_reference(self):
        require_rust_cli(self)
        values = [1.0, 2.0, 3.0, 4.0]
        result = summarize(values)
        self.assertEqual(result["count"], len(values))
        self.assertAlmostEqual(result["mean"], statistics.mean(values))
        self.assertAlmostEqual(result["variance"], statistics.pvariance(values))

    def test_negative(self):
        require_rust_cli(self)
        self.assertEqual(summarize([-3, -1])["max"], -1)

    def test_empty(self):
        with self.assertRaises(ValueError):
            summarize([])

    def test_nonfinite(self):
        with self.assertRaises(ValueError):
            summarize([float("inf")])

    def test_limit(self):
        with self.assertRaises(ValueError):
            summarize(range(257))

if __name__ == "__main__":
    unittest.main()
