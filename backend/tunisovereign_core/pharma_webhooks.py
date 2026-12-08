"""Committed critical events -> authenticated n8n webhook (local only)."""
import logging
import os
import requests
from django.db import transaction, connection
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import AnomalyAndForecastEvent, OnChainZKReceipt
logger = logging.getLogger(__name__)
BASE_URL = "http://n8n-boundary:5678/webhook/"
ALERT_PATH = os.environ.get("PHARMA_N8N_ALERT_PATH", "pharma-alert")
if ALERT_PATH not in {"pharma-alert", "pharma-alert-mail"}:
    raise ValueError("Invalid internal n8n alert path")
URL = BASE_URL + ALERT_PATH

def post(payload):
    secret = os.environ.get("PHARMA_N8N_SECRET", "")
    if len(secret) < 32:
        return
    try:
        requests.post(URL, json=payload, headers={"X-Pharma-Webhook-Key": secret}, timeout=3, allow_redirects=False).raise_for_status()
    except requests.RequestException as error:
        logger.warning("n8n webhook failed: %s", type(error).__name__)

def emit(payload):
    if connection.settings_dict["NAME"] != "tunisovereign_db" or os.environ.get("PHARMA_N8N_ENABLED") != "1":
        return
    transaction.on_commit(lambda: post(payload))

@receiver(post_save, sender=AnomalyAndForecastEvent, dispatch_uid="pharma_n8n_critical")
def critical_anomaly(sender, instance, created, **kwargs):
    if created and instance.severity == "CRITICAL":
        emit({"kind": "anomaly", "id": instance.pk})

@receiver(post_save, sender=OnChainZKReceipt, dispatch_uid="pharma_n8n_receipt")
def verified_receipt(sender, instance, created, **kwargs):
    if created and instance.is_verified_on_chain:
        emit({"kind": "receipt", "id": instance.pk})
