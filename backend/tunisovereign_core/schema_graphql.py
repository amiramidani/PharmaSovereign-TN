from .permissions import scope_queryset
import strawberry
import strawberry_django
from asgiref.sync import sync_to_async
from strawberry import auto
from strawberry.dataloader import DataLoader
from strawberry.django.views import AsyncGraphQLView

from .models import (
    ColdChainReading,
    AnomalyAndForecastEvent,
    AgentLoopExecution,
    OnChainZKReceipt,
    StakeholderUser,
    MedicineBatch,
    PharmacyNode,
    CustodyTransfer,
)
from uuid import UUID
from django.http import JsonResponse
from rest_framework_simplejwt.authentication import JWTAuthentication


# ---- DataLoaders: one database query for many requests --------------------

async def load_readings(batch_ids):
    def fetch():
        rows = {i: [] for i in batch_ids}
        qs = ColdChainReading.objects.filter(batch_id__in=batch_ids).order_by("-timestamp")
        for r in qs:
            if len(rows[r.batch_id]) < 10:  # latest 10 per batch
                rows[r.batch_id].append(r)
        return [rows[i] for i in batch_ids]

    return await sync_to_async(fetch)()


async def load_batches(node_ids):
    def fetch():
        rows = {i: [] for i in node_ids}
        for b in MedicineBatch.objects.filter(current_node_id__in=node_ids):
            rows[b.current_node_id].append(b)
        return [rows[i] for i in node_ids]

    return await sync_to_async(fetch)()


async def load_transfers(batch_ids):
    def fetch():
        rows = {i: [] for i in batch_ids}

        qs = CustodyTransfer.objects.filter(
            batch_id__in=batch_ids
        ).order_by("timestamp", "pk")

        for transfer in qs:
            rows[transfer.batch_id].append(transfer)

        return [rows[i] for i in batch_ids]

    return await sync_to_async(fetch)()


# ---- GraphQL types ---------------------------------------------------------


async def load_anomalies(batch_ids):

    def fetch():

        from django.db.models import F, Window
        from django.db.models.functions import RowNumber

        rows = {i: [] for i in batch_ids}

        qs = (
            AnomalyAndForecastEvent.objects
            .filter(batch_id__in=batch_ids)
            .annotate(
                row_number=Window(
                    expression=RowNumber(),
                    partition_by=[F("batch_id")],
                    order_by=[
                        F("detected_at").desc(),
                        F("pk").desc(),
                    ],
                )
            )
            .filter(row_number__lte=10)
            .order_by("-detected_at", "-pk")
        )

        for event in qs:
            rows[event.batch_id].append(event)

        return [rows[i] for i in batch_ids]

    return await sync_to_async(fetch)()



async def load_agent_executions(event_ids):

    def fetch():

        rows = {i: [] for i in event_ids}

        qs = (
            AgentLoopExecution.objects
            .filter(anomaly_event_id__in=event_ids)
            .order_by("-created_at", "-pk")
        )

        for execution in qs:
            rows[execution.anomaly_event_id].append(execution)

        return [rows[i] for i in event_ids]

    return await sync_to_async(fetch)()


async def load_zk_receipts(execution_ids):

    def fetch():

        rows = {
            receipt.agent_execution_id: receipt
            for receipt in OnChainZKReceipt.objects.filter(
                agent_execution_id__in=execution_ids
            )
        }

        return [rows.get(i) for i in execution_ids]

    return await sync_to_async(fetch)()


def can_read_agent_audit(info):

    user = info.context["request"].user

    return user.is_authenticated and user.role in (
        StakeholderUser.Role.NATIONAL_ADMIN,
        StakeholderUser.Role.AGENT_SERVICE,
    )


@strawberry_django.type(OnChainZKReceipt)
class ZKReceiptType:

    id: auto
    zk_commitment_hash: auto
    tx_hash: auto
    block_number: auto
    network_name: auto
    is_verified_on_chain: auto


@strawberry_django.type(AgentLoopExecution)
class AgentExecutionType:

    id: auto
    thread_id: auto
    trigger_source: auto
    final_recommendation: auto
    confidence_score: auto
    created_at: auto

    @strawberry.field
    async def zk_receipt(
        self, info: strawberry.Info
    ) -> ZKReceiptType | None:

        if not can_read_agent_audit(info):
            return None

        return await info.context[
            "zk_receipts_loader"
        ].load(self.id)


@strawberry_django.type(AnomalyAndForecastEvent)
class AnomalyType:

    id: auto
    detected_at: auto
    anomaly_type: auto
    severity: auto
    isolation_forest_score: auto
    forecasted_deficit_24h: auto
    rolling_zscore: auto
    thermal_excursion: auto
    ml_anomaly: auto
    detection_method: auto
    forecast_excursion_risk: auto



    @strawberry.field
    async def agent_executions(
        self, info: strawberry.Info
    ) -> list[AgentExecutionType]:

        if not can_read_agent_audit(info):
            return []

        return await info.context[
            "agent_executions_loader"
        ].load(self.id)


@strawberry_django.type(ColdChainReading)
class ReadingType:
    timestamp: auto
    temperature_c: auto


@strawberry_django.type(CustodyTransfer)
class TransferType:
    id: auto
    timestamp: auto

    @strawberry.field(name="fromNodeId")
    def resolve_from_node_id(self) -> UUID:
        return self.from_node_id

    @strawberry.field(name="toNodeId")
    def resolve_to_node_id(self) -> UUID:
        return self.to_node_id


@strawberry_django.type(MedicineBatch)
class BatchType:
    id: auto
    gtin: auto
    lot_number: auto
    expiry_date: auto
    assigned_governorate: auto

    @strawberry.field
    async def latest_readings(self, info: strawberry.Info) -> list[ReadingType]:
        return await info.context["readings_loader"].load(self.id)


    @strawberry.field
    async def custody_lineage(
        self, info: strawberry.Info
    ) -> list[TransferType]:
        return await info.context[
            "transfers_loader"
        ].load(self.id)



    @strawberry.field
    async def anomalies(
        self, info: strawberry.Info
    ) -> list[AnomalyType]:

        return await info.context[
            "anomalies_loader"
        ].load(self.id)


@strawberry_django.type(PharmacyNode)
class NodeType:
    id: auto
    name: auto
    node_type: auto
    governorate: auto

    @strawberry.field
    async def batches(self, info: strawberry.Info) -> list[BatchType]:
        return await info.context["batches_loader"].load(self.id)


@strawberry.type
class Query:
    @strawberry.field
    async def pharmacy_nodes(self, info: strawberry.Info, governorate: str | None = None) -> list[NodeType]:
        def fetch():
            qs = scope_queryset(
                PharmacyNode.objects.all().order_by("name"),
                info.context["request"].user,
                "pk",
                "governorate",
            )
            if governorate:
                qs = qs.filter(governorate__iexact=governorate)
            return list(qs)

        return await sync_to_async(fetch)()


schema = strawberry.Schema(query=Query)


class PharmaGraphQLView(AsyncGraphQLView):
    async def dispatch(self, request, *args, **kwargs):
        def check_token():
            try:
                return JWTAuthentication().authenticate(request)
            except Exception:
                return None

        result = await sync_to_async(check_token)()
        if result is None:
            return JsonResponse(
                {"detail": "Authentication credentials were not provided or are invalid."},
                status=401,
            )
        request.user = result[0]
        return await super().dispatch(request, *args, **kwargs)

    async def get_context(self, request, response):
        # new loaders for every request, so nothing is cached between requests
        return {
            "request": request,
            "response": response,
            "readings_loader": DataLoader(load_fn=load_readings),
            "batches_loader": DataLoader(load_fn=load_batches),
            "transfers_loader": DataLoader(load_fn=load_transfers),
            "anomalies_loader": DataLoader(load_fn=load_anomalies),
            "agent_executions_loader": DataLoader(load_fn=load_agent_executions),
            "zk_receipts_loader": DataLoader(load_fn=load_zk_receipts),
        }
