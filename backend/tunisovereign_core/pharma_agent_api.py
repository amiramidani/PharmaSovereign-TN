"""Authenticated pharmaceutical agent execution API."""

import logging
import os
from uuid import uuid4

from rest_framework import serializers, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import JSONParser

from agent.pharma_secure_agent import run_secure_agent
from agent.pharma_access import resolve_access

from .models import AgentLoopExecution
from .pharma_darja_api import CanSubmitDarjaIntent
from .pharma_anchor_serializers import StrictInputSerializer


logger = logging.getLogger(__name__)


class PharmaAgentInputSerializer(StrictInputSerializer):

    text = serializers.CharField(
        max_length=2000,
        allow_blank=False,
        trim_whitespace=True,
    )

    synthetic = serializers.BooleanField(default=False)

    as_of = serializers.DateField(
        required=False,
        allow_null=True,
    )

    enable_rebalancing = serializers.BooleanField(
        default=False
    )

    def validate_text(self, value):

        if type(self.initial_data["text"]) is not str:
            raise serializers.ValidationError(
                "Text must be a string."
            )

        return value

    def validate(self, attrs):

        for field in (
            "synthetic",
            "enable_rebalancing",
        ):

            if field in self.initial_data:

                if type(self.initial_data[field]) is not bool:

                    raise serializers.ValidationError({
                        field: "JSON boolean required."
                    })

        if attrs["synthetic"] and not attrs.get("as_of"):

            raise serializers.ValidationError({
                "as_of": "Simulation reference date required."
            })

        if attrs["enable_rebalancing"]:

            if not attrs["synthetic"]:

                raise serializers.ValidationError(
                    "Rebalancing requires simulation mode."
                )

        return attrs


class PharmaAgentView(APIView):

    permission_classes = [
        IsAuthenticated,
        CanSubmitDarjaIntent,
    ]

    parser_classes = [JSONParser]

    def post(self, request):

        serializer = PharmaAgentInputSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        return execute_pharma_agent(request, data)


def execute_pharma_agent(
    request,
    data,
    *,
    llm=None,
    trigger_source="PHARMA_AGENT_REST",
):
    """Shared authenticated pharmaceutical execution."""

    user = request.user

    if not user.is_active:
        return Response(
            {"detail": "Access denied."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if data["synthetic"] and user.role != "NATIONAL_ADMIN":

        return Response(
            {"detail": "Simulation requires national administrator."},
            status=status.HTTP_403_FORBIDDEN,
        )

    reference_date = data.get("as_of")
    thread_id = uuid4().hex
    persist = os.getenv("PHARMA_PERSIST_GENERAL_GRAPH") == "1"

    try:

        access = resolve_access(user)

        result = run_secure_agent(
            user,
            data["text"],
            synthetic=data["synthetic"],
            as_of=(
                reference_date.isoformat()
                if reference_date else None
            ),
            enable_rebalancing=data["enable_rebalancing"],
            **({"llm": llm} if llm is not None else {}),
            **({"execution_id": thread_id} if persist else {}),
        )

        if resolve_access(user) != access:
            raise PermissionError("Access changed")

        if result.get("action_executed") is not False:
            raise RuntimeError("Unexpected agent action")

    except PermissionError:

        return Response(
            {"detail": "Agent operation not authorized."},
            status=status.HTTP_403_FORBIDDEN,
        )

    except Exception as error:

        logger.warning(
            "Pharmaceutical agent failed: %s",
            type(error).__name__,
        )

        return Response(
            {
                "detail": "Agent temporarily unavailable.",
                "action_executed": False,
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    parsed = result.get("parsed_intent") or {}

    allowed_fields = (
        "intent",
        "governorates",
        "gtin",
        "lot_number",
        "quantity",
        "requires_clarification",
        "requires_human_review",
        "provider",
        "model",
        "classifier_intent",
        "classifier_confidence",
        "classifier_margin",
        "llm_intent",
        "hybrid_route",
    )

    public_intent = {
        key: parsed[key]
        for key in allowed_fields
        if key in parsed
    }

    public_intent["request_scope"] = {
        "user_id": str(user.pk),
        "role": user.role,
        "governorate": user.governorate,
        "pharmacy_node_id": (
            str(user.pharmacy_node_id)
            if user.pharmacy_node_id else None
        ),
    }

    public_intent["processing_status"] = result.get(
        "status", "UNKNOWN"
    )

    public_intent["synthetic"] = data["synthetic"]

    public_intent["action_executed"] = False

    recommendation = str(
        result.get("recommendation") or ""
    )

    tools = result.get("mcp_tools_invoked") or []

    execution = AgentLoopExecution.objects.create(
        thread_id=thread_id,
        trigger_source=trigger_source,
        darja_transcript=data["text"],
        parsed_intent_json=public_intent,
        mcp_tools_invoked=tools,
        skills_executed=result.get("skills_executed") or [],
        final_recommendation=recommendation,
        confidence_score=0.0,
    )

    return Response(
        {
            "execution_id": execution.pk,
            "thread_id": execution.thread_id,
            "checkpoint_persisted": result.get("checkpoint_persisted", False),
            "parsed_intent": public_intent,
            "status": result.get("status"),
            "recommendation": recommendation,
            "mcp_tools_invoked": tools,
            "analysis": result.get("analysis") or {},
            "rebalancing": result.get("rebalancing") or {},
            "policy": result.get("policy") or {},
            "synthetic": data["synthetic"],
            "requires_human_review": (
                result.get("requires_human_review", False)
                or public_intent.get("intent") == "REQUEST_TRANSFER"
            ),
            "action_executed": False,
        },
        status=status.HTTP_201_CREATED,
    )
