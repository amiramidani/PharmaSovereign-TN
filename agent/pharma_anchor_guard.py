"""
Read-only authorization and consistency checks
for the pharmaceutical blockchain workflow.
"""

from tunisovereign_core.models import (
    CustodyAnchorRequest,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
    rebuild_approved_commitment,
)


def inspect_anchor_request(user, request_id):

    require_administrator(user)

    if type(request_id) is not int or request_id <= 0:
        raise ValueError("Invalid anchor request identifier")

    request = (
        CustodyAnchorRequest.objects
        .select_related("agent_execution", "transfer")
        .get(pk=request_id)
    )

    intent = request.agent_execution.parsed_intent_json

    if not isinstance(intent, dict):
        raise ValueError("Invalid agent intent")

    if intent.get("intent") != "REQUEST_TRANSFER":
        raise PermissionError("Transfer intent required")

    transfer_id = intent.get("transfer_id")

    if (
        type(transfer_id) is not int
        or transfer_id != request.transfer_id
    ):
        raise ValueError("Agent execution transfer mismatch")

    if request.transfer.from_node_id == request.transfer.to_node_id:
        raise ValueError("Invalid custody transfer")

    result = {
        "request_id": request.pk,
        "transfer_id": request.transfer_id,
        "agent_execution_id": request.agent_execution_id,
        "status": request.status,
        "approval_verified": False,
        "requires_human_approval": False,
        "requires_reconciliation": False,
        "anchor_candidate": False,
        "action_executed": False,
        "commitment_hash": None,
        "tx_hash": None,
    }

    status = CustodyAnchorRequest.Status

    if request.status == status.PENDING:

        result["requires_human_approval"] = True

    elif request.status == status.REJECTED:

        pass

    elif request.status == status.ERROR:

        result["requires_reconciliation"] = True

    elif request.status in {
        status.APPROVED,
        status.SUBMITTED,
        status.ANCHORED,
    }:

        commitment = rebuild_approved_commitment(
            request
        )

        result["approval_verified"] = True
        result["commitment_hash"] = commitment
        result["tx_hash"] = request.tx_hash

        if request.status == status.APPROVED:

            if request.tx_hash:
                result["requires_reconciliation"] = True
            else:
                result["anchor_candidate"] = True

        elif request.status == status.SUBMITTED:

            result["requires_reconciliation"] = True

        elif request.status == status.ANCHORED:

            if not request.tx_hash:
                raise ValueError(
                    "Anchored request has no transaction hash"
                )

    else:

        raise ValueError("Unknown anchor request status")

    return result
