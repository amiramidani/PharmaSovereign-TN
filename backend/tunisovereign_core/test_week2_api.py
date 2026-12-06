"""
PharmaSovereign-TN
Functional REST, GraphQL and security tests.
"""

from datetime import timedelta
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    StakeholderUser,
    PharmacyNode,
    MedicineBatch,
    ColdChainReading,
    CustodyTransfer,
)

from .api_rest import valid_gtin14


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class PharmaAPITests(TransactionTestCase):

    def setUp(self):

        self.node_a = PharmacyNode.objects.create(
            name="Test Tunis Pharmacy",
            governorate="Tunis",
            node_type="HOSPITAL_PHARMACY",
        )

        self.node_b = PharmacyNode.objects.create(
            name="Test Sfax Pharmacy",
            governorate="Sfax",
            node_type="HOSPITAL_PHARMACY",
        )

        self.admin = StakeholderUser.objects.create_user(
            username="week2_test_admin",
            password="TemporaryTestPassword123!",
            role="NATIONAL_ADMIN",
            governorate="Tunis",
        )

        self.pharmacist = StakeholderUser.objects.create_user(
            username="week2_test_pharmacist",
            password="TemporaryTestPassword123!",
            role="PHARMACIST",
            pharmacy_node=self.node_a,
            governorate="Tunis",
        )

        self.auditor = StakeholderUser.objects.create_user(
            username="week2_test_auditor",
            password="TemporaryTestPassword123!",
            role="REGIONAL_AUDITOR",
            governorate="Tunis",
        )

        self.gtin = "00000090000010"

        assert valid_gtin14(self.gtin)

        self.batch_a = MedicineBatch.objects.create(
            current_node=self.node_a,
            gtin=self.gtin,
            lot_number="TEST-LOT-A",
            expiry_date=timezone.localdate() + timedelta(days=365),
            assigned_governorate="Tunis",
        )

        self.batch_b = MedicineBatch.objects.create(
            current_node=self.node_b,
            gtin=self.gtin,
            lot_number="TEST-LOT-B",
            expiry_date=timezone.localdate() + timedelta(days=365),
            assigned_governorate="Sfax",
        )

        ColdChainReading.objects.create(
            batch=self.batch_a,
            timestamp=timezone.now(),
            temperature_c=5.0,
        )

        ColdChainReading.objects.create(
            batch=self.batch_b,
            timestamp=timezone.now(),
            temperature_c=9.0,
        )

    def client_for(self, user):

        client = APIClient()

        token = RefreshToken.for_user(user).access_token

        client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

        return client

    def rows(self, response):

        self.assertEqual(
            response.status_code,
            200,
            response.content[:1000],
        )

        data = response.json()

        if isinstance(data, dict):
            return data["results"]

        return data

    def graphql(self, client, query):

        response = client.post(
            "/graphql/",
            {"query": query},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.content[:1000],
        )

        body = response.json()

        self.assertFalse(body.get("errors"), body)

        return body["data"]

    def test_01_anonymous_access(self):

        client = APIClient()

        for endpoint in (
            "/api/v1/pharmacy-nodes/",
            "/api/v1/batches/",
            "/api/v1/readings/",
            "/api/v1/custody-transfers/",
            "/api/v1/batches/scan/",
        ):

            response = client.get(endpoint)

            self.assertIn(
                response.status_code,
                (401, 403),
                endpoint,
            )

        response = client.post(
            "/graphql/",
            {"query": "{ pharmacyNodes { id } }"},
            format="json",
        )

        self.assertEqual(response.status_code, 401)

        print("[PASS] Anonymous REST and GraphQL access rejected")

    def test_02_invalid_jwt(self):

        client = APIClient()

        client.credentials(
            HTTP_AUTHORIZATION="Bearer invalid.token.value"
        )

        response = client.get("/api/v1/batches/")

        self.assertIn(response.status_code, (401, 403))

        response = client.post(
            "/graphql/",
            {"query": "{ pharmacyNodes { id } }"},
            format="json",
        )

        self.assertEqual(response.status_code, 401)

        print("[PASS] Invalid JWT rejected")

    def test_03_national_admin_scope(self):

        client = self.client_for(self.admin)

        rows = self.rows(
            client.get("/api/v1/batches/")
        )

        self.assertEqual(
            {str(row["id"]) for row in rows},
            {str(self.batch_a.pk), str(self.batch_b.pk)},
        )

        print("[PASS] National administrator sees all batches")

    def test_04_pharmacist_scope(self):

        client = self.client_for(self.pharmacist)

        rows = self.rows(
            client.get("/api/v1/batches/")
        )

        self.assertEqual(
            {str(row["id"]) for row in rows},
            {str(self.batch_a.pk)},
        )

        response = client.get(
            f"/api/v1/batches/{self.batch_b.pk}/"
        )

        self.assertIn(response.status_code, (403, 404))

        rows = self.rows(
            client.get("/api/v1/readings/")
        )

        self.assertEqual(len(rows), 1)

        self.assertEqual(
            str(rows[0]["batch"]),
            str(self.batch_a.pk),
        )

        print("[PASS] Pharmacist isolated to own pharmacy")

    def test_05_regional_auditor(self):

        client = self.client_for(self.auditor)

        rows = self.rows(
            client.get("/api/v1/batches/")
        )

        self.assertEqual(
            {str(row["id"]) for row in rows},
            {str(self.batch_a.pk)},
        )

        response = client.patch(
            f"/api/v1/batches/{self.batch_a.pk}/",
            {
                "expiry_date": (
                    timezone.localdate()
                    + timedelta(days=500)
                ).isoformat()
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

        print("[PASS] Regional auditor scope and read-only access")

    def test_06_barcode_scan(self):

        client = self.client_for(self.pharmacist)

        endpoint = "/api/v1/batches/scan/"

        response = client.get(
            endpoint,
            {
                "gtin": self.gtin,
                "lot_number": self.batch_a.lot_number,
            },
        )

        self.assertEqual(
            response.status_code,
            200,
            response.content,
        )

        body = response.json()

        self.assertTrue(body["registered"])
        self.assertFalse(body["expired"])
        self.assertFalse(body["blockchain_verified"])

        response = client.get(
            endpoint,
            {
                "gtin": "123",
                "lot_number": "INVALID",
            },
        )

        self.assertEqual(response.status_code, 400)

        response = client.get(
            endpoint,
            {
                "gtin": self.gtin,
                "lot_number": "UNKNOWN-LOT",
            },
        )

        self.assertEqual(response.status_code, 404)

        response = client.get(
            endpoint,
            {
                "gtin": self.gtin,
                "lot_number": self.batch_b.lot_number,
            },
        )

        self.assertEqual(response.status_code, 404)

        self.batch_a.expiry_date = (
            timezone.localdate() - timedelta(days=1)
        )

        self.batch_a.save(update_fields=["expiry_date"])

        response = client.get(
            endpoint,
            {
                "gtin": self.gtin,
                "lot_number": self.batch_a.lot_number,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["expired"])

        print("[PASS] Valid, invalid, unknown and expired batch scans")
        print("[PASS] Unauthorized batch scan rejected")

    def test_07_batch_creation(self):

        client = self.client_for(self.pharmacist)

        payload = {
            "current_node": str(self.node_a.pk),
            "gtin": self.gtin,
            "lot_number": "TEST-NEW-LOT",
            "expiry_date": (
                timezone.localdate() + timedelta(days=365)
            ).isoformat(),
            "assigned_governorate": "Tunis",
        }

        response = client.post(
            "/api/v1/batches/",
            payload,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.content,
        )

        invalid = dict(payload)

        invalid["lot_number"] = "TEST-BAD-GTIN"
        invalid["gtin"] = "12345678901234"

        self.assertFalse(valid_gtin14(invalid["gtin"]))

        response = client.post(
            "/api/v1/batches/",
            invalid,
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        forbidden = dict(payload)

        forbidden["lot_number"] = "TEST-FORBIDDEN"
        forbidden["current_node"] = str(self.node_b.pk)
        forbidden["assigned_governorate"] = "Sfax"

        response = client.post(
            "/api/v1/batches/",
            forbidden,
            format="json",
        )

        self.assertEqual(response.status_code, 403)

        expired = dict(payload)

        expired["lot_number"] = "TEST-EXPIRED"
        expired["expiry_date"] = "2020-01-01"

        response = client.post(
            "/api/v1/batches/",
            expired,
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        print("[PASS] Batch creation and business validation")

    def test_08_direct_holder_modification(self):

        client = self.client_for(self.admin)

        response = client.patch(
            f"/api/v1/batches/{self.batch_a.pk}/",
            {"current_node": str(self.node_b.pk)},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        self.batch_a.refresh_from_db()

        self.assertEqual(
            self.batch_a.current_node_id,
            self.node_a.pk,
        )

        print("[PASS] Direct custody modification rejected")

    def test_09_custody_transfer(self):

        payload = {
            "batch": self.batch_a.pk,
            "from_node": str(self.node_a.pk),
            "to_node": str(self.node_b.pk),
        }

        initial_count = CustodyTransfer.objects.count()

        for user in (
            self.pharmacist,
            self.admin,
            self.auditor,
        ):
            with self.subTest(role=user.role):

                client = self.client_for(user)

                response = client.post(
                    "/api/v1/custody-transfers/",
                    payload,
                    format="json",
                )

                self.assertEqual(
                    response.status_code,
                    403,
                    response.content,
                )

                self.batch_a.refresh_from_db()

                self.assertEqual(
                    self.batch_a.current_node_id,
                    self.node_a.pk,
                )

                self.assertEqual(
                    self.batch_a.assigned_governorate,
                    "Tunis",
                )

                self.assertEqual(
                    CustodyTransfer.objects.count(),
                    initial_count,
                )

        historical_transfer = CustodyTransfer.objects.create(
            batch=self.batch_a,
            from_node=self.node_b,
            to_node=self.node_a,
        )

        admin_client = self.client_for(self.admin)

        url = (
            f"/api/v1/custody-transfers/"
            f"{historical_transfer.pk}/"
        )

        response = admin_client.get(url)
        self.assertEqual(response.status_code, 200)

        response = admin_client.delete(url)
        self.assertEqual(response.status_code, 405)

        self.assertTrue(
            CustodyTransfer.objects.filter(
                pk=historical_transfer.pk
            ).exists()
        )

        print("[PASS] Direct custody transfer blocked")
        print("[PASS] Pharmacist and admin bypass prevented")
        print("[PASS] Batch holder preserved")
        print("[PASS] Historical custody audit preserved")

    def test_10_graphql_nested_data(self):

        CustodyTransfer.objects.create(
            batch=self.batch_a,
            from_node=self.node_b,
            to_node=self.node_a,
        )

        query = """
        {
          pharmacyNodes {
            id
            name
            governorate
            batches {
              id
              gtin
              lotNumber
              latestReadings {
                timestamp
                temperatureC
              }
              custodyLineage {
                id
                timestamp
                fromNodeId
                toNodeId
              }
            }
          }
        }
        """

        admin_client = self.client_for(self.admin)

        data = self.graphql(admin_client, query)

        self.assertEqual(len(data["pharmacyNodes"]), 2)

        pharmacist_client = self.client_for(self.pharmacist)

        data = self.graphql(pharmacist_client, query)

        nodes = data["pharmacyNodes"]

        self.assertEqual(len(nodes), 1)

        self.assertEqual(
            str(nodes[0]["id"]),
            str(self.node_a.pk),
        )

        batches = nodes[0]["batches"]

        self.assertEqual(len(batches), 1)

        self.assertEqual(
            str(batches[0]["id"]),
            str(self.batch_a.pk),
        )

        self.assertEqual(
            len(batches[0]["latestReadings"]),
            1,
        )

        self.assertEqual(
            len(batches[0]["custodyLineage"]),
            1,
        )

        lineage = batches[0]["custodyLineage"][0]

        self.assertEqual(
            str(lineage["fromNodeId"]),
            str(self.node_b.pk),
        )

        self.assertEqual(
            str(lineage["toNodeId"]),
            str(self.node_a.pk),
        )

        data = self.graphql(
            self.client_for(self.auditor),
            query,
        )

        self.assertEqual(len(data["pharmacyNodes"]), 1)

        print("[PASS] GraphQL nested data and DataLoader queries")
        print("[PASS] GraphQL custody lineage")
        print("[PASS] GraphQL role-based isolation")

    def test_11_graphql_region_filter(self):

        query = """
        {
          pharmacyNodes(governorate: "Sfax") {
            id
            governorate
          }
        }
        """

        data = self.graphql(
            self.client_for(self.admin),
            query,
        )

        self.assertEqual(len(data["pharmacyNodes"]), 1)

        self.assertEqual(
            data["pharmacyNodes"][0]["governorate"],
            "Sfax",
        )

        data = self.graphql(
            self.client_for(self.pharmacist),
            query,
        )

        self.assertEqual(data["pharmacyNodes"], [])

        print("[PASS] GraphQL geographic filter cannot bypass permissions")


    def test_12_agentic_barcode_scan(self):

        from unittest.mock import patch

        from .models import (
            AgentLoopExecution,
            OnChainZKReceipt,
        )

        client = self.client_for(self.pharmacist)
        endpoint = "/api/v1/batches/scan/"

        payload = {
            "gtin": self.gtin,
            "lot_number": self.batch_a.lot_number,
        }

        initial_executions = AgentLoopExecution.objects.count()
        initial_transfers = CustodyTransfer.objects.count()
        initial_receipts = OnChainZKReceipt.objects.count()

        # GET remains read-only.
        response = client.get(endpoint, payload)

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            AgentLoopExecution.objects.count(),
            initial_executions,
        )

        # Mock the external MCP boundary only.
        # The secure graph and RBAC remain active.
        with patch(
            "agent.pharma_mcp_client.PharmaMCPClient.call",
            return_value={
                "registered": True,
                "batch_id": str(self.batch_a.pk),
                "gtin": self.gtin,
                "lot_number": self.batch_a.lot_number,
                "governorate": "Tunis",
                "expiry_date": self.batch_a.expiry_date.isoformat(),
            },
        ) as mcp:

            invalid = client.post(
                endpoint,
                {"gtin": "123", "lot_number": "INVALID"},
                format="json",
            )

            self.assertEqual(invalid.status_code, 400)

            forbidden = client.post(
                endpoint,
                {
                    "gtin": self.gtin,
                    "lot_number": self.batch_b.lot_number,
                },
                format="json",
            )

            self.assertEqual(forbidden.status_code, 404)

            unknown = client.post(
                endpoint,
                {
                    "gtin": self.gtin,
                    "lot_number": "UNKNOWN-LOT",
                },
                format="json",
            )

            self.assertEqual(unknown.status_code, 404)

            mcp.assert_not_called()

            self.assertEqual(
                AgentLoopExecution.objects.count(),
                initial_executions,
            )

            response = client.post(
                endpoint,
                payload,
                format="json",
            )

            self.assertEqual(
                response.status_code,
                201,
                response.content,
            )

            body = response.json()

            self.assertTrue(body["registered"])
            self.assertFalse(body["expired"])
            self.assertFalse(body["blockchain_verified"])
            self.assertFalse(body["action_executed"])

            self.assertEqual(
                body["parsed_intent"]["intent"],
                "VERIFY_BATCH",
            )

            self.assertEqual(
                body["parsed_intent"]["gtin"],
                self.gtin,
            )

            self.assertEqual(
                body["parsed_intent"]["lot_number"],
                self.batch_a.lot_number,
            )

            self.assertIn(
                "verify_medicine_batch",
                body["mcp_tools_invoked"],
            )

            mcp.assert_called_once()

            execution = AgentLoopExecution.objects.get(
                pk=body["execution_id"]
            )

            self.assertEqual(
                execution.trigger_source,
                "GS1_SCAN_REST",
            )

        self.assertEqual(
            AgentLoopExecution.objects.count(),
            initial_executions + 1,
        )

        self.batch_a.refresh_from_db()

        self.assertEqual(
            self.batch_a.current_node_id,
            self.node_a.pk,
        )

        self.assertEqual(
            CustodyTransfer.objects.count(),
            initial_transfers,
        )

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            initial_receipts,
        )

        print("[PASS] Agentic GS1 scan")
        print("[PASS] MCP tool invocation")
        print("[PASS] GS1 audit trace")
        print("[PASS] Invalid and unauthorized scans rejected")
        print("[PASS] No custody or blockchain modification")
