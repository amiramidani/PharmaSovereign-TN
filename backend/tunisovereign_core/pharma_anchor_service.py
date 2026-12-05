import hashlib
import hmac
import os

from django.db import transaction
from django.utils import timezone

from tunisovereign_core.models import (
    StakeholderUser,
    CustodyAnchorRequest,
    CustodyTransfer,
    AgentLoopExecution,
)

from agent.skills.pharma_skills import (
    ZKBatchCustodyProverSkill,
)


def require_administrator(user):

    if not getattr(user, "is_authenticated", False):
        raise PermissionError("Authentication required")

    if user.pk is None:
        raise PermissionError("Persisted user required")

    actor = StakeholderUser.objects.get(pk=user.pk)

    if not actor.is_active:
        raise PermissionError("Inactive user")

    if actor.role != "NATIONAL_ADMIN":
        raise PermissionError(
            "National administrator required"
        )

    return actor


def derive_private_salt(transfer_id):

    key = os.environ.get(
        "PHARMA_COMMITMENT_SECRET",
        "",
    )

    try:
        raw_key = bytes.fromhex(key)
    except ValueError as exc:
        raise RuntimeError(
            "Invalid commitment secret"
        ) from exc

    if len(raw_key) != 32:
        raise RuntimeError(
            "A 256-bit commitment secret is required"
        )

    message = (
        "pharma-custody-v1:" + str(transfer_id)
    ).encode("utf-8")

    return hmac.new(
        raw_key,
        message,
        hashlib.sha256,
    ).hexdigest()


@transaction.atomic
def prepare_anchor_request(
    user,
    transfer_id,
    agent_execution_id,
):

    require_administrator(user)

    transfer = CustodyTransfer.objects.select_for_update().get(
        pk=transfer_id
    )

    execution = AgentLoopExecution.objects.get(
        pk=agent_execution_id
    )

    if transfer.from_node_id == transfer.to_node_id:
        raise ValueError("Invalid custody transfer")

    intent = execution.parsed_intent_json

    if not isinstance(intent, dict):
        raise ValueError("Invalid agent execution intent")

    if intent.get("intent") != "REQUEST_TRANSFER":
        raise ValueError("Agent execution is not a transfer request")

    execution_transfer_id = intent.get("transfer_id")

    if (
        type(execution_transfer_id) is not int
        or execution_transfer_id != transfer.pk
    ):
        raise ValueError("Agent execution transfer mismatch")

    request, created = (
        CustodyAnchorRequest.objects.get_or_create(
            transfer=transfer,
            defaults={
                "agent_execution": execution,
            },
        )
    )

    if request.agent_execution_id != execution.pk:
        raise ValueError(
            "Transfer already linked to another execution"
        )

    return request


@transaction.atomic
def approve_anchor_request(user, request_id):

    actor = require_administrator(user)

    request = (
        CustodyAnchorRequest.objects.select_for_update()
        .get(pk=request_id)
    )

    if request.status != CustodyAnchorRequest.Status.PENDING:
        raise ValueError("Request is not pending")

    execution = AgentLoopExecution.objects.select_for_update().get(
        pk=request.agent_execution_id
    )

    transfer = CustodyTransfer.objects.select_for_update().get(
        pk=request.transfer_id
    )

    batch = transfer.batch.__class__.objects.select_for_update().get(
        pk=transfer.batch_id
    )

    intent = execution.parsed_intent_json

    if not isinstance(intent, dict):
        raise ValueError("Invalid agent execution intent")

    if intent.get("intent") != "REQUEST_TRANSFER":
        raise PermissionError("Transfer intent required")

    if (
        type(intent.get("transfer_id")) is not int
        or intent["transfer_id"] != transfer.pk
    ):
        raise ValueError("Agent execution transfer mismatch")

    if transfer.from_node_id == transfer.to_node_id:
        raise ValueError("Invalid custody transfer")

    if batch.expiry_date <= timezone.localdate():
        raise ValueError("Expired or expiring medicine batch")

    if batch.current_node_id != transfer.from_node_id:
        raise ValueError("Batch custody location mismatch")

    salt = derive_private_salt(
        request.transfer_id
    )

    proof = ZKBatchCustodyProverSkill().execute(
        request.transfer_id,
        salt=salt,
    )

    request.commitment_hash = proof["commitment_hash"]

    request.approved_by = actor
    request.approved_at = timezone.now()

    request.status = (
        CustodyAnchorRequest.Status.APPROVED
    )

    request.save(
        update_fields=[
            "commitment_hash",
            "approved_by",
            "approved_at",
            "status",
            "updated_at",
        ]
    )

    return request


@transaction.atomic
def reject_anchor_request(user, request_id):

    require_administrator(user)

    request = (
        CustodyAnchorRequest.objects.select_for_update()
        .get(pk=request_id)
    )

    if request.status != CustodyAnchorRequest.Status.PENDING:
        raise ValueError("Request is not pending")

    request.status = CustodyAnchorRequest.Status.REJECTED

    request.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    return request


def rebuild_approved_commitment(request):

    if request.status not in {
        CustodyAnchorRequest.Status.APPROVED,
        CustodyAnchorRequest.Status.SUBMITTED,
        CustodyAnchorRequest.Status.ANCHORED,
    }:
        raise PermissionError(
            "Human approval required"
        )

    if not request.approved_by_id or not request.approved_at:
        raise PermissionError(
            "Missing approval evidence"
        )

    proof = ZKBatchCustodyProverSkill().execute(
        request.transfer_id,
        salt=derive_private_salt(
            request.transfer_id
        ),
    )

    if not hmac.compare_digest(
        proof["commitment_hash"],
        request.commitment_hash or "",
    ):
        raise ValueError(
            "Approved commitment mismatch"
        )

    return proof["commitment_hash"]
