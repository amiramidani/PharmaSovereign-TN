"""
Server-side pharmaceutical execution evidence.

Read-only assessment.
Unknown provenance never authorizes execution.
"""

import math

from django.utils import timezone

from agent.pharma_policy import evaluate_policy

from tunisovereign_core.models import (
    CustodyTransfer,
    ColdChainReading,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
)


def evaluate_thermal_evidence(readings, now):

    readings = list(readings)

    if not readings:
        return "INSUFFICIENT_HISTORY"

    for timestamp, temperature in readings:

        if timestamp is None or timestamp > now:
            return "INVALID_TELEMETRY"

        try:
            value = float(temperature)
        except (TypeError, ValueError, OverflowError):
            return "INVALID_TELEMETRY"

        if not math.isfinite(value):
            return "INVALID_TELEMETRY"

        if not 2 <= value <= 8:
            return "THERMAL_EXCURSION"

    timestamps = {
        timestamp
        for timestamp, _ in readings
    }

    if len(timestamps) < 2:
        return "INSUFFICIENT_HISTORY"

    latest = max(timestamps)

    if timezone.localdate(latest) != timezone.localdate(now):
        return "STALE_TELEMETRY"

    return "PRELIMINARY_CHECK_PASSED"


def inspect_execution_evidence(user, transfer_id):

    actor = require_administrator(user)

    if type(transfer_id) is not int or transfer_id <= 0:
        raise ValueError("Invalid transfer identifier")

    transfer = (
        CustodyTransfer.objects
        .select_related("batch", "from_node", "to_node")
        .get(pk=transfer_id)
    )

    batch = transfer.batch

    now = timezone.now()
    today = timezone.localdate(now)

    reasons = []

    expired = batch.expiry_date <= today

    if expired:
        reasons.append("EXPIRED_BATCH")

    location_valid = (
        batch.current_node_id == transfer.from_node_id
    )

    if not location_valid:
        reasons.append("CUSTODY_LOCATION_MISMATCH")

    if transfer.from_node_id == transfer.to_node_id:
        reasons.append("INVALID_DESTINATION")

    readings = list(
        ColdChainReading.objects
        .filter(batch_id=batch.pk)
        .order_by("timestamp", "pk")
        .values_list("timestamp", "temperature_c")
    )

    thermal_status = evaluate_thermal_evidence(
        readings,
        now,
    )

    if thermal_status != "PRELIMINARY_CHECK_PASSED":
        reasons.append(thermal_status)

    # The existing database schema does not establish
    # trusted provenance or cryptographic authenticity.
    # Unknown values must never be treated as verified.

    provenance_verified = False
    authenticity_verified = False
    quantity_verified = False

    reasons.extend([
        "PROVENANCE_UNVERIFIED",
        "AUTHENTICITY_UNVERIFIED",
        "LOT_QUANTITY_UNVERIFIED",
    ])

    policy = evaluate_policy(
        "REQUEST_TRANSFER",
        "PENDING_HUMAN_REVIEW",
        role=actor.role,
        scope_verified=location_valid,
        synthetic=None,
        expired=expired,
        critical_temperature=(
            True
            if thermal_status == "THERMAL_EXCURSION"
            else None
        ),
    )

    return {
        "transfer_id": transfer.pk,
        "batch_id": batch.pk,
        "expired": expired,
        "location_valid": location_valid,
        "reading_count": len(readings),
        "thermal_status": thermal_status,
        "provenance": "UNKNOWN",
        "provenance_verified": provenance_verified,
        "authenticity_verified": authenticity_verified,
        "quantity_verified": quantity_verified,
        "policy_decision": policy["decision"],
        "blocking_reasons": reasons,
        "execution_allowed": False,
        "action_executed": False,
    }
