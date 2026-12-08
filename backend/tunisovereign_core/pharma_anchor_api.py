"""
Administrative REST interface for custody anchor requests.

All decisions and blockchain operations are delegated
to existing secured services.
"""

import logging

from collections.abc import Mapping

from django.core.exceptions import ObjectDoesNotExist
from django.db import IntegrityError, transaction

from rest_framework import (
    mixins,
    viewsets,
    status,
)

from rest_framework.decorators import action
from rest_framework.exceptions import (
    APIException,
    NotFound,
    PermissionDenied,
    ValidationError,
)

from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from rest_framework_simplejwt.authentication import (
    JWTAuthentication,
)

from agent.pharma_secure_agent import (
    run_secure_anchor_review,
    decide_secure_anchor_request,
)

from agent.pharma_anchor_resume import (
    run_anchor_approval_workflow,
)

from agent.pharma_anchor_action import (
    run_secure_anchor_action,
)

from tunisovereign_core.models import (
    CustodyAnchorRequest,
    AgentLoopExecution,
)

from tunisovereign_core.pharma_intent_binding import (
    bind_transfer_intent,
)

from tunisovereign_core.permissions import (
    IsNationalAdmin,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
    prepare_anchor_request,
)

from tunisovereign_core.pharma_anchor_serializers import (
    AnchorRequestCreateSerializer,
    AnchorEmptyActionSerializer,
    AnchorRequestReadSerializer,
)


from tunisovereign_core.pharma_anchor_audit import (
    begin_anchor_audit,
    finish_anchor_audit,
)


logger = logging.getLogger(__name__)


class AnchorConflict(APIException):

    status_code = 409
    default_detail = (
        "Anchor operation conflicts with current state."
    )
    default_code = "anchor_conflict"


class AnchorServiceUnavailable(APIException):

    status_code = 503
    default_detail = (
        "Anchor operation unavailable. "
        "Inspect current request state before proceeding."
    )
    default_code = "anchor_service_unavailable"


PUBLIC_RESULT_FIELDS = (
    "request_id",
    "status",
    "anchor_route",
    "review_route",
    "human_decision",
    "requested_action",
    "workflow_suspended",
    "transaction_state",
    "transaction_submitted",
    "requires_reconciliation",
    "automatic_retry_allowed",
    "action_executed",
    "tx_hash",
    "chain_id",
    "contract_address",
    "receipt_id",
    "recovered",
)


def public_result(result):

    if not isinstance(result, Mapping):

        raise RuntimeError(
            "Unexpected anchor result"
        )

    output = {}

    for field in PUBLIC_RESULT_FIELDS:

        if field not in result:
            continue

        value = result[field]

        if value is None or type(value) in (
            str,
            int,
            bool,
        ):

            output[field] = value

    return output


def secured_call(function, *args, **kwargs):

    try:

        return function(*args, **kwargs)

    except PermissionError:

        raise PermissionDenied(
            "Anchor operation not authorized."
        )

    except ObjectDoesNotExist:

        raise NotFound(
            "Requested resource not found."
        )

    except IntegrityError:

        raise AnchorConflict()

    except ValueError:

        raise AnchorConflict()

    except Exception as error:

        # Do not expose internal exception messages,
        # credentials, private witnesses or RPC details.
        logger.warning(
            "Anchor operation failed: %s",
            type(error).__name__,
        )

        raise AnchorServiceUnavailable()


class PharmaAnchorRequestViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):

    authentication_classes = [
        JWTAuthentication,
    ]

    permission_classes = [
        IsAuthenticated,
        IsNationalAdmin,
    ]

    parser_classes = [
        JSONParser,
    ]

    queryset = (
        CustodyAnchorRequest.objects
        .all()
        .order_by("-created_at", "-pk")
    )

    serializer_class = (
        AnchorRequestReadSerializer
    )

    lookup_value_regex = r"[1-9][0-9]{0,18}"

    http_method_names = [
        "get",
        "post",
        "head",
        "options",
    ]

    def initial(self, request, *args, **kwargs):

        super().initial(
            request,
            *args,
            **kwargs,
        )

        secured_call(
            require_administrator,
            request.user,
        )

        self._anchor_audit_event = None

        pk = kwargs.get("pk")

        if pk is not None:

            if int(pk) > 9223372036854775807:
                raise NotFound("Invalid request identifier.")

        if request.method == "POST":

            self._anchor_audit_event = secured_call(
                begin_anchor_audit,
                request.user,
                self.action.upper(),
                int(pk) if pk is not None else None,
            )

    def finalize_response(
        self,
        request,
        response,
        *args,
        **kwargs,
    ):

        event = getattr(
            self,
            "_anchor_audit_event",
            None,
        )

        if event is not None:

            request_id = event.request_id

            data = getattr(response, "data", None)

            if (
                request_id is None
                and isinstance(data, Mapping)
            ):

                candidate = data.get("id")

                if type(candidate) is int:
                    request_id = candidate

            try:

                finish_anchor_audit(
                    event,
                    response.status_code,
                    request_id=request_id,
                )

            except Exception as error:

                logger.error(
                    "Audit completion failed: %s",
                    type(error).__name__,
                )

                response = Response(
                    {
                        "detail": (
                            "Operation outcome uncertain. "
                            "Inspect current request state."
                        ),
                        "automatic_retry_allowed": False,
                    },
                    status=503,
                )

        return super().finalize_response(
            request,
            response,
            *args,
            **kwargs,
        )

    def get_serializer_class(self):

        if self.action == "create":

            return AnchorRequestCreateSerializer

        if self.action in {
            "review",
            "start",
            "approve",
            "reject",
            "resume",
            "submit",
            "monitor",
        }:

            return AnchorEmptyActionSerializer

        return AnchorRequestReadSerializer

    def get_queryset(self):

        queryset = super().get_queryset()

        requested_status = (
            self.request.query_params.get(
                "status"
            )
        )

        if (
            self.action == "list"
            and requested_status is not None
        ):

            if requested_status not in (
                CustodyAnchorRequest.Status.values
            ):

                raise ValidationError({
                    "status": "Invalid anchor status.",
                })

            queryset = queryset.filter(
                status=requested_status
            )

        return queryset

    def create(self, request, *args, **kwargs):

        serializer = self.get_serializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        identifiers = serializer.validated_data

        execution = secured_call(
            AgentLoopExecution.objects.get,
            pk=identifiers["agent_execution_id"],
        )

        if execution.trigger_source == "PHARMA_AGENT_REST":

            binding = secured_call(
                bind_transfer_intent,
                request.user,
                execution_id=execution.pk,
                transfer_id=identifiers["transfer_id"],
            )

            anchor = secured_call(
                CustodyAnchorRequest.objects.get,
                pk=binding["request_id"],
            )

        else:

            anchor = secured_call(
                prepare_anchor_request,
                request.user,
                **identifiers,
            )

        return Response(
            AnchorRequestReadSerializer(
                anchor
            ).data,
            status=status.HTTP_200_OK,
        )

    def _perform_action(
        self,
        request,
        function,
        *args,
        **kwargs,
    ):

        serializer = AnchorEmptyActionSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        anchor = self.get_object()

        result = secured_call(
            function,
            request.user,
            anchor.pk,
            *args,
            **kwargs,
        )

        anchor.refresh_from_db()

        return Response({
            "anchor_request": (
                AnchorRequestReadSerializer(
                    anchor
                ).data
            ),
            "result": secured_call(
                public_result,
                result,
            ),
        })

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None, **kwargs):

        return self._perform_action(
            request,
            run_secure_anchor_review,
        )

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None, **kwargs):

        return self._perform_action(
            request,
            run_anchor_approval_workflow,
            resume=False,
        )

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None, **kwargs):

        return self._perform_action(
            request,
            decide_secure_anchor_request,
            "APPROVE",
        )

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None, **kwargs):

        return self._perform_action(
            request,
            decide_secure_anchor_request,
            "REJECT",
        )

    @action(detail=True, methods=["post"])
    def resume(self, request, pk=None, **kwargs):

        return self._perform_action(
            request,
            run_anchor_approval_workflow,
            resume=True,
        )

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None, **kwargs):

        return self._perform_action(
            request,
            run_secure_anchor_action,
            action="SUBMIT",
        )

    @action(detail=True, methods=["post"])
    def monitor(self, request, pk=None, **kwargs):

        return self._perform_action(
            request,
            run_secure_anchor_action,
            action="MONITOR",
        )
