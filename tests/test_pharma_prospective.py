import unittest
from datetime import date
from pathlib import Path
import pandas as pd
import numpy as np
import sklearn
from backend.tunisovereign_core.pharma_inventory_features import FEATURE_COLUMNS
from dashboard.prospective_inventory import simulate_and_forecast, compute

class ProspectiveTests(unittest.TestCase):
    def test_deterministic_causal_and_balanced(self):
        rows = [{'date':d,'pharmacy_node_id':'n','gtin':'00000009000018','pharmacy_node':'test','governorate':'Tunis','demand_quantity':int(d.day+5),'is_synthetic':True} for d in pd.date_range('2025-01-01',periods=120)]
        df = pd.DataFrame(rows)
        original = df.copy(deep=True)
        art = {'features':FEATURE_COLUMNS,'horizon_days':1,'sklearn_version':sklearn.__version__,'model':None,'selected_method':'Persistence'}
        ref = date(2026,12,8)
        a = simulate_and_forecast(df,art,ref)
        b = simulate_and_forecast(df,art,ref)
        pd.testing.assert_frame_equal(a,b)
        pd.testing.assert_frame_equal(df,original)
        self.assertEqual(a.iloc[0].date,'2026-12-09')
        self.assertEqual(a.iloc[0].history_size,60)
        np.testing.assert_allclose(a.forecasted_deficit_24h,np.maximum(a.predicted_demand-a.available_stock,0))
        future = df.iloc[:1].copy(); future['date']='2026-12-09'; future['demand_quantity']=999999
        pd.testing.assert_frame_equal(a,simulate_and_forecast(pd.concat([df,future]),art,ref))
        df.loc[0,'is_synthetic']=False
        with self.assertRaises(ValueError): simulate_and_forecast(df,art,ref)

    def test_real_versioned_artifact(self):
        root=Path(__file__).resolve().parents[1]
        out=compute(root,date(2026,12,8))
        self.assertEqual(len(out),150)
        self.assertEqual(out.gtin.nunique(),30)
        self.assertEqual(out.pharmacy_node_id.nunique(),5)
        self.assertEqual(set(out.date),{'2026-12-09'})
        self.assertTrue(out.is_synthetic.all())
        self.assertTrue((out.available_stock>=0).all())
        np.testing.assert_allclose(out.forecasted_deficit_24h,np.maximum(out.predicted_demand-out.available_stock,0))
        print('[PASS] Real artifact: 150 series, tomorrow computed, no DB writes; model:',out.model.iloc[0])
