READ_INTENTS = frozenset({
    "CHECK_STOCK",
    "CHECK_SHORTAGE",
    "VERIFY_BATCH",
    "CHECK_COLD_CHAIN",
})

ALLOWED_ROLES = frozenset({
    "NATIONAL_ADMIN",
    "PHARMACIST",
    "REGIONAL_AUDITOR",
    "AGENT_SERVICE",
})


def evaluate_policy(
    intent,
    status,
    *,
    role=None,
    scope_verified=False,
    synthetic=None,
    expired=None,
    critical_temperature=None,
):

    def decision(code, reason, consultation=False):

        return {
            "decision": code,
            "reason": reason,
            "consultation_allowed": consultation,
            "requires_human_review": (
                code == "HUMAN_REVIEW_REQUIRED"
            ),
            "execution_allowed": False,
            "action_executed": False,
        }

    if role not in ALLOWED_ROLES:

        return decision(
            "DENIED",
            "Unauthorized role",
        )

    if scope_verified is not True:

        return decision(
            "DENIED",
            "Access scope not verified",
        )

    if intent in ("UNKNOWN", "AMBIGUOUS"):

        return decision(
            "CLARIFICATION_REQUIRED",
            "Unclear pharmaceutical request",
        )

    if status == "CLARIFICATION_REQUIRED":

        return decision(
            "CLARIFICATION_REQUIRED",
            "Missing information",
        )

    if status in (
        "CONTEXT_ERROR",
        "ANALYSIS_ERROR",
    ):

        return decision(
            "BLOCKED",
            "Reliable analysis unavailable",
        )

    if status in (
        "NO_DATA",
        "COVERAGE_UNCONFIRMED",
    ):

        return decision(
            "INSUFFICIENT_EVIDENCE",
            "Insufficient reliable evidence",
        )

    if intent == "REQUEST_TRANSFER":

        if role not in ("NATIONAL_ADMIN", "PHARMACIST"):

            return decision(
                "DENIED",
                "Role cannot request transfers",
            )

        if synthetic is not False:

            return decision(
                "BLOCKED",
                "Synthetic data cannot authorize transfers",
            )

        if expired is not False:

            return decision(
                "BLOCKED",
                "Expired medicine",
            )

        if critical_temperature is not False:

            return decision(
                "BLOCKED",
                "Cold-chain verification required",
            )

        if status not in (
            "CONTEXT_READY",
            "PENDING_HUMAN_REVIEW",
        ):

            return decision(
                "BLOCKED",
                "Transfer evidence incomplete",
            )

        return decision(
            "HUMAN_REVIEW_REQUIRED",
            "Transfer requires authorized human approval",
        )

    if intent in READ_INTENTS:

        if status != "CONTEXT_READY":

            return decision(
                "BLOCKED",
                "Context not validated",
            )

        return decision(
            "READ_ONLY_ALLOWED",
            "Read-only pharmaceutical consultation",
            consultation=True,
        )

    return decision(
        "DENIED",
        "Unsupported operation",
    )
