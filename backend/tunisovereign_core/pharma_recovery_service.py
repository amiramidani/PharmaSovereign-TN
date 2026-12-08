"""
Recover confirmed blockchain transactions without resubmission.
"""

from django.db import transaction

from tunisovereign_core.models import (
    CustodyAnchorRequest,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
    rebuild_approved_commitment,
)

from tunisovereign_core.pharma_receipt_service import (
    reconcile_anchor_receipt,
)

from contracts.pharma_blockchain_client import (
    PharmaBlockchainClient,
)


@transaction.atomic
def recover_anchor_request(user, request_id):

    actor = require_administrator(user)

    if type(request_id) is not int or request_id <= 0:
        raise ValueError("Invalid anchor request identifier")

    request = (
        CustodyAnchorRequest.objects
        .select_for_update()
        .select_related("agent_execution")
        .get(pk=request_id)
    )

    allowed_statuses = {
        CustodyAnchorRequest.Status.APPROVED,
        CustodyAnchorRequest.Status.SUBMITTED,
        CustodyAnchorRequest.Status.ANCHORED,
    }

    if request.status not in allowed_statuses:
        raise PermissionError("Approved request required")

    intent = request.agent_execution.parsed_intent_json

    if not isinstance(intent, dict):
        raise ValueError("Invalid agent intent")

    if intent.get("intent") != "REQUEST_TRANSFER":
        raise PermissionError("Transfer intent required")

    if (
        type(intent.get("transfer_id")) is not int
        or intent["transfer_id"] != request.transfer_id
    ):
        raise ValueError("Agent execution transfer mismatch")

    commitment = rebuild_approved_commitment(request)

    client = PharmaBlockchainClient()

    if request.chain_id is not None:

        if request.chain_id != client.w3.eth.chain_id:
            raise ValueError("Chain mismatch")

    if request.contract_address:

        if (
            request.contract_address.lower()
            != client.address.lower()
        ):
            raise ValueError("Contract mismatch")

    recovered = client.recover_anchor(commitment)

    if recovered is None:

        if request.tx_hash or request.status == "ANCHORED":
            raise RuntimeError(
                "Existing blockchain evidence cannot be recovered"
            )

        return {
            "request_id": request.pk,
            "status": request.status,
            "recovered": False,
            "receipt_id": None,
            "tx_hash": None,
            "transaction_submitted": False,
        }

    if recovered["commitment_hash"] != commitment:
        raise ValueError("Recovered commitment mismatch")

    if request.tx_hash:

        if request.tx_hash != recovered["tx_hash"]:
            raise ValueError("Recovered transaction mismatch")

    require_administrator(actor)

    receipt = reconcile_anchor_receipt(
        actor,
        request.pk,
        recovered["tx_hash"],
    )

    request.refresh_from_db()

    return {
        "request_id": request.pk,
        "status": request.status,
        "recovered": True,
        "receipt_id": receipt.pk,
        "tx_hash": receipt.tx_hash,
        "transaction_submitted": False,
    }
