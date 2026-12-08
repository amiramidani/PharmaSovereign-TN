"""
Secure blockchain submission orchestration.

A successful reservation permits one submission attempt.
Ambiguous failures require reconciliation, never blind retries.
"""

from django.db import transaction

from contracts.pharma_blockchain_client import (
    PharmaBlockchainClient,
)

from tunisovereign_core.models import (
    CustodyAnchorRequest,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
    rebuild_approved_commitment,
)

from tunisovereign_core.pharma_execution_gate import (
    require_execution_evidence,
)

from tunisovereign_core.pharma_submission_service import (
    reserve_anchor_submission,
)

from tunisovereign_core.pharma_transaction_service import (
    persist_submission_hash,
)


def _bind_reserved_network(actor, request_id, client):

    chain_id = client.w3.eth.chain_id
    address = client.address

    with transaction.atomic(durable=True):

        request = (
            CustodyAnchorRequest.objects
            .select_for_update()
            .get(pk=request_id)
        )

        require_administrator(actor)

        if request.status != "SUBMITTED":
            raise PermissionError(
                "Reserved request required"
            )

        if request.tx_hash:
            raise ValueError(
                "Transaction already registered"
            )

        if (
            request.chain_id is not None
            and request.chain_id != chain_id
        ):
            raise ValueError("Chain mismatch")

        if (
            request.contract_address
            and request.contract_address.lower()
            != address.lower()
        ):
            raise ValueError("Contract mismatch")

        commitment = rebuild_approved_commitment(
            request
        )

        # Recheck pharmaceutical evidence before
        # allowing the external submission attempt.
        require_execution_evidence(
            actor,
            request.transfer_id,
        )

        request.chain_id = chain_id
        request.contract_address = address

        request.save(
            update_fields=[
                "chain_id",
                "contract_address",
                "updated_at",
            ]
        )

        return commitment, chain_id, address


def execute_anchor_submission(user, request_id):

    actor = require_administrator(user)

    reservation = reserve_anchor_submission(
        actor,
        request_id,
    )

    if reservation["reserved"] is not True:

        return {
            "request_id": request_id,
            "status": reservation["status"],
            "transaction_submitted": False,
            "requires_reconciliation": True,
            "action_executed": False,
        }

    # The client checks configured deployment identity.
    client = PharmaBlockchainClient()

    commitment, chain_id, address = (
        _bind_reserved_network(
            actor,
            request_id,
            client,
        )
    )

    if client.w3.eth.chain_id != chain_id:
        raise RuntimeError(
            "Blockchain network changed"
        )

    if client.address.lower() != address.lower():
        raise RuntimeError(
            "Blockchain contract changed"
        )

    # Do not retry automatically if this raises.
    # The durable reservation remains in PostgreSQL.
    tx_hash = client.submit_anchor(commitment)

    result = persist_submission_hash(
        actor,
        request_id,
        commitment=commitment,
        tx_hash=tx_hash,
        chain_id=chain_id,
        contract_address=address,
    )

    return {
        "request_id": request_id,
        "status": result["status"],
        "tx_hash": result["tx_hash"],
        "chain_id": chain_id,
        "contract_address": address,
        "transaction_submitted": True,
        "requires_reconciliation": True,
        "action_executed": False,
    }
