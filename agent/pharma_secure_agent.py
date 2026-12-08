from agent.pharma_access import (
    resolve_access,
    resolve_scoped_batch,
)

from agent.pharma_agent import build_pharma_agent
from agent.pharma_rebalancing_service import run_rebalancing
from agent.pharma_safety import enrich_rebalancing_plan
from agent.pharma_context import PharmaContextService
from agent.pharma_mcp_client import PharmaMCPClient
from agent.pharma_policy import evaluate_policy, READ_INTENTS


class AuthorizedContext:

    def __init__(
        self,
        user,
        *,
        synthetic=False,
        as_of=None,
    ):

        self.user = user
        self.synthetic = synthetic
        self.as_of = as_of

    def retrieve(self, parsed):

        access = resolve_access(self.user)

        parsed = dict(parsed)

        intent = parsed.get("intent", "UNKNOWN")
        regions = parsed.get("governorates", [])

        if not access.allows_regions(regions):

            return self.reject()

        if intent == "REQUEST_TRANSFER":

            return {
                "status": "PENDING_HUMAN_REVIEW"
                if access.allows_transfer_request()
                and not self.synthetic
                else "DENIED",
                "data": {},
                "tools": [],
                "synthetic": self.synthetic,
                "as_of": self.as_of,
                "message": "Aucun transfert execute.",
                "action_executed": False,
            }

        if intent not in READ_INTENTS:

            return self.reject()

        if intent in (
            "VERIFY_BATCH",
            "CHECK_COLD_CHAIN",
        ):

            batch = resolve_scoped_batch(
                access,
                gtin=parsed.get("gtin"),
                lot=parsed.get("lot_number"),
            )

            if batch is None:

                return {
                    "status": "CLARIFICATION_REQUIRED",
                    "data": {},
                    "tools": [],
                    "synthetic": self.synthetic,
                    "as_of": self.as_of,
                    "message":
                        "Lot non identifiable dans le perimetre autorise.",
                    "action_executed": False,
                }

            parsed["gtin"] = batch["gtin"]
            parsed["lot_number"] = batch["lot_number"]

        client = PharmaMCPClient(
            allowed_node_ids=access.node_ids
        )

        service = PharmaContextService(
            client=client,
            synthetic=self.synthetic,
            as_of=self.as_of,
        )

        return service.retrieve(parsed)

    def reject(self):

        return {
            "status": "DENIED",
            "data": {},
            "tools": [],
            "synthetic": self.synthetic,
            "as_of": self.as_of,
            "message": "Consultation non autorisee.",
            "action_executed": False,
        }


def run_secure_agent(
    user,
    request,
    *,
    llm=None,
    synthetic=False,
    as_of=None,
    enable_rebalancing=False,
    execution_id=None,
):

    import os

    if llm is None and os.getenv("PHARMA_DARJA_HYBRID") == "1":
        if os.getenv('PHARMA_DARJA_MODEL', 'V1').strip().upper() == 'V4':
            from agent.pharma_darja_v4 import V4PharmaLLM
            llm = V4PharmaLLM()
        else:
            from agent.pharma_darja_hybrid import HybridPharmaLLM
            llm = HybridPharmaLLM()

    access = resolve_access(user)

    service = AuthorizedContext(
        user,
        synthetic=synthetic,
        as_of=as_of,
    )

    if enable_rebalancing:

        if (
            access.role != "NATIONAL_ADMIN"
            or synthetic is not True
            or not as_of
        ):
            raise PermissionError(
                "Rebalancing requires national administrator "
                "and explicit simulation mode"
            )

    def plan_rebalancing(state):

        current = resolve_access(user)

        if current != access:
            raise PermissionError("Access changed")

        if not current.allows_regions(
            state["parsed_intent"].get(
                "governorates", []
            )
        ):
            raise PermissionError("Unauthorized region")

        context = state["context"]

        if context.get("synthetic") is not True:
            raise ValueError("Synthetic evidence required")

        policy = evaluate_policy(
            "CHECK_SHORTAGE",
            state["status"],
            role=current.role,
            scope_verified=True,
            synthetic=True,
        )

        if not policy["consultation_allowed"]:
            raise PermissionError("Policy rejected")

        shortages = context["data"]["shortages"]

        candidates = sorted(
            shortages,
            key=lambda row: float(
                row["forecasted_deficit_24h"]
            ),
            reverse=True,
        )

        for row in candidates[:5]:

            if row.get("is_synthetic") is not True:
                raise ValueError("Mixed data")

            if not current.allows_node(
                row["pharmacy_node_id"]
            ):
                raise PermissionError(
                    "Unauthorized recipient"
                )

            if not current.allows_regions(
                [row["governorate"]]
            ):
                raise PermissionError(
                    "Unauthorized region"
                )

            requested_regions = {
                value.strip().casefold()
                for value in state["parsed_intent"].get(
                    "governorates", []
                )
            }

            if (
                requested_regions
                and row["governorate"].strip().casefold()
                    not in requested_regions
            ):
                continue

            plan = run_rebalancing(
                user,
                row["gtin"],
                row["pharmacy_node_id"],
                as_of,
                synthetic=True,
            )

            if plan["proposed_quantity"] > 0:

                return plan

        return None

    def review_rebalancing(plan):

        current = resolve_access(user)

        if current != access:
            raise PermissionError("Access changed")

        return enrich_rebalancing_plan(
            plan,
            current,
        )

    def invoke_graph(checkpointer=None, config=None):
        graph = build_pharma_agent(
            **({"checkpointer": checkpointer} if checkpointer is not None else {}),
            llm=llm,
            context_service=service,
            rebalancing_service=(
                plan_rebalancing
                if enable_rebalancing
                else None
            ),
            safety_service=(
                review_rebalancing
                if enable_rebalancing
                else None
            ),
        )

        return graph.invoke({"request": request}, config=config) if config else graph.invoke({"request": request})

    if execution_id is None:
        result = invoke_graph()
    else:
        from agent.pharma_checkpoint import execution_thread_id, pharma_checkpoint_store
        thread_id = execution_thread_id(user.pk, execution_id)
        config = {"configurable": {"thread_id": thread_id}}
        with pharma_checkpoint_store(thread_id=thread_id) as saver:
            if saver.get_tuple(config) is not None:
                raise ValueError("Execution thread already exists")
            result = invoke_graph(saver, config)
        result["checkpoint_persisted"] = True

    current_access = resolve_access(user)

    if current_access != access:

        raise PermissionError(
            "Access permissions changed"
        )

    intent = (
        result.get("parsed_intent") or {}
    ).get("intent", "UNKNOWN")

    policy = evaluate_policy(
        intent,
        result.get("status", "CONTEXT_ERROR"),
        role=current_access.role,
        scope_verified=True,
        synthetic=synthetic,
    )

    result["policy"] = policy
    result["action_executed"] = False

    if not policy["consultation_allowed"]:

        result["context"] = {}
        result["analysis"] = {}
        result["mcp_tools_invoked"] = []
        result["rebalancing"] = {}

    if result.get("status") == "DENIED":

        result["recommendation"] = (
            "Consultation non autorisee."
        )

    return result


def run_secure_anchor_review(
    user,
    request_id,
    *,
    checkpointer=None,
):
    """Review a persisted anchor request without executing it."""

    from agent.pharma_anchor_guard import inspect_anchor_request

    from tunisovereign_core.pharma_anchor_service import (
        require_administrator,
    )

    actor = require_administrator(user)

    if type(request_id) is not int or request_id <= 0:
        raise ValueError("Invalid anchor request identifier")

    def authorized_inspection(identifier):

        current_actor = require_administrator(actor)

        return inspect_anchor_request(
            current_actor,
            identifier,
        )

    graph = build_pharma_agent(
        anchor_inspector=authorized_inspection,
        checkpointer=checkpointer,
    )

    graph_input = {
        "anchor_request_id": request_id,
    }

    if checkpointer is None:

        result = graph.invoke(graph_input)

    else:

        from agent.pharma_checkpoint import anchor_thread_id

        config = {
            "configurable": {
                "thread_id": anchor_thread_id(
                    actor.pk,
                    request_id,
                ),
            },
        }

        result = graph.invoke(
            graph_input,
            config=config,
        )

    require_administrator(actor)

    result["action_executed"] = False

    return result


def decide_secure_anchor_request(user, request_id, decision):
    """Persist an explicit human decision and review the graph."""

    from django.db import transaction

    from tunisovereign_core.pharma_anchor_service import (
        require_administrator,
        approve_anchor_request,
        reject_anchor_request,
    )

    actor = require_administrator(user)

    if type(request_id) is not int or request_id <= 0:
        raise ValueError("Invalid anchor request identifier")

    if decision not in ("APPROVE", "REJECT"):
        raise ValueError("Explicit human decision required")

    with transaction.atomic():

        if decision == "APPROVE":
            request = approve_anchor_request(
                actor,
                request_id,
            )

        else:
            request = reject_anchor_request(
                actor,
                request_id,
            )

        result = run_secure_anchor_review(
            actor,
            request.pk,
        )

        if result.get("action_executed") is not False:
            raise RuntimeError(
                "Unexpected blockchain execution"
            )

        result["human_decision"] = decision

        return result


def run_persistent_anchor_review(user, request_id):
    """Review an anchor request with persistent graph checkpoints."""

    from agent.pharma_checkpoint import (
        pharma_checkpoint_store,
    )

    from tunisovereign_core.pharma_anchor_service import (
        require_administrator,
    )

    actor = require_administrator(user)

    if type(request_id) is not int or request_id <= 0:
        raise ValueError("Invalid anchor request identifier")

    with pharma_checkpoint_store() as saver:

        return run_secure_anchor_review(
            actor,
            request_id,
            checkpointer=saver,
        )
