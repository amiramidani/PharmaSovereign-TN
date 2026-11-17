from datetime import date

from django.db import transaction
from rest_framework import mixins, serializers, viewsets
from rest_framework.permissions import IsAuthenticated

from .models import (
    ColdChainReading,
    CustodyTransfer,
    MedicineBatch,
    PharmacyNode,
    StakeholderUser,
)
from .permissions import HasRole, IsNationalAdmin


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

    def validate_gtin(self, value):
        if not value.isdigit() or len(value) != 14:
            raise serializers.ValidationError("GTIN must be exactly 14 digits.")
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
        qs = super().get_queryset()
        governorate = self.request.query_params.get("governorate")
        if governorate:
            qs = qs.filter(governorate__iexact=governorate)
        return qs


class MedicineBatchViewSet(viewsets.ModelViewSet):
    queryset = MedicineBatch.objects.all().order_by("expiry_date")
    serializer_class = MedicineBatchSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsPharmacistOrAdmin()]

    def get_queryset(self):
        qs = super().get_queryset()
        governorate = self.request.query_params.get("governorate")
        gtin = self.request.query_params.get("gtin")
        if governorate:
            qs = qs.filter(assigned_governorate__iexact=governorate)
        if gtin:
            qs = qs.filter(gtin=gtin)
        return qs


class CustodyTransferViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """Transfers can be listed and created, never edited or deleted (audit trail)."""

    queryset = CustodyTransfer.objects.all().order_by("-timestamp")
    serializer_class = CustodyTransferSerializer

    def get_permissions(self):
        if self.action == "create":
            return [IsPharmacistOrAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        batch = self.request.query_params.get("batch")
        if batch:
            qs = qs.filter(batch_id=batch)
        return qs

    def perform_create(self, serializer):
        with transaction.atomic():
            transfer = serializer.save()
            batch = transfer.batch
            batch.current_node = transfer.to_node
            batch.save(update_fields=["current_node"])


class ColdChainReadingViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ColdChainReading.objects.all().order_by("-timestamp")
    serializer_class = ColdChainReadingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        batch = self.request.query_params.get("batch")
        if batch:
            qs = qs.filter(batch_id=batch)
        return qs