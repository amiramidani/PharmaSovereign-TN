"""
Durable reservation for blockchain submission.

This module does not broadcast transactions.
A reserved request must be reconciled before
any further submission attempt.
"""

from django.db import transaction

from tunisovereign_core.pharma_execution_gate import (
    require_execution_evidence,
)

from agent.pharma_anchor_guard import (
    inspect_anchor_request,
)

from tunisovereign_core.models import (
    CustodyAnchorRequest,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
)


def reserve_anchor_submission(user, request_id):

    actor = require_administrator(user)

    if type(request_id) is not int or request_id <= 0:
        raise ValueError("Invalid anchor request identifier")

    # A reservation must be committed before a future
    # external blockchain side effect can occur.

    with transaction.atomic(durable=True):

        request = (
            CustodyAnchorRequest.objects
            .select_for_update()
            .get(pk=request_id)
        )

        actor = require_administrator(actor)

        if request.status in {
            CustodyAnchorRequest.Status.SUBMITTED,
            CustodyAnchorRequest.Status.ANCHORED,
        }:
            return {
                "request_id": request.pk,
                "reserved": False,
                "status": request.status,
                "requires_reconciliation": True,
                "transaction_submitted": False,
            }

        if request.status != CustodyAnchorRequest.Status.APPROVED:
            raise PermissionError(
                "Approved request required"
            )

        inspection = inspect_anchor_request(
            actor,
            request.pk,
        )

        if inspection["approval_verified"] is not True:
            raise PermissionError(
                "Approval verification required"
            )

        if inspection["anchor_candidate"] is not True:
            raise PermissionError(
                "Request is not an anchor candidate"
            )

        if request.tx_hash:
            raise ValueError(
                "Existing transaction requires reconciliation"
            )

        # Pharmaceutical evidence must be verified
        # before committing the submission reservation.
        require_execution_evidence(
            actor,
            request.transfer_id,
        )

        request.status = (
            CustodyAnchorRequest.Status.SUBMITTED
        )

        request.save(
            update_fields=[
                "status",
                "updated_at",
            ]
        )

        return {
            "request_id": request.pk,
            "reserved": True,
            "status": request.status,
            "requires_reconciliation": False,
            "transaction_submitted": False,
        }
