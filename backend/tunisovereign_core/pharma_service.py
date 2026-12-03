"""
PharmaSovereign-TN - Week 2
Django cold-chain analysis service.
"""

from functools import lru_cache
from datetime import timedelta
import math

import pandas as pd

from .models import ColdChainReading
from .ml_anomaly import PharmaAnomalyEngine
from .pharma_features import build_features
from .pharma_forecasting import forecast_temperature


@lru_cache(maxsize=1)
def get_engine():
    return PharmaAnomalyEngine()


def analyze_reading(reading_id):

    reading = ColdChainReading.objects.select_related(
        "batch"
    ).get(pk=reading_id)

    temperature = float(reading.temperature_c)

    if not math.isfinite(temperature):
        raise ValueError("Invalid temperature")

    thermal_excursion = (
        temperature < 2.0 or temperature > 8.0
    )

    rows = list(
        ColdChainReading.objects.filter(
            batch_id=reading.batch_id,
            timestamp__lte=reading.timestamp,
        )
        .order_by("-timestamp")
        .values("timestamp", "temperature_c")[:13]
    )

    # Keep only consecutive five-minute observations.
    consecutive = []

    for row in rows:

        if consecutive:
            gap = (
                consecutive[-1]["timestamp"]
                - row["timestamp"]
            )

            if gap != timedelta(minutes=5):
                break

        consecutive.append(row)

    rows = list(reversed(consecutive))

    result = {
        "reading_id": reading.pk,
        "batch_id": reading.batch_id,
        "temperature_c": temperature,
        "history_size": len(rows),
        "thermal_excursion": thermal_excursion,
        "ml_anomaly": None,
        "isolation_forest_score": None,
        "rolling_zscore": None,
        "is_detected_anomaly": thermal_excursion,
        "detection_method": "FIXED_THRESHOLD",
        "temperature_forecasts": {},
        "forecast_excursion_risk": None,
    }

    # IsolationForest requires 13 consecutive readings.
    if len(rows) >= 13:

        df = pd.DataFrame(rows)

        df["gtin"] = reading.batch.gtin
        df["lot_number"] = reading.batch.lot_number

        features = build_features(df)

        if not features.empty:

            analysis = get_engine().analyze(features)

            latest = analysis.iloc[-1]

            result.update({
                "ml_anomaly": bool(
                    latest["ml_anomaly"]
                ),
                "isolation_forest_score": float(
                    latest["anomaly_score"]
                ),
                "rolling_zscore": float(
                    latest["rolling_zscore"]
                ),
                "is_detected_anomaly": bool(
                    latest["is_detected_anomaly"]
                ),
                "detection_method": "HYBRID_OR",
            })

    # Forecasting requires at least 12 readings.
    if len(rows) >= 12:

        history = [
            row["temperature_c"]
            for row in rows
        ]

        forecasts = {}

        for horizon in (3, 6, 12):

            prediction = forecast_temperature(
                history,
                horizon=horizon,
                window=12,
                method="persistence",
            )

            forecasts[str(horizon * 5)] = prediction

        result["temperature_forecasts"] = forecasts

        result["forecast_excursion_risk"] = any(
            forecast["excursion_risk"]
            for forecast in forecasts.values()
        )

    return result


def persist_reading_analysis(reading_id):
    """
    Analyze a reading and persist its anomaly or forecast.
    Repeated processing must not create duplicate events.
    """

    from django.db import transaction
    from .models import AnomalyAndForecastEvent

    result = analyze_reading(reading_id)

    if result["thermal_excursion"]:
        anomaly_type = "THERMAL_EXCURSION"
        severity = AnomalyAndForecastEvent.Severity.CRITICAL

    elif result["is_detected_anomaly"]:
        anomaly_type = "COLD_CHAIN_ANOMALY"
        severity = AnomalyAndForecastEvent.Severity.MEDIUM

    elif result["forecast_excursion_risk"]:
        anomaly_type = "THERMAL_FORECAST_RISK"
        severity = AnomalyAndForecastEvent.Severity.MEDIUM

    elif result["temperature_forecasts"]:
        anomaly_type = "THERMAL_FORECAST"
        severity = AnomalyAndForecastEvent.Severity.LOW

    else:
        return {
            "analysis": result,
            "event_id": None,
            "created": False,
        }

    with transaction.atomic():

        event, created = (
            AnomalyAndForecastEvent.objects.get_or_create(
                source_reading_id=reading_id,
                defaults={
                    "batch_id": result["batch_id"],
                    "anomaly_type": anomaly_type,
                    "severity": severity,
                    "isolation_forest_score":
                        result["isolation_forest_score"],
                    "rolling_zscore":
                        result["rolling_zscore"],
                    "thermal_excursion":
                        result["thermal_excursion"],
                    "ml_anomaly":
                        result["ml_anomaly"],
                    "detection_method":
                        result["detection_method"],
                    "temperature_forecast_json":
                        result["temperature_forecasts"],
                    "forecast_excursion_risk":
                        result["forecast_excursion_risk"],
                },
            )
        )

    return {
        "analysis": result,
        "event_id": event.pk,
        "created": created,
    }
