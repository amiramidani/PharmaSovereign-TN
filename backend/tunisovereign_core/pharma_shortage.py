"""
PharmaSovereign-TN - Week 2.
Next-day pharmaceutical shortage prediction.
"""

import numpy as np


def predict_shortage(
    predicted_demand,
    available_stock,
    confirmed_replenishment=0,
):

    demand, stock, replenishment = np.broadcast_arrays(
        np.asarray(predicted_demand, dtype=float),
        np.asarray(available_stock, dtype=float),
        np.asarray(confirmed_replenishment, dtype=float),
    )

    for values in (demand, stock, replenishment):

        if not np.isfinite(values).all():
            raise ValueError("Non-finite inventory values")

        if (values < 0).any():
            raise ValueError("Negative inventory values")

    available_supply = stock + replenishment

    deficit = np.maximum(
        demand - available_supply,
        0.0,
    )

    shortage = (deficit > 0).astype(int)

    return {
        "predicted_demand": demand,
        "available_stock": stock,
        "confirmed_replenishment": replenishment,
        "available_supply": available_supply,
        "forecasted_deficit_24h": deficit,
        "shortage_risk": shortage,
    }
