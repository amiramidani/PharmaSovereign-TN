"""GraphQL anomaly and DataLoader regression tests."""

from datetime import timedelta

from asgiref.sync import async_to_sync
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from strawberry.dataloader import DataLoader

from .models import (
    StakeholderUser,
    PharmacyNode,
    MedicineBatch,
    AnomalyAndForecastEvent,
    AgentLoopExecution,
    OnChainZKReceipt,
)

from .schema_graphql import (
    load_anomalies,
    load_agent_executions,
    load_zk_receipts,
    load_batches,
    load_readings,
    load_transfers,
)


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost"]
)
class PharmaGraphQLTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.node_a = PharmacyNode.objects.create(
            name="GraphQL Tunis",
            governorate="Tunis",
        )

        cls.node_b = PharmacyNode.objects.create(
            name="GraphQL Sfax",
            governorate="Sfax",
        )

        cls.admin = StakeholderUser.objects.create_user(
            username="graphql_admin",
            role="NATIONAL_ADMIN",
        )

        cls.pharmacist = StakeholderUser.objects.create_user(
            username="graphql_pharmacist",
            role="PHARMACIST",
            governorate="Tunis",
            pharmacy_node=cls.node_a,
        )

        cls.auditor = StakeholderUser.objects.create_user(
            username="graphql_auditor",
            role="REGIONAL_AUDITOR",
            governorate="Tunis",
        )

        cls.batches = []

        for i in range(12):

            node = cls.node_a if i < 6 else cls.node_b

            batch = MedicineBatch.objects.create(
                current_node=node,
                gtin="00000090000018",
                lot_number=f"GRAPHQL-{i}",
                expiry_date=(
                    timezone.localdate()
                    + timedelta(days=365)
                ),
                assigned_governorate=node.governorate,
            )

            cls.batches.append(batch)

            for j in range(15):

                AnomalyAndForecastEvent.objects.create(
                    batch=batch,
                    anomaly_type=f"TEST_EVENT_{j}",
                    severity="MEDIUM",
                    detection_method="TEST",
                )

    def client_for(self, user):

        client = APIClient()

        token = RefreshToken.for_user(user).access_token

        client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

        return client

    def query(self, user, governorate=None):

        client = self.client_for(user)

        query = """
        query Inventory($region: String) {
            pharmacyNodes(governorate: $region) {
                id
                name
                governorate
                batches {
                    id
                    lotNumber
                    anomalies {
                        id
                        anomalyType
                        severity
                        detectedAt
                        thermalExcursion
                        detectionMethod
                    }
                }
            }
        }
        """

        response = client.post(
            "/graphql/",
            {
                "query": query,
                "variables": {
                    "region": governorate,
                },
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        body = response.json()

        self.assertFalse(
            body.get("errors"),
            body,
        )

        return body["data"]["pharmacyNodes"]

    def test_anonymous_access(self):

        response = APIClient().post(
            "/graphql/",
            {
                "query": "{ pharmacyNodes { id } }",
            },
            format="json",
        )

        self.assertIn(response.status_code, (401, 403))

    def test_admin_nested_anomalies(self):

        nodes = self.query(self.admin)

        self.assertEqual(len(nodes), 2)

        batches = [
            batch
            for node in nodes
            for batch in node["batches"]
        ]

        self.assertEqual(len(batches), 12)

        for batch in batches:

            self.assertEqual(
                len(batch["anomalies"]),
                10,
            )

    def test_latest_ten_anomalies(self):

        nodes = self.query(self.admin)

        for node in nodes:
            for batch in node["batches"]:

                expected = [
                    str(event.pk)
                    for event in
                    AnomalyAndForecastEvent.objects
                    .filter(batch_id=batch["id"])
                    .order_by("-detected_at", "-pk")[:10]
                ]

                actual = [
                    str(event["id"])
                    for event in batch["anomalies"]
                ]

                self.assertEqual(actual, expected)

    def test_pharmacist_isolation(self):

        nodes = self.query(self.pharmacist)

        self.assertEqual(len(nodes), 1)
        self.assertEqual(
            nodes[0]["governorate"],
            "Tunis",
        )
        self.assertEqual(
            len(nodes[0]["batches"]),
            6,
        )

    def test_auditor_isolation(self):

        nodes = self.query(self.auditor)

        self.assertEqual(len(nodes), 1)
        self.assertEqual(
            nodes[0]["governorate"],
            "Tunis",
        )

    def test_geographic_filter_cannot_bypass_scope(self):

        nodes = self.query(
            self.pharmacist,
            governorate="Sfax",
        )

        self.assertEqual(nodes, [])

    def test_anomaly_dataloader_empty_key(self):

        async def fetch():

            loader = DataLoader(
                load_fn=load_anomalies,
            )

            return await loader.load(-1)

        self.assertEqual(
            async_to_sync(fetch)(),
            [],
        )

    def count_loader_queries(self, load_fn, ids):

        async def fetch():

            loader = DataLoader(
                load_fn=load_fn,
            )

            return await loader.load_many(ids)

        with CaptureQueriesContext(connection) as captured:

            result = async_to_sync(fetch)()

        return result, len(captured)

    def test_anomaly_dataloader_n_plus_one(self):

        ids = [batch.pk for batch in self.batches]

        single, q_single = self.count_loader_queries(
            load_anomalies,
            ids[:1],
        )

        multiple, q_multiple = self.count_loader_queries(
            load_anomalies,
            ids,
        )

        self.assertEqual(len(single), 1)
        self.assertEqual(len(multiple), 12)

        self.assertEqual(q_single, 1)
        self.assertEqual(q_multiple, 1)

        for events in multiple:
            self.assertEqual(len(events), 10)

        print(
            "[PASS] Anomaly DataLoader:",
            q_single, "SQL query for 1 batch;",
            q_multiple, "SQL query for 12 batches",
        )

    def test_existing_dataloaders_query_counts(self):

        batch_ids = [
            batch.pk
            for batch in self.batches
        ]

        for load_fn in (
            load_readings,
            load_transfers,
        ):

            with self.subTest(loader=load_fn.__name__):

                _, count = self.count_loader_queries(
                    load_fn,
                    batch_ids,
                )

                self.assertEqual(count, 1)

        _, count = self.count_loader_queries(
            load_batches,
            [
                self.node_a.pk,
                self.node_b.pk,
            ],
        )

        self.assertEqual(count, 1)

        print("[PASS] Existing DataLoaders batch SQL queries")


    def create_audit_fixture(self):

        event = (
            AnomalyAndForecastEvent.objects
            .filter(batch=self.batches[0])
            .order_by("-detected_at", "-pk")
            .first()
        )

        execution = AgentLoopExecution.objects.create(
            anomaly_event=event,
            thread_id="graphql-audit-test",
            trigger_source="UNIT_TEST",
            final_recommendation="Test recommendation",
            confidence_score=0.9,
        )

        receipt = OnChainZKReceipt.objects.create(
            agent_execution=execution,
            zk_commitment_hash="0x" + "a" * 64,
            tx_hash="0x" + "b" * 64,
            block_number=1,
            network_name="TEST_ONLY",
            is_verified_on_chain=False,
        )

        return event, execution, receipt

    def audit_query(self, user):

        query = """
        {
            pharmacyNodes {
                id
                batches {
                    id
                    anomalies {
                        id
                        agentExecutions {
                            id
                            threadId
                            confidenceScore
                            zkReceipt {
                                id
                                txHash
                                networkName
                                isVerifiedOnChain
                            }
                        }
                    }
                }
            }
        }
        """

        response = self.client_for(user).post(
            "/graphql/",
            {"query": query},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        body = response.json()

        self.assertFalse(body.get("errors"), body)

        return [
            event
            for node in body["data"]["pharmacyNodes"]
            for batch in node["batches"]
            for event in batch["anomalies"]
        ]

    def test_admin_agent_trace_and_receipt(self):

        event, execution, receipt = self.create_audit_fixture()

        rows = self.audit_query(self.admin)

        result = next(
            row for row in rows
            if str(row["id"]) == str(event.pk)
        )

        traces = result["agentExecutions"]

        self.assertEqual(len(traces), 1)
        self.assertEqual(
            str(traces[0]["id"]),
            str(execution.pk),
        )

        zk = traces[0]["zkReceipt"]

        self.assertEqual(str(zk["id"]), str(receipt.pk))
        self.assertFalse(zk["isVerifiedOnChain"])

    def test_pharmacist_audit_restriction(self):

        self.create_audit_fixture()

        rows = self.audit_query(self.pharmacist)

        self.assertTrue(rows)

        self.assertTrue(
            all(not row["agentExecutions"] for row in rows)
        )

    def test_auditor_audit_restriction(self):

        self.create_audit_fixture()

        rows = self.audit_query(self.auditor)

        self.assertTrue(rows)

        self.assertTrue(
            all(not row["agentExecutions"] for row in rows)
        )

    def test_anomaly_without_agent_trace(self):

        rows = self.audit_query(self.admin)

        self.assertTrue(rows)

        self.assertTrue(
            all(not row["agentExecutions"] for row in rows)
        )

    def test_execution_without_zk_receipt(self):

        event = (
            AnomalyAndForecastEvent.objects
            .filter(batch=self.batches[0])
            .order_by("-detected_at", "-pk")
            .first()
        )

        AgentLoopExecution.objects.create(
            anomaly_event=event,
            thread_id="without-receipt",
            trigger_source="UNIT_TEST",
            final_recommendation="Test only",
            confidence_score=0.8,
        )

        rows = self.audit_query(self.admin)

        result = next(
            row for row in rows
            if str(row["id"]) == str(event.pk)
        )

        self.assertEqual(
            len(result["agentExecutions"]),
            1,
        )

        self.assertIsNone(
            result["agentExecutions"][0]["zkReceipt"]
        )

    def test_agent_and_receipt_dataloader_queries(self):

        event, execution, receipt = self.create_audit_fixture()

        event_ids = list(
            AnomalyAndForecastEvent.objects
            .values_list("pk", flat=True)[:12]
        )

        _, count = self.count_loader_queries(
            load_agent_executions,
            event_ids,
        )

        self.assertEqual(count, 1)

        execution_ids = [execution.pk]

        for i in range(11):

            item = AgentLoopExecution.objects.create(
                anomaly_event=event,
                thread_id=f"loader-test-{i}",
                trigger_source="UNIT_TEST",
                final_recommendation="Test only",
                confidence_score=0.0,
            )

            execution_ids.append(item.pk)

        results, count = self.count_loader_queries(
            load_zk_receipts,
            execution_ids,
        )

        self.assertEqual(count, 1)

        self.assertEqual(results[0].pk, receipt.pk)
        self.assertTrue(
            all(item is None for item in results[1:])
        )

        print("[PASS] Agent and receipt DataLoader SQL batching")
