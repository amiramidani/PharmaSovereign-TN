"""Independent synthetic scenario, never writes to the evaluation dataset or DB."""
from datetime import date, timedelta
from pathlib import Path
import hashlib
import joblib
import numpy as np
import pandas as pd
import sklearn
from backend.tunisovereign_core.pharma_inventory_features import FEATURE_COLUMNS, next_day_inventory_features
from backend.tunisovereign_core.pharma_shortage import predict_shortage

KEYS = ['pharmacy_node_id', 'gtin']

def simulate_and_forecast(source, artifact, as_of):
    if type(as_of) is not date:
        raise ValueError('Expected reference date')
    if artifact['features'] != FEATURE_COLUMNS or artifact['horizon_days'] != 1:
        raise ValueError('Incompatible forecast artifact')
    if artifact['sklearn_version'] != sklearn.__version__:
        raise ValueError('Incompatible sklearn version')
    df = source.copy()
    df['date'] = pd.to_datetime(df['date'], errors='raise')
    if not df['is_synthetic'].eq(True).all():
        raise ValueError('Only synthetic source data permitted')
    if df.duplicated(KEYS + ['date']).any():
        raise ValueError('Duplicate source records')
    df = df[df.date <= pd.Timestamp(as_of)].sort_values(KEYS + ['date'])
    if df.empty:
        raise ValueError('No historical data')
    dates = pd.date_range(end=as_of, periods=60, freq='D')
    tomorrow = as_of + timedelta(days=1)
    rows, features = [], []
    for (node, gtin), group in df.groupby(KEYS, sort=True):
        g = group.tail(180)
        if len(g) < 28 or not np.isfinite(g.demand_quantity).all() or (g.demand_quantity < 0).any():
            raise ValueError('Invalid or insufficient historical demand')
        seed = int.from_bytes(hashlib.sha256(f'pharma-v1|{node}|{gtin}|{as_of}'.encode()).digest()[:8], 'big')
        rng = np.random.default_rng(seed)
        base = max(1, int(round(g.demand_quantity.median())))
        stock, pending, demands = base * 8, {}, []
        for i, day in enumerate(dates):
            weekday = g[g.date.dt.dayofweek == day.dayofweek].demand_quantity.to_numpy()
            if not len(weekday):
                weekday = g.demand_quantity.to_numpy()
            demand = int(rng.choice(weekday))
            stock += pending.pop(i, 0)
            stock -= min(stock, demand)
            demands.append(demand)
            position = stock + sum(pending.values())
            if position <= 4 * base:
                lead = int(rng.integers(2, 6))
                if rng.random() < .12:
                    lead += int(rng.integers(3, 8))
                pending[i+lead] = pending.get(i+lead, 0) + 10*base-position
        features.append(next_day_inventory_features(dates, demands, tomorrow))
        last = g.iloc[-1]
        rows.append(dict(pharmacy_node_id=str(node), gtin=str(gtin), pharmacy_node=last.pharmacy_node,
                         governorate=last.governorate, available_stock=stock, as_of=as_of.isoformat(),
                         date=tomorrow.isoformat(), is_synthetic=True, history_size=len(demands)))
    x = pd.concat(features, ignore_index=True)[FEATURE_COLUMNS]
    model = artifact['model']
    if model is not None:
        demand = np.asarray(model.predict(x), dtype=float)
    else:
        col = {'Persistence':'demand_lag_1','MovingAverage7':'demand_mean_7','MovingAverage28':'demand_mean_28'}[artifact['selected_method']]
        demand = x[col].to_numpy(dtype=float)
    if demand.shape != (len(rows),) or not np.isfinite(demand).all():
        raise ValueError('Invalid model predictions')
    out = pd.DataFrame(rows)
    out['predicted_demand'] = np.maximum(demand, 0)
    result = predict_shortage(out.predicted_demand, out.available_stock, confirmed_replenishment=0)
    out['forecasted_deficit_24h'] = result['forecasted_deficit_24h']
    out['predicted_shortage'] = result['shortage_risk']
    out['model'] = artifact['selected_method']
    return out


def compute(root, as_of):
    root = Path(root)
    src = pd.read_csv(root/'data/pharma_inventory.csv', dtype={'gtin':str,'pharmacy_node_id':str})
    if len(src) != 109500:
        raise ValueError('Unexpected canonical evaluation dataset size')
    artifact = joblib.load(root/'artifacts/pharma_demand_forecast.joblib')
    return simulate_and_forecast(src, artifact, as_of)
