from uuid import uuid4

from rest_framework import serializers, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import AgentLoopExecution, StakeholderUser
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

        # Store authenticated scope, not scope claimed by the text.
        parsed["request_scope"] = {
            "user_id": str(user.pk),
            "role": user.role,
            "governorate": user.governorate,
            "pharmacy_node_id": (
                str(user.pharmacy_node_id)
                if user.pharmacy_node_id else None
            ),
        }

        if user.role == StakeholderUser.Role.PHARMACIST:

            if not user.pharmacy_node_id:
                return Response(
                    {"detail": "No assigned pharmacy."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if any(
                region.casefold() != user.governorate.casefold()
                for region in parsed["governorates"]
            ):
                return Response(
                    {"detail": "Request outside geographic scope."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        parsed["processing_status"] = "INTAKE_ONLY"

        execution = AgentLoopExecution.objects.create(
            thread_id=uuid4().hex,
            trigger_source="DARJA_REST_INTAKE",
            darja_transcript=text,
            parsed_intent_json=parsed,
            mcp_tools_invoked=[],
            skills_executed=[
                DarjaPharmaIntentParserSkill.skill_name
            ],
            final_recommendation=(
                "Intent recorded. Agent execution pending."
            ),
            confidence_score=0.0,
        )

        return Response(
            {
                "execution_id": execution.pk,
                "thread_id": execution.thread_id,
                "parsed_intent": parsed,
                "status": "INTAKE_ONLY",
                "action_executed": False,
            },
            status=status.HTTP_201_CREATED,
        )
