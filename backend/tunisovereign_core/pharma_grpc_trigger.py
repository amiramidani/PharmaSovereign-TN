"""Read-only agent dispatch for authenticated, committed gRPC events."""
import os
from django.db import transaction
from agent.pharma_access import resolve_access
from agent.pharma_agent import build_pharma_agent
from agent.pharma_context import PharmaContextService
from agent.pharma_mcp_client import PharmaMCPClient
from agent.pharma_policy import evaluate_policy
from .models import (
    AgentLoopExecution, AnomalyAndForecastEvent,
    MedicineBatch, StakeholderUser,
)


class EventIntent:
    def __init__(self, batch):
        self.batch = batch

    def parse(self, text):
        return {
            "intent": "CHECK_COLD_CHAIN",
            "governorates": [self.batch.current_node.governorate],
            "gtin": self.batch.gtin,
            "lot_number": self.batch.lot_number,
            "quantity": None,
            "requires_clarification": False,
            "requires_human_review": False,
            "provider": "structured_grpc_event",
            "model": None,
            "action_executed": False,
        }


class EventContext:
    def __init__(self, batch, evidence):
        self.batch = batch
        self.evidence = evidence
        self.service = PharmaContextService(
            client=PharmaMCPClient(
                allowed_node_ids=[batch.current_node_id],
                timeout_seconds=10,
            ),
            synthetic=False,
        )

    def retrieve(self, parsed):
        if (parsed.get("intent") != "CHECK_COLD_CHAIN"
                or parsed.get("gtin") != self.batch.gtin
                or parsed.get("lot_number") != self.batch.lot_number):
            raise PermissionError("Unexpected event intent")
        result = self.service.retrieve(parsed)
        if result["status"] == "CONTEXT_READY":
            data = result["data"]
            batch_data = data["batch"]
            if (str(batch_data["batch_id"]) != str(self.batch.pk)
                    or batch_data["gtin"] != self.batch.gtin
                    or batch_data["lot_number"] != self.batch.lot_number
                    or batch_data["governorate"].casefold()
                       != self.batch.current_node.governorate.casefold()):
                raise PermissionError("Unexpected MCP batch")
            # Preserve the exact event which triggered this audit, even
            # if it is no longer in the latest historical MCP alerts.
            alerts = data["cold_chain"]["alerts"]
            if not isinstance(alerts, list):
                raise ValueError("Invalid MCP alerts")
            data["cold_chain"]["alerts"] = [self.evidence] + alerts
        return result


@transaction.atomic
def dispatch_grpc_anomaly(event_id):
    username = os.environ.get("PHARMA_GRPC_AGENT_USERNAME", "").strip()
    if not username:
        raise PermissionError("gRPC service identity not configured")
    actor = StakeholderUser.objects.get(
        username=username, is_active=True,
        role=StakeholderUser.Role.AGENT_SERVICE,
        is_superuser=False, is_staff=False,
    )
    access = resolve_access(actor)
    # Serialize dispatches for the same event; never mutate telemetry.
    event = AnomalyAndForecastEvent.objects.select_for_update().get(pk=event_id)
    if (event.anomaly_type not in ("THERMAL_EXCURSION", "COLD_CHAIN_ANOMALY")
            or event.source_reading_id is None):
        raise ValueError("Not a detected telemetry anomaly")
    batch = MedicineBatch.objects.select_related("current_node").get(pk=event.batch_id)
    if not access.allows_node(batch.current_node_id):
        raise PermissionError("Unauthorized batch")
    reading = event.source_reading
    if reading.batch_id != batch.pk:
        raise ValueError("Inconsistent anomaly reading")
    existing = AgentLoopExecution.objects.filter(
        anomaly_event=event, trigger_source="GRPC_ANOMALY",
    ).order_by("pk").first()
    if existing is not None:
        return existing.thread_id

    evidence = {
        "event_id": event.pk,
        "reading_id": reading.pk,
        "timestamp": reading.timestamp.isoformat(),
        "temperature_c": float(reading.temperature_c),
        "anomaly_type": event.anomaly_type,
        "severity": event.severity,
        "thermal_excursion": event.thermal_excursion,
        "ml_anomaly": event.ml_anomaly,
        "detection_method": event.detection_method,
    }
    request = f"gRPC cold-chain event {event.pk}: {batch.gtin}|{batch.lot_number}"
    graph = build_pharma_agent(
        llm=EventIntent(batch), context_service=EventContext(batch, evidence),
    )
    result = graph.invoke({"request": request})
    if result.get("action_executed") is not False:
        raise RuntimeError("Unexpected agent action")
    if (resolve_access(actor) != access
            or not MedicineBatch.objects.filter(
                pk=batch.pk, current_node_id=batch.current_node_id,
            ).exists()):
        raise PermissionError("Access or custody changed")
    policy = evaluate_policy(
        "CHECK_COLD_CHAIN", result.get("status", "CONTEXT_ERROR"),
        role=access.role, scope_verified=True, synthetic=False,
    )
    if policy.get("execution_allowed") is not False:
        raise RuntimeError("Unexpected policy decision")
    parsed = dict(result.get("parsed_intent") or {})
    parsed.update({
        "processing_status": result.get("status", "CONTEXT_ERROR"),
        "synthetic": False,
        "action_executed": False,
        "execution_allowed": False,
        "trigger_event": evidence,
        "policy": policy,
        "trace": result.get("trace", []),
        "request_scope": {"user_id": str(actor.pk), "role": actor.role,
                          "pharmacy_node_id": str(batch.current_node_id),
                          "governorate": batch.current_node.governorate},
    })
    recommendation = str(result.get("recommendation") or "")
    if not policy["consultation_allowed"]:
        recommendation = "Anomalie enregistree. Verification humaine requise; analyse non validee."
    execution = AgentLoopExecution.objects.create(
        anomaly_event=event,
        thread_id=f"grpc-anomaly-{event.pk}",
        trigger_source="GRPC_ANOMALY",
        darja_transcript="",
        parsed_intent_json=parsed,
        mcp_tools_invoked=result.get("mcp_tools_invoked") or [],
        skills_executed=result.get("skills_executed") or [],
        final_recommendation=recommendation,
        confidence_score=0.0,
    )
    return execution.thread_id
