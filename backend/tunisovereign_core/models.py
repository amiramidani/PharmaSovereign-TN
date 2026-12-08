from django.db import models
from django.contrib.auth.models import AbstractUser
import uuid


class StakeholderUser(AbstractUser):
    class Role(models.TextChoices):
        PHARMACIST = "PHARMACIST", "Hospital / Depot Pharmacist"
        REGIONAL_AUDITOR = "REGIONAL_AUDITOR", "Regional PCT / Health Auditor"
        NATIONAL_ADMIN = "NATIONAL_ADMIN", "PCT / Ministry of Health Admin"
        AGENT_SERVICE = "AGENT_SERVICE", "Autonomous AI Agent & MCP Service Account"

    role = models.CharField(max_length=24, choices=Role.choices, default=Role.PHARMACIST)
    governorate = models.CharField(max_length=64, db_index=True, default="Tunis")
    wallet_address = models.CharField(max_length=42, blank=True, null=True)
    preferred_dialect = models.CharField(max_length=16, default="ar-TN")
    pharmacy_node = models.ForeignKey(
        "PharmacyNode", on_delete=models.SET_NULL, null=True, blank=True, related_name="staff"
    )


class PharmacyNode(models.Model):
    class NodeType(models.TextChoices):
        PCT_DEPOT = "PCT_DEPOT", "PCT Central Depot"
        HOSPITAL_PHARMACY = "HOSPITAL_PHARMACY", "Hospital Pharmacy"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    node_type = models.CharField(max_length=24, choices=NodeType.choices, default=NodeType.HOSPITAL_PHARMACY)
    governorate = models.CharField(max_length=64, db_index=True)
    contract_address = models.CharField(max_length=42, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class MedicineBatch(models.Model):
    current_node = models.ForeignKey(PharmacyNode, on_delete=models.PROTECT, related_name="batches")
    gtin = models.CharField(max_length=14, help_text="GS1 product code")
    lot_number = models.CharField(max_length=32)
    expiry_date = models.DateField()
    assigned_governorate = models.CharField(max_length=64, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["gtin", "lot_number"], name="unique_gtin_lot")
        ]


class ColdChainReading(models.Model):
    batch = models.ForeignKey(MedicineBatch, on_delete=models.PROTECT, related_name="readings")
    timestamp = models.DateTimeField(db_index=True)
    temperature_c = models.FloatField(help_text="Normal range is 2.0 to 8.0")

    class Meta:
        indexes = [models.Index(fields=["batch", "-timestamp"])]
        constraints = [
            models.UniqueConstraint(
                fields=["batch", "timestamp"],
                name="unique_batch_reading_timestamp",
            )
        ]


class CustodyTransfer(models.Model):
    batch = models.ForeignKey(MedicineBatch, on_delete=models.PROTECT, related_name="transfers")
    from_node = models.ForeignKey(PharmacyNode, on_delete=models.PROTECT, related_name="transfers_out")
    to_node = models.ForeignKey(PharmacyNode, on_delete=models.PROTECT, related_name="transfers_in")
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["batch", "-timestamp"])]


class AnomalyAndForecastEvent(models.Model):
    class Severity(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        CRITICAL = "CRITICAL", "Critical Excursion / Diversion"

    batch = models.ForeignKey(MedicineBatch, on_delete=models.PROTECT, related_name="anomalies")
    detected_at = models.DateTimeField(auto_now_add=True)
    anomaly_type = models.CharField(max_length=64)
    severity = models.CharField(max_length=16, choices=Severity.choices)
    isolation_forest_score = models.FloatField(
        null=True, blank=True
    )
    forecasted_deficit_24h = models.FloatField(default=0.0)

    source_reading = models.OneToOneField(
        ColdChainReading,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="analysis_event",
    )

    rolling_zscore = models.FloatField(
        null=True, blank=True
    )

    thermal_excursion = models.BooleanField(default=False)

    ml_anomaly = models.BooleanField(
        null=True, blank=True
    )

    detection_method = models.CharField(
        max_length=32,
        default="LEGACY",
    )

    temperature_forecast_json = models.JSONField(
        default=dict,
        blank=True,
    )

    forecast_excursion_risk = models.BooleanField(
        null=True, blank=True
    )

    # Separate provenance of rejected geographic observations; never a thermal reading.
    diversion_fingerprint = models.CharField(max_length=64, unique=True, null=True, blank=True)
    diversion_evidence_json = models.JSONField(default=dict, blank=True)


class AgentLoopExecution(models.Model):

    anomaly_event = models.ForeignKey(
        "AnomalyAndForecastEvent",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="agent_executions",
    )

    thread_id = models.CharField(max_length=64, db_index=True)
    trigger_source = models.CharField(max_length=64)
    darja_transcript = models.TextField(blank=True)
    parsed_intent_json = models.JSONField(default=dict)
    mcp_tools_invoked = models.JSONField(default=list)
    skills_executed = models.JSONField(default=list)
    final_recommendation = models.TextField()
    confidence_score = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)


class OnChainZKReceipt(models.Model):
    agent_execution = models.OneToOneField(AgentLoopExecution, on_delete=models.PROTECT, related_name="zk_receipt")
    zk_commitment_hash = models.CharField(max_length=66, unique=True)
    public_inputs_json = models.JSONField(default=dict)
    tx_hash = models.CharField(max_length=66, unique=True)
    block_number = models.PositiveIntegerField()
    network_name = models.CharField(max_length=32, default="Foundry-Anvil-Local")
    is_verified_on_chain = models.BooleanField(default=False)



class MedicineInventorySnapshot(models.Model):
    """
    Daily medicine inventory and demand history.
    Quantities are expressed in medicine units.
    """

    pharmacy_node = models.ForeignKey(
        PharmacyNode,
        on_delete=models.PROTECT,
        related_name="inventory_snapshots",
    )

    gtin = models.CharField(max_length=14)

    date = models.DateField(db_index=True)

    opening_stock = models.PositiveIntegerField()

    received_quantity = models.PositiveIntegerField(
        default=0
    )

    demand_quantity = models.PositiveIntegerField()

    dispensed_quantity = models.PositiveIntegerField()

    closing_stock = models.PositiveIntegerField()

    is_synthetic = models.BooleanField(default=False)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["date"]

        indexes = [
            models.Index(
                fields=["pharmacy_node", "gtin", "-date"],
                name="pharma_inventory_history",
            )
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["pharmacy_node", "gtin", "date"],
                name="unique_pharma_daily_inventory",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    dispensed_quantity__lte=models.F(
                        "demand_quantity"
                    )
                ),
                name="pharma_dispensed_lte_demand",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    dispensed_quantity__lte=(
                        models.F("opening_stock")
                        + models.F("received_quantity")
                    )
                ),
                name="pharma_dispensed_lte_supply",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    closing_stock=(
                        models.F("opening_stock")
                        + models.F("received_quantity")
                        - models.F("dispensed_quantity")
                    )
                ),
                name="pharma_stock_balance_valid",
            ),
        ]

    def __str__(self):
        return (
            f"{self.pharmacy_node.name} | "
            f"{self.gtin} | {self.date}"
        )

class CustodyAnchorRequest(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending human approval"
        APPROVED = "APPROVED", "Approved"
        SUBMITTED = "SUBMITTED", "Blockchain submitted"
        ANCHORED = "ANCHORED", "Blockchain verified"
        REJECTED = "REJECTED", "Rejected"
        ERROR = "ERROR", "Requires reconciliation"

    transfer = models.OneToOneField(
        CustodyTransfer,
        on_delete=models.PROTECT,
        related_name="anchor_request",
    )

    agent_execution = models.OneToOneField(
        AgentLoopExecution,
        on_delete=models.PROTECT,
        related_name="custody_anchor_request",
    )

    approved_by = models.ForeignKey(
        StakeholderUser,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_custody_anchors",
    )

    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    commitment_hash = models.CharField(
        max_length=66,
        unique=True,
        null=True,
        blank=True,
    )

    tx_hash = models.CharField(
        max_length=66,
        unique=True,
        null=True,
        blank=True,
    )

    contract_address = models.CharField(
        max_length=42,
        blank=True,
    )

    chain_id = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    approved_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        indexes = [
            models.Index(
                fields=["status", "created_at"]
            )
        ]


class CustodyAnchorAuditEvent(models.Model):
    """Administrative anchor audit event."""

    class Phase(models.TextChoices):
        STARTED = "STARTED", "Operation started"
        FINISHED = "FINISHED", "Operation finished"

    correlation_id = models.UUIDField(
        db_index=True
    )

    actor_id = models.PositiveBigIntegerField(
        db_index=True
    )

    request_id = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        db_index=True,
    )

    operation = models.CharField(
        max_length=24
    )

    phase = models.CharField(
        max_length=8,
        choices=Phase.choices,
    )

    http_status = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:

        ordering = ["-created_at", "-pk"]

        constraints = [
            models.UniqueConstraint(
                fields=["correlation_id", "phase"],
                name="unique_anchor_audit_phase",
            )
        ]

        indexes = [
            models.Index(
                fields=["actor_id", "created_at"]
            ),
            models.Index(
                fields=["operation", "created_at"]
            ),
        ]


class PharmaNotification(models.Model):
    """Local durable inbox populated by the authenticated n8n callback."""
    event_key = models.CharField(max_length=100, unique=True)
    kind = models.CharField(max_length=16)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
