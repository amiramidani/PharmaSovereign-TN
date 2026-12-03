"""
PharmaSovereign-TN - Week 2.
Unit tests for pharmaceutical shortage prediction.
"""

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "backend"))

from tunisovereign_core.pharma_shortage import (
    predict_shortage,
)


class TestPharmaShortage(unittest.TestCase):

    def test_sufficient_stock(self):
        result = predict_shortage(50, 100)

        self.assertEqual(
            result["forecasted_deficit_24h"], 0
        )
        self.assertEqual(
            result["shortage_risk"], 0
        )

    def test_insufficient_stock(self):
        result = predict_shortage(100, 60)

        self.assertEqual(
            result["forecasted_deficit_24h"], 40
        )
        self.assertEqual(
            result["shortage_risk"], 1
        )

    def test_zero_stock(self):
        result = predict_shortage(75, 0)

        self.assertEqual(
            result["forecasted_deficit_24h"], 75
        )
        self.assertEqual(
            result["shortage_risk"], 1
        )

    def test_exact_stock(self):
        result = predict_shortage(50, 50)

        self.assertEqual(
            result["forecasted_deficit_24h"], 0
        )
        self.assertEqual(
            result["shortage_risk"], 0
        )

    def test_confirmed_replenishment(self):
        result = predict_shortage(100, 60, 50)

        self.assertEqual(
            result["available_supply"], 110
        )
        self.assertEqual(
            result["forecasted_deficit_24h"], 0
        )

    def test_partial_replenishment(self):
        result = predict_shortage(100, 60, 20)

        self.assertEqual(
            result["forecasted_deficit_24h"], 20
        )
        self.assertEqual(
            result["shortage_risk"], 1
        )

    def test_zero_demand(self):
        result = predict_shortage(0, 0)

        self.assertEqual(
            result["forecasted_deficit_24h"], 0
        )
        self.assertEqual(
            result["shortage_risk"], 0
        )

    def test_vectorized_predictions(self):
        result = predict_shortage(
            [100, 50, 80],
            [60, 70, 80],
            [10, 0, 0],
        )

        np.testing.assert_array_equal(
            result["forecasted_deficit_24h"],
            [30, 0, 0],
        )

        np.testing.assert_array_equal(
            result["shortage_risk"],
            [1, 0, 0],
        )

    def test_scalar_broadcasting(self):
        result = predict_shortage(
            [100, 50, 80],
            60,
        )

        np.testing.assert_array_equal(
            result["forecasted_deficit_24h"],
            [40, 0, 20],
        )

    def test_negative_demand_rejection(self):
        with self.assertRaises(ValueError):
            predict_shortage(-1, 50)

    def test_negative_stock_rejection(self):
        with self.assertRaises(ValueError):
            predict_shortage(50, -1)

    def test_negative_replenishment_rejection(self):
        with self.assertRaises(ValueError):
            predict_shortage(50, 20, -5)

    def test_nan_rejection(self):
        with self.assertRaises(ValueError):
            predict_shortage(np.nan, 50)

    def test_infinite_value_rejection(self):
        with self.assertRaises(ValueError):
            predict_shortage(50, np.inf)

    def test_incompatible_dimensions(self):
        with self.assertRaises(ValueError):
            predict_shortage(
                [10, 20],
                [10, 20, 30],
            )


if __name__ == "__main__":
    unittest.main()
