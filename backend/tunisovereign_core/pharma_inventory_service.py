"""
PharmaSovereign-TN - Week 2.
Database-backed demand and shortage forecasting.
"""

from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from .models import MedicineInventorySnapshot

from .pharma_inventory_features import (
    FEATURE_COLUMNS,
    build_inventory_features,
)

from .pharma_shortage import predict_shortage


ROOT = Path(__file__).resolve().parents[2]

ARTIFACT = (
    ROOT / "artifacts"
    / "pharma_demand_forecast.joblib"
)


@lru_cache(maxsize=1)
def get_demand_engine():

    artifact = joblib.load(ARTIFACT)

    if artifact["features"] != FEATURE_COLUMNS:
        raise RuntimeError("Feature configuration mismatch")

    if artifact["sklearn_version"] != sklearn.__version__:
        raise RuntimeError("Scikit-learn version mismatch")

    if artifact["horizon_days"] != 1:
        raise RuntimeError("Invalid forecasting horizon")

    return artifact


def forecast_inventory(
    pharmacy_node_id,
    gtin,
    as_of,
    confirmed_replenishment=0,
    *,
    synthetic=False,
):

    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)

    if type(as_of) is not date:
        raise ValueError("Invalid reference date")

    if (
        not np.isfinite(confirmed_replenishment)
        or confirmed_replenishment < 0
        or int(confirmed_replenishment)
        != confirmed_replenishment
    ):
        raise ValueError("Invalid replenishment")

    qs = (
        MedicineInventorySnapshot.objects.filter(
            pharmacy_node_id=pharmacy_node_id,
            gtin=gtin,
            date__lte=as_of,
            is_synthetic=synthetic,
        )
        .select_related("pharmacy_node")
        .order_by("-date")[:60]
    )

    snapshots = list(reversed(list(qs)))

    if len(snapshots) < 28:
        raise ValueError("Insufficient inventory history")

    last = snapshots[-1]

    if last.date != as_of:
        raise ValueError("Missing stock for reference date")

    records = []

    for item in snapshots:

        records.append({
            "date": item.date,
            "pharmacy_node_id": str(item.pharmacy_node_id),
            "pharmacy_node": item.pharmacy_node.name,
            "governorate": item.pharmacy_node.governorate,
            "gtin": item.gtin,
            "opening_stock": item.opening_stock,
            "received_quantity": item.received_quantity,
            "demand_quantity": item.demand_quantity,
            "dispensed_quantity": item.dispensed_quantity,
            "closing_stock": item.closing_stock,
            "unmet_demand": (
                item.demand_quantity
                - item.dispensed_quantity
            ),
            "is_shortage": int(
                item.demand_quantity
                > item.dispensed_quantity
            ),
            "is_synthetic": item.is_synthetic,
            "split": "test",
        })

    forecast_date = as_of + timedelta(days=1)

    # Placeholder for tomorrow.
    # No future demand or deliveries are retrieved.

    future = records[-1].copy()

    future.update({
        "date": forecast_date,
        "opening_stock": last.closing_stock,
        "received_quantity": 0,
        "demand_quantity": 0,
        "dispensed_quantity": 0,
        "closing_stock": last.closing_stock,
        "unmet_demand": 0,
        "is_shortage": 0,
    })

    def make_features(future_record):

        frame = pd.DataFrame(
            records + [future_record]
        )

        frame["date"] = pd.to_datetime(frame["date"])

        features = build_inventory_features(frame)

        target = features.loc[
            features["date"]
            == pd.Timestamp(forecast_date)
        ]

        if len(target) != 1:
            raise RuntimeError(
                "Forecast features unavailable"
            )

        return target

    target = make_features(future)

    # Ensure tomorrow's unknown demand is not
    # accidentally included in model features.

    altered = future.copy()

    altered.update({
        "demand_quantity": 999999,
        "unmet_demand": 999999,
        "is_shortage": 1,
    })

    verification = make_features(altered)

    np.testing.assert_allclose(
        target[FEATURE_COLUMNS].to_numpy(dtype=float),
        verification[FEATURE_COLUMNS].to_numpy(dtype=float),
    )

    artifact = get_demand_engine()

    model = artifact["model"]

    if model is not None:

        predicted_demand = float(
            model.predict(target[FEATURE_COLUMNS])[0]
        )

    else:

        columns = {
            "Persistence": "demand_lag_1",
            "MovingAverage7": "demand_mean_7",
            "MovingAverage28": "demand_mean_28",
        }

        predicted_demand = float(
            target[
                columns[artifact["selected_method"]]
            ].iloc[0]
        )

    predicted_demand = max(predicted_demand, 0.0)

    result = predict_shortage(
        predicted_demand,
        last.closing_stock,
        confirmed_replenishment=confirmed_replenishment,
    )

    deficit = float(
        np.asarray(
            result["forecasted_deficit_24h"]
        ).item()
    )

    shortage = bool(
        np.asarray(
            result["shortage_risk"]
        ).item()
    )

    return {
        "pharmacy_node_id": str(last.pharmacy_node_id),
        "pharmacy": last.pharmacy_node.name,
        "governorate": last.pharmacy_node.governorate,
        "gtin": gtin,
        "as_of": as_of.isoformat(),
        "forecast_date": forecast_date.isoformat(),
        "horizon_hours": 24,
        "history_size": len(snapshots),
        "model": artifact["selected_method"],
        "available_stock": last.closing_stock,
        "confirmed_replenishment": int(
            confirmed_replenishment
        ),
        "predicted_demand": predicted_demand,
        "forecasted_deficit_24h": deficit,
        "shortage_risk": shortage,
        "is_synthetic": bool(last.is_synthetic),
    }
