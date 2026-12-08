from django.test import TransactionTestCase

from tunisovereign_core.models import (
    CustodyAnchorRequest,
    OnChainZKReceipt,
    StakeholderUser,
)

from tunisovereign_core.pharma_intent_binding import (
    bind_transfer_intent,
)

from tunisovereign_core import (
    test_pharma_transaction as fixtures,
)


class TestPharmaIntentBinding(TransactionTestCase):

    execution = fixtures.TestPharmaTransaction.execution

    def setUp(self):

        fixtures.TestPharmaTransaction.setUp(self)

        batch = self.transfer.batch

        self.record = self.execution({
            "intent": "REQUEST_TRANSFER",
            "processing_status": "PENDING_HUMAN_REVIEW",
            "gtin": batch.gtin,
            "lot_number": batch.lot_number,
            "governorates": [
                self.transfer.to_node.governorate
            ],
            "quantity": 20,
            "requires_clarification": False,
            "synthetic": False,
            "action_executed": False,
            "request_scope": {
                "user_id": str(self.admin.pk),
                "role": "NATIONAL_ADMIN",
            },
        })

        self.record.trigger_source = "PHARMA_AGENT_REST"

        self.record.save(
            update_fields=["trigger_source"]
        )

    def change_intent(self, **changes):

        self.record.parsed_intent_json = {
            **self.record.parsed_intent_json,
            **changes,
        }

        self.record.save(
            update_fields=["parsed_intent_json"]
        )

    def bind(self, user=None):

        return bind_transfer_intent(
            user or self.admin,
            self.record.pk,
            self.transfer.pk,
        )

    def assert_no_anchor(self):

        self.assertEqual(
            CustodyAnchorRequest.objects.count(),
            0,
        )

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )

    def test_valid_administrative_binding(self):

        result = self.bind()

        self.assertEqual(result["status"], "PENDING")

        self.assertFalse(
            result["requested_quantity_verified"]
        )

        self.assertFalse(
            result["execution_allowed"]
        )

        self.assertFalse(
            result["action_executed"]
        )

        self.assertFalse(
            result["transaction_submitted"]
        )

        self.record.refresh_from_db()

        self.assertEqual(
            self.record.parsed_intent_json["transfer_id"],
            self.transfer.pk,
        )

    def test_idempotent_binding(self):

        first = self.bind()
        second = self.bind()

        self.assertEqual(
            first["request_id"],
            second["request_id"],
        )

        self.assertEqual(
            CustodyAnchorRequest.objects.count(),
            1,
        )

    def test_wrong_gtin_denied(self):

        self.change_intent(gtin="00000000000000")

        with self.assertRaises(ValueError):
            self.bind()

        self.assert_no_anchor()

    def test_wrong_lot_denied(self):

        self.change_intent(lot_number="WRONG-LOT")

        with self.assertRaises(ValueError):
            self.bind()

        self.assert_no_anchor()

    def test_wrong_destination_denied(self):

        self.change_intent(
            governorates=["INVALID-REGION"]
        )

        with self.assertRaises(ValueError):
            self.bind()

        self.assert_no_anchor()

    def test_synthetic_intent_denied(self):

        self.change_intent(synthetic=True)

        with self.assertRaises(PermissionError):
            self.bind()

        self.assert_no_anchor()

    def test_incomplete_intent_denied(self):

        self.change_intent(
            requires_clarification=True
        )

        with self.assertRaises(ValueError):
            self.bind()

        self.assert_no_anchor()

    def test_invalid_quantity_denied(self):

        for quantity in (None, 0, -1, True, "20"):

            with self.subTest(quantity=quantity):

                self.change_intent(quantity=quantity)

                with self.assertRaises(ValueError):
                    self.bind()

        self.assert_no_anchor()

    def test_conflicting_transfer_denied(self):

        self.change_intent(
            transfer_id=self.transfer.pk + 999
        )

        with self.assertRaises(ValueError):
            self.bind()

        self.assert_no_anchor()

    def test_non_admin_binding_denied(self):

        pharmacist = StakeholderUser.objects.create_user(
            username="binding_pharmacist",
            role="PHARMACIST",
        )

        with self.assertRaises(PermissionError):
            self.bind(pharmacist)

        self.assert_no_anchor()

    def test_wrong_intent_denied(self):

        self.change_intent(intent="CHECK_STOCK")

        with self.assertRaises(ValueError):
            self.bind()

        self.assert_no_anchor()

    def test_no_physical_custody_change(self):

        batch = self.transfer.batch

        original_node = batch.current_node_id

        self.bind()

        batch.refresh_from_db()

        self.assertEqual(
            batch.current_node_id,
            original_node,
        )

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )
