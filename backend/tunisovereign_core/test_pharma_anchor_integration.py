import os
import secrets

from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from tunisovereign_core.models import (
    StakeholderUser,
    PharmacyNode,
    MedicineBatch,
    CustodyTransfer,
    AgentLoopExecution,
    CustodyAnchorRequest,
    OnChainZKReceipt,
)

from tunisovereign_core.pharma_anchor_service import (
    prepare_anchor_request,
    approve_anchor_request,
    rebuild_approved_commitment,
)

from tunisovereign_core.pharma_receipt_service import (
    reconcile_anchor_receipt,
)

from contracts.pharma_blockchain_client import (
    PharmaBlockchainClient,
)


class TestPharmaAnchorIntegration(TestCase):

    def setUp(self):

        environment = patch.dict(
            os.environ,
            {"PHARMA_COMMITMENT_SECRET": secrets.token_hex(32)},
        )

        environment.start()
        self.addCleanup(environment.stop)

        self.admin = StakeholderUser.objects.create_user(
            username="integration_admin",
            password=secrets.token_hex(16),
            role="NATIONAL_ADMIN",
        )

        self.auditor = StakeholderUser.objects.create_user(
            username="integration_auditor",
            password=secrets.token_hex(16),
            role="REGIONAL_AUDITOR",
        )

        self.source = PharmacyNode.objects.create(
            name="Integration PCT",
            governorate="Tunis",
            node_type="PCT_DEPOT",
        )

        self.destination = PharmacyNode.objects.create(
            name="Integration destination",
            governorate="Sfax",
            node_type="PCT_DEPOT",
        )

        self.batch = MedicineBatch.objects.create(
            gtin="00000009000025",
            lot_number="LOT-INTEGRATION",
            expiry_date=timezone.localdate() + timedelta(days=365),
            current_node=self.source,
            assigned_governorate="Tunis",
        )

        self.transfer = CustodyTransfer.objects.create(
            batch=self.batch,
            from_node=self.source,
            to_node=self.destination,
        )

        self.execution = AgentLoopExecution.objects.create(
            thread_id=secrets.token_hex(16),
            trigger_source="INTEGRATION_TEST",
            darja_transcript="Synthetic custody test",
            parsed_intent_json={
                "intent": "REQUEST_TRANSFER",
                "transfer_id": self.transfer.pk,
            },
            mcp_tools_invoked=[],
            skills_executed=[],
            final_recommendation="Synthetic integration",
            confidence_score=1.0,
        )

    def prepare(self):

        return prepare_anchor_request(
            self.admin,
            self.transfer.pk,
            self.execution.pk,
        )

    def test_unique_request(self):

        first = self.prepare()
        second = self.prepare()

        self.assertEqual(first.pk, second.pk)
        self.assertEqual(
            CustodyAnchorRequest.objects.count(), 1
        )

    def test_auditor_cannot_approve(self):

        request = self.prepare()

        with self.assertRaises(PermissionError):
            approve_anchor_request(
                self.auditor, request.pk
            )

        request.refresh_from_db()
        self.assertEqual(request.status, "PENDING")

    def test_pending_commitment_blocked(self):

        request = self.prepare()

        with self.assertRaises(PermissionError):
            rebuild_approved_commitment(request)

    def test_real_blockchain_and_postgresql(self):

        request = self.prepare()

        request = approve_anchor_request(
            self.admin, request.pk
        )

        self.assertEqual(request.status, "APPROVED")
        self.assertEqual(request.approved_by_id, self.admin.pk)

        commitment = rebuild_approved_commitment(request)

        client = PharmaBlockchainClient()

        self.assertEqual(client.w3.eth.chain_id, 31337)

        initial_total = (
            client.contract.functions.totalAnchored().call()
        )

        self.assertFalse(client.is_anchored(commitment))

        snapshot = client.w3.provider.make_request(
            "evm_snapshot", []
        )

        self.assertTrue(snapshot.get("result"))
        snapshot_id = snapshot["result"]

        try:

            result = client.anchor(commitment)

            self.assertTrue(result["is_verified_on_chain"])

            receipt = reconcile_anchor_receipt(
                self.admin,
                request.pk,
                result["tx_hash"],
            )

            request.refresh_from_db()
            receipt.refresh_from_db()

            self.assertEqual(request.status, "ANCHORED")
            self.assertEqual(
                receipt.zk_commitment_hash, commitment
            )
            self.assertEqual(
                receipt.tx_hash, result["tx_hash"]
            )
            self.assertTrue(receipt.is_verified_on_chain)
            self.assertEqual(
                receipt.agent_execution_id,
                self.execution.pk,
            )

            repeated = reconcile_anchor_receipt(
                self.admin,
                request.pk,
                result["tx_hash"],
            )

            self.assertEqual(receipt.pk, repeated.pk)
            self.assertEqual(OnChainZKReceipt.objects.count(), 1)

            self.assertNotIn("salt", receipt.public_inputs_json)
            self.assertNotIn("witness", receipt.public_inputs_json)
            self.assertNotIn(
                "private_material", receipt.public_inputs_json
            )

            self.assertTrue(client.is_anchored(commitment))

            self.batch.refresh_from_db()

            self.assertEqual(
                self.batch.current_node_id, self.source.pk
            )

            print("[PASS] Real administrator approval")
            print("[PASS] Real commitment generated")
            print("[PASS] Real Anvil transaction")
            print("[PASS] Real PostgreSQL receipt")
            print("[PASS] Receipt linked to agent execution")
            print("[PASS] Idempotent reconciliation")
            print("[PASS] Private material excluded")
            print("[PASS] Batch location unchanged")

        finally:

            restored = client.w3.provider.make_request(
                "evm_revert", [snapshot_id]
            )

            self.assertIs(restored.get("result"), True)

        self.assertEqual(
            client.contract.functions.totalAnchored().call(),
            initial_total,
        )

        self.assertFalse(client.is_anchored(commitment))

        print("[PASS] Anvil test state restored")
