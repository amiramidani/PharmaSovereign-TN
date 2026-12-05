import secrets

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from tunisovereign_core.models import (
    StakeholderUser,
    PharmacyNode,
    MedicineBatch,
    CustodyTransfer,
    AgentLoopExecution,
    CustodyAnchorRequest,
)

from tunisovereign_core.pharma_anchor_service import (
    prepare_anchor_request,
)


class TestPharmaAnchorBinding(TestCase):

    def setUp(self):

        self.admin = StakeholderUser.objects.create_user(
            username="binding_admin",
            password=secrets.token_hex(16),
            role="NATIONAL_ADMIN",
        )

        self.source = PharmacyNode.objects.create(
            name="Binding source",
            governorate="Tunis",
            node_type="PCT_DEPOT",
        )

        self.destination = PharmacyNode.objects.create(
            name="Binding destination",
            governorate="Sfax",
            node_type="PCT_DEPOT",
        )

        self.batch = MedicineBatch.objects.create(
            gtin="00000009000025",
            lot_number="LOT-BINDING",
            expiry_date=(
                timezone.localdate()
                + timedelta(days=365)
            ),
            current_node=self.source,
            assigned_governorate="Tunis",
        )

        self.transfer = CustodyTransfer.objects.create(
            batch=self.batch,
            from_node=self.source,
            to_node=self.destination,
        )

    def execution(self, parsed):

        return AgentLoopExecution.objects.create(
            thread_id=secrets.token_hex(16),
            trigger_source="BINDING_TEST",
            darja_transcript="Test",
            parsed_intent_json=parsed,
            mcp_tools_invoked=[],
            skills_executed=[],
            final_recommendation="Test",
            confidence_score=1.0,
        )

    def prepare(self, parsed):

        execution = self.execution(parsed)

        return prepare_anchor_request(
            self.admin,
            self.transfer.pk,
            execution.pk,
        )

    def test_valid_execution_binding(self):

        request = self.prepare({
            "intent": "REQUEST_TRANSFER",
            "transfer_id": self.transfer.pk,
        })

        self.assertEqual(
            request.transfer_id,
            self.transfer.pk,
        )

        self.assertEqual(
            request.status,
            CustodyAnchorRequest.Status.PENDING,
        )

    def test_read_intent_cannot_anchor(self):

        with self.assertRaises(ValueError):

            self.prepare({
                "intent": "VERIFY_BATCH",
                "transfer_id": self.transfer.pk,
            })

        self.assertEqual(
            CustodyAnchorRequest.objects.count(), 0
        )

    def test_wrong_transfer_cannot_anchor(self):

        with self.assertRaises(ValueError):

            self.prepare({
                "intent": "REQUEST_TRANSFER",
                "transfer_id": self.transfer.pk + 1,
            })

        self.assertEqual(
            CustodyAnchorRequest.objects.count(), 0
        )

    def test_missing_transfer_cannot_anchor(self):

        with self.assertRaises(ValueError):

            self.prepare({
                "intent": "REQUEST_TRANSFER",
            })

        self.assertEqual(
            CustodyAnchorRequest.objects.count(), 0
        )

    def test_invalid_transfer_type_cannot_anchor(self):

        with self.assertRaises(ValueError):

            self.prepare({
                "intent": "REQUEST_TRANSFER",
                "transfer_id": str(self.transfer.pk),
            })

        self.assertEqual(
            CustodyAnchorRequest.objects.count(), 0
        )
