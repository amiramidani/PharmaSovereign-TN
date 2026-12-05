"""
REST serializers for the pharmaceutical anchor workflow.

Blockchain and approval fields are server-controlled.
"""

from collections.abc import Mapping

from rest_framework import serializers

from tunisovereign_core.models import (
    CustodyAnchorRequest,
)


class StrictInputSerializer(serializers.Serializer):

    def to_internal_value(self, data):

        if not isinstance(data, Mapping):

            raise serializers.ValidationError(
                "JSON object required"
            )

        unexpected = set(data.keys()) - set(
            self.fields.keys()
        )

        if unexpected:

            raise serializers.ValidationError({
                "unexpected_fields": sorted(
                    unexpected
                ),
            })

        return super().to_internal_value(data)


class StrictPositiveIntegerField(
    serializers.IntegerField
):

    def to_internal_value(self, data):

        if type(data) is not int:

            raise serializers.ValidationError(
                "JSON integer required"
            )

        return super().to_internal_value(data)


class AnchorRequestCreateSerializer(
    StrictInputSerializer
):

    transfer_id = StrictPositiveIntegerField(
        min_value=1,
        max_value=9223372036854775807,
    )

    agent_execution_id = StrictPositiveIntegerField(
        min_value=1,
        max_value=9223372036854775807,
    )


class AnchorEmptyActionSerializer(
    StrictInputSerializer
):
    pass


class AnchorRequestReadSerializer(
    serializers.ModelSerializer
):

    transfer_id = serializers.IntegerField(
        read_only=True
    )

    agent_execution_id = serializers.IntegerField(
        read_only=True
    )

    approved_by_id = serializers.IntegerField(
        read_only=True,
        allow_null=True,
    )

    class Meta:

        model = CustodyAnchorRequest

        fields = (
            "id",
            "transfer_id",
            "agent_execution_id",
            "approved_by_id",
            "status",
            "commitment_hash",
            "tx_hash",
            "contract_address",
            "chain_id",
            "approved_at",
            "created_at",
            "updated_at",
        )

        read_only_fields = fields
