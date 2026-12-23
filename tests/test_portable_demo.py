"""Keep numerical treatments identical to the recorded Python 3.10.11 baseline."""
import unittest

from aew.demo import candidate, naive_sum
from aew.schema import ROOT, load


class NumericalPortability(unittest.TestCase):
    def test_all_original_synthetic_fixtures(self):
        # Recorded before the portability change. These values are observations,
        # including deliberate errors, and never serve as the trusted answer key.
        previous = {
            "dev_cancel": (2.0, 3.0), "dev_mean": (.25, .25), "dev_plain": (10.0, 10.0),
            "dev_signed": (1.0, 1.0), "hold_cancel": (4.0, 7.0),
            "hold_decimal": (.3125, .3125), "hold_plain": (12.5, 12.5),
            "hold_repeat": (0.0, 2.0), "hold_signed": (-1.0, -1.0),
            "hold_small": (9.999999999999999e-06, 9.999999999999999e-06),
        }
        for key, expected in previous.items():
            with self.subTest(task=key):
                ref = load(ROOT/"fixtures"/f"{key}.json")
                actual = tuple(candidate(ref, c)["numeric_answer"] for c in ("naive_sum", "stable_fsum"))
                self.assertEqual(actual, expected)

    def test_sequential_baseline_preserves_input_order(self):
        self.assertEqual(naive_sum([1e16, 1, -1e16]), 0.0)
        self.assertEqual(naive_sum([1e16, -1e16, 1]), 1.0)
