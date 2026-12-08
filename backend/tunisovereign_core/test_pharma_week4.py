from unittest.mock import patch
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken
from .models import StakeholderUser, PharmacyNode, MedicineBatch, AnomalyAndForecastEvent, PharmaNotification
from datetime import date

@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class Week4Tests(TestCase):
    def setUp(self):
        self.admin = StakeholderUser.objects.create_user(username="w4_admin", role="NATIONAL_ADMIN")
        self.pharmacist = StakeholderUser.objects.create_user(username="w4_pharmacist", role="PHARMACIST")
        self.node = PharmacyNode.objects.create(name="w4 node", governorate="Tunis")
        self.batch = MedicineBatch.objects.create(current_node=self.node, gtin="00000009000018", lot_number="W4", expiry_date=date(2030,1,1), assigned_governorate="Tunis")
        self.event = AnomalyAndForecastEvent.objects.create(batch=self.batch, anomaly_type="GEOGRAPHIC_DIVERSION", severity="CRITICAL")
        self.client = APIClient()
    def login(self, user):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + str(AccessToken.for_user(user)))
    def test_stream_requires_jwt(self):
        self.assertEqual(self.client.get("/api/v1/stream/").status_code, 401)
    def test_callback_auth(self):
        self.assertEqual(self.client.post("/api/v1/internal/notification/", {"kind":"anomaly","id":self.event.pk}, format="json").status_code, 403)
    @patch.dict("os.environ", {"PHARMA_N8N_SECRET":"x"*40})
    def test_callback_delivery_idempotent(self):
        payload = {"kind":"anomaly","id":self.event.pk}
        for expected in [201, 200]:
            r = self.client.post("/api/v1/internal/notification/", payload, format="json", HTTP_X_PHARMA_WEBHOOK_KEY="x"*40)
            self.assertEqual(r.status_code, expected)
        self.assertEqual(PharmaNotification.objects.count(),1)
        self.assertIn("geographique", PharmaNotification.objects.get().message)
    def test_inbox_scope(self):
        self.login(self.pharmacist)
        self.assertEqual(self.client.get("/api/v1/notifications/").status_code,403)
        self.login(self.admin)
        self.assertEqual(self.client.get("/api/v1/notifications/").status_code,200)
    def test_receipt_scope(self):
        self.login(self.pharmacist)
        self.assertEqual(self.client.get("/api/v1/zk-receipts/1/verify/").status_code,403)
    def test_own_trace_empty(self):
        self.login(self.admin)
        self.assertEqual(self.client.get("/api/v1/my-agent-traces/").json(),[])

    @patch.dict("os.environ", {"PHARMA_VOICE_LOCAL_ENABLED":"0", "PHARMA_VOICE_GROQ_ENABLED":"0"})
    def test_voice_disabled_without_provider(self):
        self.login(self.admin)
        self.assertEqual(self.client.post("/api/v1/voice-transcription/", {"consent":"yes"}, format="multipart").status_code,503)
    def test_own_trace_excludes_other_users(self):
        from .models import AgentLoopExecution
        AgentLoopExecution.objects.create(thread_id="old", trigger_source="PHARMA_AGENT_REST", parsed_intent_json={"request_scope":{"user_id":str(self.pharmacist.pk)}}, confidence_score=0, final_recommendation="private")
        self.login(self.admin)
        self.assertEqual(self.client.get("/api/v1/my-agent-traces/").json(), [])


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class Week4StreamLifecycleTests(TransactionTestCase):
    def test_stream_ready(self):
        admin = StakeholderUser.objects.create_user(
            username="w4_stream_admin", role="NATIONAL_ADMIN"
        )
        client = APIClient()
        client.credentials(
            HTTP_AUTHORIZATION="Bearer " + str(AccessToken.for_user(admin))
        )
        response = client.get("/api/v1/stream/")
        self.assertEqual(response.status_code, 200)
        try:
            self.assertIn(b"event: ready", next(iter(response.streaming_content)))
        finally:
            response.close()
        self.assertTrue(
            StakeholderUser.objects.filter(pk=admin.pk).exists()
        )
