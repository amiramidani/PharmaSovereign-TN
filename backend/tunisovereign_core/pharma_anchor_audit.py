"""Persistent administrative audit events."""

import uuid

from django.db import transaction

from tunisovereign_core.models import (
    CustodyAnchorAuditEvent,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
)


@transaction.atomic(durable=True)
def begin_anchor_audit(
    user,
    operation,
    request_id=None,
):

    actor = require_administrator(user)

    if operation not in {
        "CREATE",
        "REVIEW",
        "START",
        "APPROVE",
        "REJECT",
        "RESUME",
        "SUBMIT",
        "MONITOR",
    }:

        raise ValueError(
            "Invalid audit operation"
        )

    return CustodyAnchorAuditEvent.objects.create(
        correlation_id=uuid.uuid4(),
        actor_id=actor.pk,
        request_id=request_id,
        operation=operation,
        phase=CustodyAnchorAuditEvent.Phase.STARTED,
    )


@transaction.atomic(durable=True)
def finish_anchor_audit(
    event,
    http_status,
    request_id=None,
):

    if event.phase != "STARTED":
        raise ValueError("Invalid initial audit event")

    if type(http_status) is not int:
        raise ValueError("Invalid HTTP status")

    if not 100 <= http_status <= 599:
        raise ValueError("Invalid HTTP status")

    if event.request_id is not None:

        if (
            request_id is not None
            and request_id != event.request_id
        ):

            raise ValueError(
                "Audit request mismatch"
            )

        request_id = event.request_id

    return CustodyAnchorAuditEvent.objects.create(
        correlation_id=event.correlation_id,
        actor_id=event.actor_id,
        request_id=request_id,
        operation=event.operation,
        phase=CustodyAnchorAuditEvent.Phase.FINISHED,
        http_status=http_status,
    )
