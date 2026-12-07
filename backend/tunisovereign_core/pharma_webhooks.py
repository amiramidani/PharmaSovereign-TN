"""Outbound n8n webhooks. Disabled unless N8N_WEBHOOK_URL is set."""
import logging
import os
import threading

import requests
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import AnomalyAndForecastEvent, OnChainZKReceipt

logger = logging.getLogger(__name__)


def post(url, payload):
    try:
        requests.post(url, json=payload, timeout=3).raise_for_status()
    except requests.RequestException as error:
        logger.warning("n8n webhook failed: %s", type(error).__name__)


def emit(payload):
    url = os.environ.get("N8N_WEBHOOK_URL", "").strip()
    if url:
        # Sent after commit, in a thread, so n8n can never block ingestion.
        transaction.on_commit(
            lambda: threading.Thread(target=post, args=(url, payload)).start())


@receiver(post_save, sender=AnomalyAndForecastEvent)
def critical_anomaly(sender, instance, created, **kwargs):
    if created and instance.severity == "CRITICAL":
        emit({"kind": "anomaly", "id": instance.pk, "batch": instance.batch_id,
              "severity": instance.severity, "type": instance.anomaly_type})


@receiver(post_save, sender=OnChainZKReceipt)
def verified_receipt(sender, instance, created, **kwargs):
    if created and instance.is_verified_on_chain:
        emit({"kind": "receipt", "id": instance.pk, "tx_hash": instance.tx_hash,
              "block": instance.block_number})
