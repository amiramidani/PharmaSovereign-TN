from rest_framework import serializers, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import StakeholderUser
from .permissions import HasRole
from .pharma_darja import DarjaPharmaIntentParserSkill


class CanSubmitDarjaIntent(HasRole):

    allowed_roles = (
        StakeholderUser.Role.PHARMACIST,
        StakeholderUser.Role.NATIONAL_ADMIN,
        StakeholderUser.Role.AGENT_SERVICE,
    )


class DarjaIntentSerializer(serializers.Serializer):

    text = serializers.CharField(
        max_length=2000,
        allow_blank=False,
        trim_whitespace=True,
    )

    def validate_text(self, value):

        raw = self.initial_data.get("text")

        if not isinstance(raw, str):
            raise serializers.ValidationError(
                "Text must be a string."
            )

        return value


class DarjaIntentView(APIView):

    permission_classes = [
        IsAuthenticated,
        CanSubmitDarjaIntent,
    ]

    def post(self, request):

        serializer = DarjaIntentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        text = serializer.validated_data["text"]

        try:
            parsed = DarjaPharmaIntentParserSkill().execute(text)

        except ValueError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = request.user

        if user.role == StakeholderUser.Role.PHARMACIST:

            if not user.pharmacy_node_id:
                return Response(
                    {"detail": "No assigned pharmacy."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            from agent.pharma_darja_hybrid import regions_in

            if any(
                region.casefold() != user.governorate.casefold()
                for region in set(parsed["governorates"]) | set(regions_in(text))
            ):
                return Response(
                    {"detail": "Request outside geographic scope."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        from .pharma_agent_api import execute_pharma_agent

        return execute_pharma_agent(
            request,
            {
                "text": text,
                "synthetic": False,
                "as_of": None,
                "enable_rebalancing": False,
            },
        )
