"""
Persistent human-in-the-loop workflow.

No blockchain transaction is executed here.
Django remains the source of authorization.
"""

from langgraph.types import Command

from agent.pharma_agent import build_pharma_agent

from agent.pharma_anchor_guard import (
    inspect_anchor_request,
)

from agent.pharma_checkpoint import (
    pharma_checkpoint_store,
    anchor_thread_id,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
)


def approval_config(user_id, request_id):

    return {
        "configurable": {
            "thread_id": (
                anchor_thread_id(user_id, request_id)
                + ":approval:v1"
            ),
        },
    }


def run_anchor_approval_workflow(
    user,
    request_id,
    *,
    resume=False,
):

    actor = require_administrator(user)

    if type(request_id) is not int or request_id <= 0:
        raise ValueError("Invalid request identifier")

    if type(resume) is not bool:
        raise ValueError("Invalid resume flag")

    def authorized_inspection(identifier):

        if identifier != request_id:
            raise PermissionError(
                "Checkpoint request mismatch"
            )

        current_actor = require_administrator(actor)

        return inspect_anchor_request(
            current_actor,
            identifier,
        )

    current = authorized_inspection(request_id)

    config = approval_config(
        actor.pk,
        request_id,
    )

    with pharma_checkpoint_store(
        thread_id=config["configurable"]["thread_id"],
    ) as saver:

        graph = build_pharma_agent(
            anchor_inspector=authorized_inspection,
            checkpointer=saver,
            pause_for_approval=True,
        )

        snapshot = graph.get_state(config)

        if resume:

            if "wait_for_anchor_approval" not in snapshot.next:
                raise ValueError(
                    "No suspended approval workflow"
                )

            if snapshot.values.get(
                "anchor_request_id"
            ) != request_id:
                raise PermissionError(
                    "Stored request mismatch"
                )

            if current["requires_human_approval"]:
                raise PermissionError(
                    "Persisted human decision required"
                )

            result = graph.invoke(
                Command(resume="RECHECK_DATABASE"),
                config=config,
            )

        else:

            if snapshot.next:
                raise ValueError(
                    "Workflow already suspended; use resume"
                )

            if snapshot.values:
                raise ValueError(
                    "Workflow already initialized"
                )

            result = graph.invoke(
                {
                    "anchor_request_id": request_id,
                },
                config=config,
            )

        require_administrator(actor)

        final_snapshot = graph.get_state(config)

        result["workflow_suspended"] = bool(
            final_snapshot.next
        )

        result["action_executed"] = False

        return result
