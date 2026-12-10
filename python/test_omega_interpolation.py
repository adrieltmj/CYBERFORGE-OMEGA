import unittest
from omega_interpolation import linear_interpolate


class InterpolationTests(unittest.TestCase):
    def test_line(self):
        r = linear_interpolate([0, 1, 3], [1, 3, 7], [3, .5, 0, 2])
        self.assertEqual(r['predictions'], [7, 2, 1, 5])
        self.assertEqual(r['integral'], 12)

    def test_piecewise(self):
        r = linear_interpolate([0, 1, 2], [0, 2, 0], [.25, 1, 1.5])
        self.assertEqual(r['predictions'], [.5, 2, 1])
        self.assertEqual(r['integral'], 2)

    def test_signed_area(self):
        self.assertEqual(linear_interpolate([-1, 1], [-3, 3], [0])['integral'], 0)

    def test_invalid(self):
        cases = [([0, 0], [0, 1], [0]), ([1, 0], [0, 1], [0]),
                 ([0, 1], [0, 1, 2], [0]), ([0, 1], [0, 1], [2]),
                 ([0, 1], [0, float('nan')], [0]), ([0, 1], [0, True], [0]),
                 ([0, 1], [0, 1], []), ([0, 1], [0, 1], [0]*257),
                 ([0, 1], [0, 10**1000], [0])]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                linear_interpolate(*args)

    def test_input_unchanged(self):
        x, y, p = [0, 2], [0, 4], [1]
        result = linear_interpolate(x, y, p)
        result['points'][0] = 0
        self.assertEqual((x, y, p), ([0, 2], [0, 4], [1]))


if __name__ == '__main__':
    unittest.main()
