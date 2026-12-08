from unittest.mock import patch

from tunisovereign_core.test_pharma_anchor_binding import (
    TestPharmaAnchorBinding as BindingFixture,
)

from tunisovereign_core.models import (
    CustodyAnchorRequest,
    StakeholderUser,
)

from agent.pharma_anchor_guard import (
    inspect_anchor_request,
)


class TestPharmaAnchorGuard(BindingFixture):

    def create_request(self):

        return self.prepare({
            "intent": "REQUEST_TRANSFER",
            "transfer_id": self.transfer.pk,
        })

    def test_pending_requires_human_approval(self):

        request = self.create_request()

        result = inspect_anchor_request(
            self.admin,
            request.pk,
        )

        self.assertTrue(
            result["requires_human_approval"]
        )

        self.assertFalse(result["anchor_candidate"])
        self.assertFalse(result["action_executed"])

    def test_rejected_request_is_not_executed(self):

        request = self.create_request()

        request.status = (
            CustodyAnchorRequest.Status.REJECTED
        )

        request.save(update_fields=["status"])

        result = inspect_anchor_request(
            self.admin,
            request.pk,
        )

        self.assertFalse(result["anchor_candidate"])
        self.assertFalse(result["action_executed"])

    def test_error_requires_reconciliation(self):

        request = self.create_request()

        request.status = (
            CustodyAnchorRequest.Status.ERROR
        )

        request.save(update_fields=["status"])

        result = inspect_anchor_request(
            self.admin,
            request.pk,
        )

        self.assertTrue(
            result["requires_reconciliation"]
        )

        self.assertFalse(result["anchor_candidate"])

    def test_unauthorized_user_is_denied(self):

        request = self.create_request()

        user = StakeholderUser.objects.create_user(
            username="unauthorized_anchor",
            role="PHARMACIST",
        )

        with self.assertRaises(PermissionError):

            inspect_anchor_request(
                user,
                request.pk,
            )

    def test_missing_approval_evidence_is_denied(self):

        request = self.create_request()

        request.status = (
            CustodyAnchorRequest.Status.APPROVED
        )

        request.save(update_fields=["status"])

        with self.assertRaises(PermissionError):

            inspect_anchor_request(
                self.admin,
                request.pk,
            )

    def test_submitted_requires_reconciliation(self):

        request = self.create_request()

        request.status = (
            CustodyAnchorRequest.Status.SUBMITTED
        )

        request.save(update_fields=["status"])

        with patch(
            "agent.pharma_anchor_guard."
            "rebuild_approved_commitment",
            return_value="0x" + "ab" * 32,
        ):

            result = inspect_anchor_request(
                self.admin,
                request.pk,
            )

        self.assertTrue(
            result["requires_reconciliation"]
        )

        self.assertFalse(result["anchor_candidate"])

    def test_changed_intent_is_denied(self):

        request = self.create_request()

        execution = request.agent_execution

        execution.parsed_intent_json = {
            "intent": "VERIFY_BATCH",
        }

        execution.save(
            update_fields=["parsed_intent_json"]
        )

        with self.assertRaises(PermissionError):

            inspect_anchor_request(
                self.admin,
                request.pk,
            )

    def test_invalid_request_id_is_denied(self):

        with self.assertRaises(ValueError):

            inspect_anchor_request(
                self.admin,
                "1",
            )
