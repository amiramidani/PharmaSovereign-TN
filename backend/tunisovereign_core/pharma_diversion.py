"""Persist geographic discrepancies in authenticated telemetry, not proof of physical diversion."""
import hashlib
import json
from datetime import timezone as dt_timezone

from django.db import connection
from django.utils import timezone

from .models import AnomalyAndForecastEvent


def record_geographic_diversion(locked_batch, reported_governorate, timestamp):
    """Caller must authenticate the packet and hold the batch row lock in a transaction.

    The comparison uses registry state at ingestion, not a reconstruction of historic custody.
    No reading, custody change, blockchain action, or ML score is created here.
    """
    if not connection.in_atomic_block:
        raise RuntimeError("Batch transaction required")
    if (not isinstance(reported_governorate, str)
            or not reported_governorate.strip() or len(reported_governorate) > 64):
        raise ValueError("Invalid claimed governorate")
    if timezone.is_naive(timestamp):
        raise ValueError("Timezone-aware timestamp required")
    current = locked_batch.current_node.governorate
    assigned = locked_batch.assigned_governorate
    if reported_governorate == current == assigned:
        return None
    observed_at = timestamp.astimezone(dt_timezone.utc).isoformat()
    # Same signed geographic observation produces one event even when retransmitted.
    fingerprint = hashlib.sha256(json.dumps(
        [str(locked_batch.pk), reported_governorate, observed_at],
        separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")).hexdigest()
    event, _ = AnomalyAndForecastEvent.objects.get_or_create(
        diversion_fingerprint=fingerprint,
        defaults={
            "batch": locked_batch,
            "anomaly_type": "GEOGRAPHIC_DIVERSION",
            "severity": AnomalyAndForecastEvent.Severity.CRITICAL,
            "detection_method": "GEOGRAPHIC_RULE",
            "diversion_evidence_json": {
                "reported_governorate": reported_governorate,
                "current_governorate_at_ingestion": current,
                "assigned_governorate_at_ingestion": assigned,
                "observed_at": observed_at,
                "source": "HMAC_AUTHENTICATED_GRPC_CLAIM",
                "physical_location_verified": False,
                "requires_human_review": True,
                "action_executed": False,
            },
        },
    )
    return event
