"""
Read-only blockchain monitoring and verified reconciliation.

This module never broadcasts or retries transactions.
"""

from django.db import transaction

from web3 import Web3
from web3.exceptions import TransactionNotFound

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

from tunisovereign_core.pharma_transaction_service import (
    validate_transaction_hash,
)

from tunisovereign_core.pharma_recovery_service import (
    recover_anchor_request,
)

from tunisovereign_core.pharma_receipt_service import (
    reconcile_anchor_receipt,
)


def _result(request, state, **extra):

    return {
        "request_id": request.pk,
        "status": request.status,
        "transaction_state": state,
        "tx_hash": request.tx_hash,
        "transaction_submitted": False,
        "action_executed": False,
        "automatic_retry_allowed": False,
        "requires_reconciliation": state != "CONFIRMED",
        **extra,
    }


def _validate_network(request, client):

    if (
        request.chain_id is not None
        and request.chain_id != client.w3.eth.chain_id
    ):
        raise ValueError("Chain mismatch")

    if (
        request.contract_address
        and request.contract_address.lower()
        != client.address.lower()
    ):
        raise ValueError("Contract mismatch")


def _validate_transaction(client, tx, commitment, tx_hash):

    if Web3.to_hex(tx["hash"]).lower() != tx_hash:
        raise ValueError("Transaction hash mismatch")

    destination = tx.get("to")

    if (
        not destination
        or destination.lower() != client.address.lower()
    ):
        raise ValueError("Transaction destination mismatch")

    function, arguments = (
        client.contract.decode_function_input(
            tx["input"]
        )
    )

    if function.fn_name != "anchorCustodyCommitment":
        raise ValueError("Unexpected transaction function")

    if Web3.to_hex(
        arguments["commitmentHash"]
    ).lower() != commitment.lower():

        raise ValueError("Transaction commitment mismatch")


@transaction.atomic
def monitor_anchor_transaction(user, request_id):

    actor = require_administrator(user)

    if type(request_id) is not int or request_id <= 0:
        raise ValueError("Invalid request identifier")

    request = (
        CustodyAnchorRequest.objects
        .select_for_update()
        .get(pk=request_id)
    )

    require_administrator(actor)

    if request.status not in {
        CustodyAnchorRequest.Status.SUBMITTED,
        CustodyAnchorRequest.Status.ANCHORED,
    }:
        raise PermissionError(
            "Submitted or anchored request required"
        )

    commitment = rebuild_approved_commitment(
        request
    )

    # A reservation may have been committed before
    # the executor obtained a blockchain connection.
    if (
        request.chain_id is None
        or not request.contract_address
    ):

        if request.tx_hash or request.status == "ANCHORED":
            raise ValueError(
                "Incomplete blockchain identity"
            )

        return _result(
            request,
            "UNBOUND_RESERVATION",
        )

    client = PharmaBlockchainClient()

    _validate_network(request, client)

    if not request.tx_hash:

        recovered = recover_anchor_request(
            actor,
            request.pk,
        )

        request.refresh_from_db()

        if recovered["recovered"] is True:

            if request.status != "ANCHORED":
                raise RuntimeError(
                    "Recovery did not reconcile request"
                )

            return _result(
                request,
                "CONFIRMED",
                recovered=True,
                receipt_id=recovered["receipt_id"],
            )

        return _result(
            request,
            "SUBMISSION_UNKNOWN",
            recovered=False,
        )

    tx_hash = validate_transaction_hash(
        request.tx_hash
    )

    try:

        receipt = client.w3.eth.get_transaction_receipt(
            tx_hash
        )

    except TransactionNotFound:

        if request.status == "ANCHORED":
            raise RuntimeError(
                "Previously anchored receipt missing"
            )

        try:

            tx = client.w3.eth.get_transaction(
                tx_hash
            )

        except TransactionNotFound:

            return _result(
                request,
                "TRANSACTION_UNKNOWN",
            )

        _validate_transaction(
            client,
            tx,
            commitment,
            tx_hash,
        )

        if tx.get("blockNumber") is None:

            return _result(
                request,
                "PENDING",
            )

        return _result(
            request,
            "RECEIPT_UNAVAILABLE",
        )

    if Web3.to_hex(
        receipt["transactionHash"]
    ).lower() != tx_hash:

        raise ValueError("Receipt hash mismatch")

    if receipt["status"] == 0:

        if request.status == "ANCHORED":
            raise RuntimeError(
                "Previously anchored transaction reverted"
            )

        tx = client.w3.eth.get_transaction(
            tx_hash
        )

        _validate_transaction(
            client,
            tx,
            commitment,
            tx_hash,
        )

        return _result(
            request,
            "REVERTED",
        )

    if receipt["status"] != 1:
        raise ValueError("Invalid receipt status")

    verified_receipt = reconcile_anchor_receipt(
        actor,
        request.pk,
        tx_hash,
    )

    request.refresh_from_db()

    if request.status != "ANCHORED":
        raise RuntimeError(
            "Receipt reconciliation incomplete"
        )

    return _result(
        request,
        "CONFIRMED",
        receipt_id=verified_receipt.pk,
        recovered=False,
    )
