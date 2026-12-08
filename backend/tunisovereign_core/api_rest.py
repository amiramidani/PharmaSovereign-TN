from datetime import date

from django.db import transaction
from rest_framework import mixins, serializers, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied

from .models import (
    ColdChainReading,
    CustodyTransfer,
    MedicineBatch,
    PharmacyNode,
    StakeholderUser,
)
from .permissions import HasRole, IsNationalAdmin, scope_queryset


def valid_gtin14(value):
    if not isinstance(value, str):
        return False

    if len(value) != 14 or not value.isascii() or not value.isdigit():
        return False

    total = sum(
        int(digit) * (3 if i % 2 == 0 else 1)
        for i, digit in enumerate(reversed(value[:-1]))
    )

    return (10 - total % 10) % 10 == int(value[-1])


class IsPharmacistOrAdmin(HasRole):
    allowed_roles = (StakeholderUser.Role.PHARMACIST, StakeholderUser.Role.NATIONAL_ADMIN)


class PharmacyNodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PharmacyNode
        fields = "__all__"


class MedicineBatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = MedicineBatch
        fields = "__all__"

    def validate(self, attrs):
        if self.instance is not None:
            node = attrs.get("current_node")
            if node is not None and node.pk != self.instance.current_node_id:
                raise serializers.ValidationError(
                    "Use the custody transfer endpoint to change the holder."
                )

            region = attrs.get("assigned_governorate")
            if region is not None and region != self.instance.assigned_governorate:
                raise serializers.ValidationError(
                    "The governorate must follow the custody transfer."
                )

        return attrs

    def create(self, validated_data):
        user = self.context["request"].user
        node = validated_data["current_node"]

        if user.role == StakeholderUser.Role.PHARMACIST:
            if user.pharmacy_node_id != node.pk:
                raise PermissionDenied(
                    "You cannot register batches for another pharmacy."
                )

        validated_data["assigned_governorate"] = node.governorate
        return super().create(validated_data)

    def update(self, instance, validated_data):
        for field in (
            "gtin", "lot_number",
            "current_node", "assigned_governorate"
        ):
            if field in validated_data:
                raise serializers.ValidationError(
                    f"{field} cannot be modified directly."
                )

        return super().update(instance, validated_data)

    def validate_gtin(self, value):
        if not valid_gtin14(value):
            raise serializers.ValidationError(
                "GTIN must contain 14 digits with a valid GS1 checksum."
            )
        return value

    def validate_expiry_date(self, value):
        if value <= date.today():
            raise serializers.ValidationError("Expiry date must be in the future.")
        return value


class CustodyTransferSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustodyTransfer
        fields = "__all__"
        read_only_fields = ("timestamp",)

    def validate(self, data):
        if data["from_node"] == data["to_node"]:
            raise serializers.ValidationError("from_node and to_node must be different.")
        if data["batch"].current_node_id != data["from_node"].id:
            raise serializers.ValidationError("from_node is not the current holder of this batch.")
        return data


class ColdChainReadingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ColdChainReading
        fields = "__all__"


class PharmacyNodeViewSet(viewsets.ModelViewSet):
    queryset = PharmacyNode.objects.all().order_by("name")
    serializer_class = PharmacyNodeSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsNationalAdmin()]

    def get_queryset(self):
        qs = scope_queryset(
            super().get_queryset(),
            self.request.user,
            "pk", "governorate"
        )
        governorate = self.request.query_params.get("governorate")
        if governorate:
            qs = qs.filter(governorate__iexact=governorate)
        return qs


class StructuredScanIntent:

    def __init__(self, batch):
        self.batch = batch

    def parse(self, text):
        return {
            "intent": "VERIFY_BATCH",
            "governorates": [
                self.batch.current_node.governorate
            ],
            "gtin": self.batch.gtin,
            "lot_number": self.batch.lot_number,
            "quantity": None,
            "requires_clarification": False,
            "requires_human_review": False,
            "provider": "structured_scan",
            "model": None,
            "action_executed": False,
        }


class MedicineBatchViewSet(viewsets.ModelViewSet):
    http_method_names = [
        "get", "post", "patch", "head", "options"
    ]

    queryset = MedicineBatch.objects.all().order_by("expiry_date")
    serializer_class = MedicineBatchSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve", "scan"):
            return [IsAuthenticated()]
        return [IsPharmacistOrAdmin()]

    def get_queryset(self):
        qs = scope_queryset(
            super().get_queryset(),
            self.request.user,
            "current_node_id", "current_node__governorate"
        )
        governorate = self.request.query_params.get("governorate")
        gtin = self.request.query_params.get("gtin")
        if governorate:
            qs = qs.filter(assigned_governorate__iexact=governorate)
        if gtin:
            qs = qs.filter(gtin=gtin)
        return qs


    @action(
        detail=False,
        methods=["get", "post"],
        url_path="scan",
        permission_classes=[IsAuthenticated],
    )
    def scan(self, request):
        if request.method == "POST":
            from collections.abc import Mapping

            if (
                not isinstance(request.data, Mapping)
                or set(request.data) != {"gtin", "lot_number"}
            ):
                raise serializers.ValidationError(
                    "Only gtin and lot_number are accepted."
                )

            source = request.data
        else:
            source = request.query_params

        gtin = source.get("gtin", "")
        lot = source.get("lot_number", "")

        if not valid_gtin14(gtin):
            raise serializers.ValidationError(
                {"gtin": "Invalid GTIN checksum or format."}
            )

        if not isinstance(lot, str) or not lot or len(lot) > 32:
            raise serializers.ValidationError(
                {"lot_number": "A valid lot number is required."}
            )

        batch = self.get_queryset().filter(
            gtin=gtin,
            lot_number=lot,
        ).first()

        if batch is None:
            return Response(
                {"registered": False},
                status=404,
            )

        expired = batch.expiry_date <= date.today()

        if request.method == "POST":

            from .pharma_agent_api import execute_pharma_agent

            response = execute_pharma_agent(
                request,
                {
                    "text": (
                        f"GS1 scan: GTIN {batch.gtin}, "
                        f"lot {batch.lot_number}"
                    ),
                    "synthetic": False,
                    "as_of": None,
                    "enable_rebalancing": False,
                },
                llm=StructuredScanIntent(batch),
                trigger_source="GS1_SCAN_REST",
            )

            if response.status_code == 201:
                response.data.update({
                    "registered": True,
                    "expired": expired,
                    "blockchain_verified": False,
                })

            return response

        return Response({
            "registered": True,
            "expired": expired,
            "batch": self.get_serializer(batch).data,
            "blockchain_verified": False,
        })


class CustodyTransferViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """Custody audit history. Direct creation, modification and deletion are prohibited."""

    queryset = CustodyTransfer.objects.all().order_by("-timestamp")
    serializer_class = CustodyTransferSerializer

    def get_permissions(self):
        if self.action == "create":
            return [IsPharmacistOrAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = scope_queryset(
            super().get_queryset(),
            self.request.user,
            "batch__current_node_id", "batch__current_node__governorate"
        )
        batch = self.request.query_params.get("batch")
        if batch:
            qs = qs.filter(batch_id=batch)
        return qs

    def create(self, request, *args, **kwargs):
        from rest_framework.exceptions import PermissionDenied

        raise PermissionDenied(
            "Direct custody transfers are prohibited. "
            "Use the secured agent approval and blockchain workflow."
        )


class ColdChainReadingViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ColdChainReading.objects.all().order_by("-timestamp")
    serializer_class = ColdChainReadingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = scope_queryset(
            super().get_queryset(),
            self.request.user,
            "batch__current_node_id", "batch__current_node__governorate"
        )
        batch = self.request.query_params.get("batch")
        if batch:
            qs = qs.filter(batch_id=batch)
        return qs


# Pharmaceutical anomaly and blockchain audit endpoints.

from .models import AnomalyAndForecastEvent, OnChainZKReceipt


class CanReadZKReceipts(HasRole):
    allowed_roles = (
        StakeholderUser.Role.NATIONAL_ADMIN,
        StakeholderUser.Role.AGENT_SERVICE,
    )


class AnomalyEventSerializer(serializers.ModelSerializer):

    class Meta:
        model = AnomalyAndForecastEvent
        fields = (
            "id",
            "batch",
            "detected_at",
            "anomaly_type",
            "severity",
            "isolation_forest_score",
            "forecasted_deficit_24h",
            "source_reading",
            "rolling_zscore",
            "thermal_excursion",
            "ml_anomaly",
            "detection_method",
            "temperature_forecast_json",
            "forecast_excursion_risk",
            "diversion_evidence_json",
        )
        read_only_fields = fields


class AnomalyEventViewSet(viewsets.ReadOnlyModelViewSet):

    queryset = AnomalyAndForecastEvent.objects.all().order_by(
        "-detected_at", "-pk"
    )

    serializer_class = AnomalyEventSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        qs = scope_queryset(
            super().get_queryset(),
            self.request.user,
            "batch__current_node_id",
            "batch__current_node__governorate",
        )

        params = self.request.query_params

        batch = params.get("batch")
        severity = params.get("severity")
        governorate = params.get("governorate")
        anomaly_type = params.get("anomaly_type")

        if batch:
            if not batch.isascii() or not batch.isdigit():
                raise serializers.ValidationError(
                    {"batch": "Invalid batch identifier."}
                )

            if len(batch) > 18:
                raise serializers.ValidationError(
                    {"batch": "Invalid batch identifier."}
                )

            qs = qs.filter(batch_id=int(batch))

        if severity:
            if severity not in AnomalyAndForecastEvent.Severity.values:
                raise serializers.ValidationError(
                    {"severity": "Invalid severity."}
                )

            qs = qs.filter(severity=severity)

        if governorate:
            qs = qs.filter(
                batch__current_node__governorate__iexact=governorate
            )

        if anomaly_type:
            qs = qs.filter(anomaly_type=anomaly_type)

        return qs


class ZKReceiptSerializer(serializers.ModelSerializer):

    class Meta:
        model = OnChainZKReceipt
        fields = (
            "id",
            "agent_execution",
            "zk_commitment_hash",
            "public_inputs_json",
            "tx_hash",
            "block_number",
            "network_name",
            "is_verified_on_chain",
        )
        read_only_fields = fields


class ZKReceiptViewSet(viewsets.ReadOnlyModelViewSet):

    queryset = OnChainZKReceipt.objects.all().order_by(
        "-block_number", "-pk"
    )

    serializer_class = ZKReceiptSerializer
    permission_classes = [
        IsAuthenticated,
        CanReadZKReceipts,
    ]

    def get_queryset(self):

        qs = super().get_queryset()
        verified = self.request.query_params.get("verified")

        if verified is not None:

            value = verified.lower()

            if value not in ("true", "false"):
                raise serializers.ValidationError(
                    {"verified": "Expected true or false."}
                )

            qs = qs.filter(
                is_verified_on_chain=(value == "true")
            )

        return qs
