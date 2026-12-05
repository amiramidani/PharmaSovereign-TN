"""
Explicit administrative actions for the anchor workflow.

The LLM cannot authorize or automatically broadcast
a blockchain transaction through this interface.
"""

from agent.pharma_secure_agent import (
    run_secure_anchor_review,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
)

from tunisovereign_core.pharma_anchor_executor import (
    execute_anchor_submission,
)

from tunisovereign_core.pharma_transaction_monitor import (
    monitor_anchor_transaction,
)


def run_secure_anchor_action(
    user,
    request_id,
    *,
    action,
):

    actor = require_administrator(user)

    if type(request_id) is not int or request_id <= 0:
        raise ValueError(
            "Invalid anchor request identifier"
        )

    if action not in (
        "SUBMIT",
        "MONITOR",
    ):
        raise ValueError(
            "Explicit SUBMIT or MONITOR action required"
        )

    review = run_secure_anchor_review(
        actor,
        request_id,
    )

    route = review.get("anchor_route")

    if review.get("action_executed") is not False:
        raise RuntimeError(
            "Unexpected action during anchor review"
        )

    if action == "SUBMIT":

        if route in {
            "reconciliation_required",
            "already_anchored",
        }:

            return {
                "request_id": request_id,
                "requested_action": action,
                "anchor_route": route,
                "transaction_submitted": False,
                "requires_reconciliation": True,
                "action_executed": False,
                "automatic_retry_allowed": False,
            }

        if route != "anchor_candidate":

            raise PermissionError(
                "Anchor request is not eligible for submission"
            )

        result = execute_anchor_submission(
            actor,
            request_id,
        )

    else:

        if route not in {
            "reconciliation_required",
            "already_anchored",
        }:

            raise PermissionError(
                "No submitted anchor to monitor"
            )

        result = monitor_anchor_transaction(
            actor,
            request_id,
        )

    if result.get("action_executed") is not False:

        raise RuntimeError(
            "Unexpected physical custody action"
        )

    return {
        **result,
        "requested_action": action,
        "review_route": route,
        "automatic_retry_allowed": False,
    }
