import unittest
import numpy as np
import pandas as pd
from backend.tunisovereign_core.pharma_inventory_features import FEATURE_COLUMNS, build_inventory_features, next_day_inventory_features

class FastInventoryTests(unittest.TestCase):
    def test_equivalence(self):
        rng=np.random.default_rng(24)
        for length in (28, 29, 60):
            for end in ("2025-12-30", "2026-01-01", "2024-02-29"):
                dates=pd.date_range(end=end, periods=length)
                tomorrow=dates[-1]+pd.Timedelta(days=1)
                for demand in (rng.integers(0,500,length), np.zeros(length), np.full(length,42)):
                    historical=next_day_inventory_features(dates,demand,tomorrow)
                    for future in (0,999999):
                        frame=pd.DataFrame({"date":[*dates,tomorrow], "pharmacy_node_id":"n", "gtin":"m", "demand_quantity":[*demand,future], "split":"test"})
                        baseline=build_inventory_features(frame).iloc[-1:][FEATURE_COLUMNS]
                        np.testing.assert_allclose(historical.to_numpy(),baseline.to_numpy(),rtol=1e-10,atol=1e-8)
    def test_reject_gap(self):
        dates=pd.date_range("2025-01-01",periods=30).delete(2)
        with self.assertRaises(ValueError):
            next_day_inventory_features(dates,np.zeros(len(dates)),dates[-1]+pd.Timedelta(days=1))
    def test_reject_negative(self):
        dates=pd.date_range("2025-01-01",periods=28)
        with self.assertRaises(ValueError):
            next_day_inventory_features(dates,np.full(28,-1),dates[-1]+pd.Timedelta(days=1))
