from tunisovereign_core.pharma_darja_api import DarjaIntentView
from django.contrib import admin
from django.urls import include, path
from django.views.decorators.csrf import csrf_exempt
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from tunisovereign_core.api_rest import (
    AnomalyEventViewSet,
    ZKReceiptViewSet,
    ColdChainReadingViewSet,
    CustodyTransferViewSet,
    MedicineBatchViewSet,
    PharmacyNodeViewSet,
)
from tunisovereign_core.auth_api import LoginView, RegisterView
from tunisovereign_core.schema_graphql import PharmaGraphQLView, schema

from tunisovereign_core.pharma_anchor_api import (
    PharmaAnchorRequestViewSet,
)

router = DefaultRouter()

router.register("pharmacy-nodes", PharmacyNodeViewSet)
router.register("batches", MedicineBatchViewSet)
router.register("custody-transfers", CustodyTransferViewSet)
router.register("readings", ColdChainReadingViewSet)
router.register("anomalies", AnomalyEventViewSet)
router.register("zk-receipts", ZKReceiptViewSet)

router.register(
    "anchor-requests",
    PharmaAnchorRequestViewSet,
    basename="pharma-anchor-request",
)


from tunisovereign_core.pharma_agent_api import PharmaAgentView

from tunisovereign_core.pharma_transfer_proposal import ProposalView, ProposalDecisionView

from tunisovereign_core.pharma_stream import stream_view

from tunisovereign_core.pharma_week4_api import (ReceiptVerificationView, OwnTraceView, NotificationInboxView, NotificationCallbackView, VoiceTranscriptionView)

urlpatterns = [
    path("api/v1/zk-receipts/<int:pk>/verify/", ReceiptVerificationView.as_view()),
    path("api/v1/my-agent-traces/", OwnTraceView.as_view()),
    path("api/v1/notifications/", NotificationInboxView.as_view()),
    path("api/v1/internal/notification/", NotificationCallbackView.as_view()),
    path("api/v1/voice-transcription/", VoiceTranscriptionView.as_view()),
    path("api/v1/stream/", stream_view),
    path("api/v1/pharma-agent/", PharmaAgentView.as_view()),
    path("api/v1/transfer-proposals/", ProposalView.as_view()),
    path("api/v1/transfer-proposals/<int:execution_id>/decision/", ProposalDecisionView.as_view()),
    path("api/v1/darja-intent/", DarjaIntentView.as_view()),
    path("admin/", admin.site.urls),
    path("api/auth/register/", RegisterView.as_view()),
    path("api/auth/login/", LoginView.as_view()),
    path("api/auth/refresh/", TokenRefreshView.as_view()),
    path("api/v1/", include(router.urls)),
    path("graphql/", csrf_exempt(PharmaGraphQLView.as_view(schema=schema))),
]