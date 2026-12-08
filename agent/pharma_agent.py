from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt

from agent.pharma_llm import PharmaLLM
from agent.pharma_recommendation import generate_recommendation


class PharmaAgentState(TypedDict, total=False):

    request: str
    parsed_intent: dict
    status: str
    recommendation: str
    action_executed: bool
    requires_human_review: bool
    trace: list[str]
    context: dict
    mcp_tools_invoked: list[str]
    analysis: dict
    context_attempts: int
    retryable_context_error: bool
    rebalancing: dict
    rebalancing_status: str
    anchor_request_id: int
    anchor_inspection: dict
    anchor_route: str


def build_pharma_agent(
    llm=None,
    checkpointer=None,
    context_service=None,
    rebalancing_service=None,
    safety_service=None,
    anchor_inspector=None,
    pause_for_approval=False,
):

    llm = llm if llm is not None else PharmaLLM()

    def intake(state):

        parsed = llm.parse(state["request"])

        return {
            "parsed_intent": parsed,
            "status": "PARSED",
            "recommendation": "",
            "action_executed": False,
            "requires_human_review": False,
            "trace": ["INTAKE"],
            "context": {},
            "mcp_tools_invoked": [],
            "analysis": {},
            "rebalancing": {},
            "rebalancing_status": "NOT_REQUESTED",
            "context_attempts": 0,
            "retryable_context_error": False,
        }

    def validate(state):

        parsed = state["parsed_intent"]

        intent = parsed["intent"]

        clarification = (
            parsed.get("requires_clarification", True)
            or intent in ("UNKNOWN", "AMBIGUOUS")
        )

        return {
            "status": (
                "CLARIFICATION_REQUIRED"
                if clarification
                else "VALIDATED"
            ),
            "requires_human_review": (
                intent == "REQUEST_TRANSFER"
            ),
            "trace": state["trace"] + ["VALIDATION"],
        }

    def route(state):

        if state["status"] == "CLARIFICATION_REQUIRED":
            return "clarification"

        if state["requires_human_review"]:
            return "human_review"

        return "ready"

    def clarification(state):

        return {
            "status": "CLARIFICATION_REQUIRED",
            "recommendation": (
                "Veuillez preciser les informations "
                "necessaires a votre demande."
            ),
            "action_executed": False,
            "trace": state["trace"] + ["CLARIFICATION"],
        }

    def human_review(state):

        return {
            "status": "PENDING_HUMAN_REVIEW",
            "recommendation": (
                "Demande de transfert en attente "
                "de verification et autorisation."
            ),
            "action_executed": False,
            "trace": state["trace"] + ["HUMAN_REVIEW"],
        }

    def ready(state):

        return {
            "status": "READY_FOR_CONTEXT",
            "recommendation": (
                "Intention identifiee. "
                "Consultation MCP et verification ML requises."
            ),
            "action_executed": False,
            "trace": state["trace"] + ["READY"],
        }

    def retrieve_context(state):

        attempts = state.get("context_attempts", 0) + 1

        try:
            context = context_service.retrieve(
                state["parsed_intent"]
            )

        except Exception as exc:
            return {
                "context_attempts": attempts,
                "retryable_context_error": isinstance(
                    exc,
                    (TimeoutError, ConnectionError),
                ),
                "status": "CONTEXT_ERROR",
                "context": {},
                "recommendation": (
                    "Consultation indisponible. "
                    "Aucune conclusion ne peut etre tiree."
                ),
                "action_executed": False,
                "trace": state["trace"] + ["MCP_ERROR"],
            }

        status = context["status"]

        messages = {
            "CONTEXT_READY":
                "Donnees disponibles pour analyse.",
            "NO_DATA":
                "Aucune donnee disponible pour cette demande.",
            "COVERAGE_UNCONFIRMED":
                "Couverture insuffisante pour conclure.",
            "CLARIFICATION_REQUIRED":
                context["message"],
            "PENDING_HUMAN_REVIEW":
                "Autorisation humaine necessaire.",
        }

        recommendation = messages.get(
            status,
            "Verification supplementaire necessaire.",
        )

        if context["synthetic"]:
            recommendation = (
                "[DEMONSTRATION SYNTHETIQUE] "
                + recommendation
            )

        return {
            "context_attempts": attempts,
            "retryable_context_error": False,
            "context": context,
            "status": status,
            "recommendation": recommendation,
            "mcp_tools_invoked": context["tools"],
            "action_executed": False,
            "trace": state["trace"] + ["MCP_CONTEXT"],
        }

    def analyze_context(state):

        if state["status"] == "CONTEXT_ERROR":

            return {
                "analysis": {},
                "requires_human_review": True,
                "action_executed": False,
            }

        try:

            analysis = generate_recommendation(
                state["parsed_intent"]["intent"],
                state["context"],
            )

        except (ValueError, TypeError, KeyError, OverflowError):

            return {
                "status": "ANALYSIS_ERROR",
                "analysis": {},
                "recommendation":
                    "Donnees incompletes ou invalides.",
                "requires_human_review": True,
                "action_executed": False,
                "trace":
                    state["trace"] + ["ANALYSIS_ERROR"],
            }

        return {
            "analysis": analysis,
            "recommendation":
                analysis["recommendation"],
            "requires_human_review":
                analysis["requires_human_review"],
            "action_executed": False,
            "trace":
                state["trace"] + ["ML_RECOMMENDATION"],
        }

    def route_after_context(state):

        if (
            state.get("status") == "CONTEXT_ERROR"
            and state.get("retryable_context_error") is True
            and state.get("context_attempts", 0) < 2
        ):
            return "retry"

        return "analyze"

    def retry_context(state):

        return {
            "trace": state["trace"] + ["MCP_RETRY"],
            "action_executed": False,
        }


    def route_after_analysis(state):

        if (state.get("status") == "ANALYSIS_ERROR"
                and state.get("context_attempts", 0) < 2):
            return "recheck_evidence"

        if (
            rebalancing_service is not None
            and safety_service is not None
            and state.get("status") == "CONTEXT_READY"
            and state.get("parsed_intent", {}).get("intent")
                == "CHECK_SHORTAGE"
            and state.get("context", {}).get("synthetic")
                is True
            and state.get("context", {}).get(
                "data", {}
            ).get("shortages")
        ):

            return "rebalancing"

        return "end"

    def recheck_evidence(state):
        # Discard invalid evidence and retrieve it again, without changing
        # the authenticated intent, scope or execution permissions.
        return {
            "context": {},
            "analysis": {},
            "mcp_tools_invoked": [],
            "action_executed": False,
            "requires_human_review": True,
            "trace": state["trace"] + ["BUSINESS_EVIDENCE_RECHECK"],
        }

    def rebalancing(state):

        try:

            plan = rebalancing_service(state)

            return {
                "rebalancing": plan or {},
                "rebalancing_status": (
                    "PLAN_CREATED"
                    if plan
                    else "NO_ELIGIBLE_PLAN"
                ),
                "action_executed": False,
                "requires_human_review": True,
                "trace":
                    state["trace"] + ["REBALANCING"],
            }

        except Exception:

            return {
                "rebalancing": {},
                "rebalancing_status": "BLOCKED",
                "action_executed": False,
                "requires_human_review": True,
                "trace":
                    state["trace"] + ["REBALANCING_ERROR"],
            }

    def route_after_rebalancing(state):

        if state.get("rebalancing_status") == "PLAN_CREATED":
            return "safety"

        return "end"

    def pharmaceutical_safety(state):

        try:

            plan = safety_service(
                state["rebalancing"]
            )

            if (
                plan.get("execution_allowed") is not False
                or plan.get("action_executed") is not False
                or plan.get("eligible_quantity_for_execution") != 0
            ):
                raise ValueError("Unsafe plan")

            return {
                "rebalancing": plan,
                "rebalancing_status":
                    "PENDING_HUMAN_REVIEW",
                "action_executed": False,
                "requires_human_review": True,
                "trace": state["trace"] + [
                    "PHARMACEUTICAL_SAFETY",
                    "REBALANCING_HUMAN_REVIEW",
                ],
            }

        except Exception:

            return {
                "rebalancing": {},
                "rebalancing_status": "BLOCKED",
                "requires_human_review": True,
                "action_executed": False,
                "trace": state["trace"] + [
                    "PHARMACEUTICAL_SAFETY_ERROR"
                ],
            }

    def inspect_anchor(state):

        result = anchor_inspector(
            state["anchor_request_id"]
        )

        return {
            "anchor_inspection": result,
            "status": result["status"],
            "action_executed": False,
            "requires_human_review": (
                result["requires_human_approval"]
            ),
            "trace": ["ANCHOR_INSPECTION"],
        }

    def wait_for_anchor_approval(state):

        if state["anchor_inspection"]["requires_human_approval"]:

            acknowledgement = interrupt({
                "type": "HUMAN_APPROVAL_REQUIRED",
                "request_id": state["anchor_request_id"],
            })

            if acknowledgement != "RECHECK_DATABASE":
                raise ValueError("Invalid resume acknowledgement")

        result = anchor_inspector(
            state["anchor_request_id"]
        )

        if result["requires_human_approval"]:
            raise PermissionError(
                "Persisted human decision required"
            )

        return {
            "anchor_inspection": result,
            "status": result["status"],
            "requires_human_review": False,
            "action_executed": False,
            "trace": state["trace"] + [
                "HUMAN_DECISION_RECHECKED"
            ],
        }

    def route_anchor(state):

        result = state["anchor_inspection"]

        if result["requires_human_approval"]:
            return "awaiting_approval"

        if result["requires_reconciliation"]:
            return "reconciliation_required"

        if result["anchor_candidate"]:
            return "anchor_candidate"

        if result["status"] == "ANCHORED":
            return "already_anchored"

        return "blocked"

    def anchor_decision(state):

        decision = route_anchor(state)

        return {
            "anchor_route": decision,
            "action_executed": False,
            "trace": state["trace"] + [
                "ANCHOR_ROUTE_" + decision.upper()
            ],
        }

    def entry_route(state):

        if "anchor_request_id" in state:
            return "anchor_inspection"

        return "intake"

    graph = StateGraph(PharmaAgentState)

    graph.add_node("intake", intake)
    graph.add_node("validate", validate)
    graph.add_node("clarification", clarification)
    graph.add_node("human_review", human_review)
    graph.add_node("ready", ready)

    if anchor_inspector is not None:

        graph.add_node(
            "anchor_inspection",
            inspect_anchor,
        )

        graph.add_node(
            "anchor_decision",
            anchor_decision,
        )

        graph.add_conditional_edges(
            START,
            entry_route,
            {
                "intake": "intake",
                "anchor_inspection": "anchor_inspection",
            },
        )

        if pause_for_approval:

            if checkpointer is None:
                raise ValueError(
                    "Persistent checkpointer required"
                )

            graph.add_node(
                "wait_for_anchor_approval",
                wait_for_anchor_approval,
            )

            graph.add_edge(
                "anchor_inspection",
                "wait_for_anchor_approval",
            )

            graph.add_edge(
                "wait_for_anchor_approval",
                "anchor_decision",
            )

        else:

            graph.add_edge(
                "anchor_inspection",
                "anchor_decision",
            )

        graph.add_edge(
            "anchor_decision",
            END,
        )

    else:

        graph.add_edge(START, "intake")
    graph.add_edge("intake", "validate")

    graph.add_conditional_edges(
        "validate",
        route,
        {
            "clarification": "clarification",
            "human_review": "human_review",
            "ready": "ready",
        },
    )

    graph.add_edge("clarification", END)
    graph.add_edge("human_review", END)
    if context_service is not None:

        graph.add_node(
            "retrieve_context",
            retrieve_context,
        )

        graph.add_edge(
            "ready",
            "retrieve_context",
        )

        graph.add_node(
            "analyze_context",
            analyze_context,
        )

        graph.add_node(
            "retry_context",
            retry_context,
        )

        graph.add_conditional_edges(
            "retrieve_context",
            route_after_context,
            {
                "retry": "retry_context",
                "analyze": "analyze_context",
            },
        )

        graph.add_edge(
            "retry_context",
            "retrieve_context",
        )
        graph.add_node("recheck_evidence", recheck_evidence)
        graph.add_edge("recheck_evidence", "retrieve_context")

        if (
            rebalancing_service is not None
            and safety_service is not None
        ):

            graph.add_node(
                "rebalancing",
                rebalancing,
            )

            graph.add_node(
                "pharmaceutical_safety",
                pharmaceutical_safety,
            )

            graph.add_conditional_edges(
                "analyze_context",
                route_after_analysis,
                {
                    "rebalancing": "rebalancing",
                    "recheck_evidence": "recheck_evidence",
                    "end": END,
                },
            )

            graph.add_conditional_edges(
                "rebalancing",
                route_after_rebalancing,
                {
                    "safety": "pharmaceutical_safety",
                    "end": END,
                },
            )

            graph.add_edge(
                "pharmaceutical_safety",
                END,
            )

        else:

            graph.add_conditional_edges(
                "analyze_context", route_after_analysis,
                {"recheck_evidence": "recheck_evidence", "end": END},
            )

    else:
        graph.add_edge("ready", END)

    return graph.compile(checkpointer=checkpointer)
