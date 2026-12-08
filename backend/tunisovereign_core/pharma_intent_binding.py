"""Administrative binding of a recorded intent to a custody record."""

from django.db import transaction
from django.utils import timezone

from agent.pharma_access import resolve_access

from tunisovereign_core.models import (
    AgentLoopExecution,
    CustodyTransfer,
    CustodyAnchorRequest,
    MedicineBatch,
    StakeholderUser,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
    prepare_anchor_request,
)


@transaction.atomic
def bind_transfer_intent(
    user,
    execution_id,
    transfer_id,
):

    actor = require_administrator(user)

    for identifier in (execution_id, transfer_id):

        if type(identifier) is not int or identifier <= 0:
            raise ValueError("Invalid identifier")

    transfer = (
        CustodyTransfer.objects
        .select_for_update()
        .get(pk=transfer_id)
    )

    execution = (
        AgentLoopExecution.objects
        .select_for_update()
        .get(pk=execution_id)
    )

    batch = (
        MedicineBatch.objects
        .select_for_update()
        .get(pk=transfer.batch_id)
    )

    if execution.trigger_source != "PHARMA_AGENT_REST":
        raise ValueError("Verified agent execution required")

    intent = execution.parsed_intent_json

    if not isinstance(intent, dict):
        raise ValueError("Invalid intent")

    if intent.get("intent") != "REQUEST_TRANSFER":
        raise ValueError("Transfer intent required")

    if intent.get("processing_status") != "PENDING_HUMAN_REVIEW":
        raise ValueError("Human review state required")

    if intent.get("requires_clarification") is not False:
        raise ValueError("Incomplete transfer request")

    if intent.get("synthetic") is not False:
        raise PermissionError("Synthetic request prohibited")

    if intent.get("action_executed") is not False:
        raise ValueError("Unexpected execution state")

    scope = intent.get("request_scope")

    if not isinstance(scope, dict):
        raise PermissionError("Missing requester scope")

    requester = StakeholderUser.objects.get(
        pk=scope.get("user_id"),
        is_active=True,
    )

    if requester.role != scope.get("role"):
        raise PermissionError("Requester role changed")

    access = resolve_access(requester)

    if not access.allows_transfer_request():
        raise PermissionError("Requester role prohibited")

    if not access.allows_node(transfer.from_node_id):
        raise PermissionError("Unauthorized source pharmacy")

    if intent.get("gtin") != batch.gtin:
        raise ValueError("GTIN mismatch")

    lot = intent.get("lot_number")

    if (
        not isinstance(lot, str)
        or lot.casefold() != batch.lot_number.casefold()
    ):
        raise ValueError("Lot mismatch")

    quantity = intent.get("quantity")

    if type(quantity) is not int or quantity <= 0:
        raise ValueError("Invalid requested quantity")

    regions = intent.get("governorates")

    if (
        not isinstance(regions, list)
        or len(regions) != 1
        or not isinstance(regions[0], str)
        or regions[0].strip().casefold()
            != transfer.to_node.governorate.strip().casefold()
    ):
        raise ValueError("Destination mismatch")

    if transfer.from_node_id == transfer.to_node_id:
        raise ValueError("Invalid transfer destination")

    if batch.current_node_id != transfer.from_node_id:
        raise ValueError("Current custody mismatch")

    if batch.expiry_date <= timezone.localdate():
        raise ValueError("Expired batch")

    # Legacy binding remains compatible when no proposal exists. If a proposal
    # exists, an explicit decision and exact facility/lot/quantity match are
    # mandatory; a rejected or pending proposal cannot be bypassed by this API.
    if "custody_proposal" in intent:
        proposal = intent["custody_proposal"]
        expected = {
            "status": "APPROVED_FOR_REVIEW",
            "batch_id": batch.pk,
            "source_id": str(transfer.from_node_id),
            "destination_id": str(transfer.to_node_id),
            "requested_quantity": quantity,
            "requester_id": str(requester.pk),
        }
        if (not isinstance(proposal, dict)
                or any(proposal.get(key) != value for key, value in expected.items())):
            raise ValueError("Approved proposal evidence mismatch")

    existing_transfer = intent.get("transfer_id")

    if (
        existing_transfer is not None
        and (
            type(existing_transfer) is not int
            or existing_transfer != transfer.pk
        )
    ):
        raise ValueError("Conflicting transfer binding")

    if (
        CustodyAnchorRequest.objects
        .filter(agent_execution_id=execution.pk)
        .exclude(transfer_id=transfer.pk)
        .exists()
    ):
        raise ValueError("Execution already linked")

    updated = {
        **intent,
        "transfer_id": transfer.pk,
        "binding_status": "ADMINISTRATIVELY_MATCHED",
        "binding_actor_id": (
            intent.get("binding_actor_id")
            if existing_transfer == transfer.pk
            and intent.get("binding_status")
                == "ADMINISTRATIVELY_MATCHED"
            else actor.pk
        ),
        "requested_quantity_verified": False,
        "requires_human_review": True,
        "execution_allowed": False,
    }

    if updated != intent:

        execution.parsed_intent_json = updated

        execution.save(
            update_fields=["parsed_intent_json"]
        )

    anchor = prepare_anchor_request(
        actor,
        transfer_id=transfer.pk,
        agent_execution_id=execution.pk,
    )

    return {
        "request_id": anchor.pk,
        "execution_id": execution.pk,
        "transfer_id": transfer.pk,
        "status": anchor.status,
        "binding_status": "ADMINISTRATIVELY_MATCHED",
        "requested_quantity_verified": False,
        "execution_allowed": False,
        "action_executed": False,
        "transaction_submitted": False,
    }
