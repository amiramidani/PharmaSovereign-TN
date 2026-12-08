from unittest.mock import patch

from django.test import TestCase

from agent.pharma_secure_agent import (
    run_secure_anchor_review,
)

from agent.pharma_agent import build_pharma_agent

from tunisovereign_core.models import (
    CustodyAnchorRequest,
    StakeholderUser,
)

from tunisovereign_core.test_pharma_anchor_binding import (
    TestPharmaAnchorBinding,
)


class TestPharmaAnchorGraph(TestCase):

    setUp = TestPharmaAnchorBinding.setUp
    execution = TestPharmaAnchorBinding.execution
    prepare = TestPharmaAnchorBinding.prepare

    def create_request(self):

        return self.prepare({
            "intent": "REQUEST_TRANSFER",
            "transfer_id": self.transfer.pk,
        })

    def assert_route(self, result, expected):

        self.assertEqual(
            result["anchor_route"],
            expected,
        )

        self.assertFalse(
            result["action_executed"]
        )

        self.assertIn(
            "ANCHOR_INSPECTION",
            result["trace"],
        )

        self.assertIn(
            "ANCHOR_ROUTE_" + expected.upper(),
            result["trace"],
        )

    def test_pending_graph_route(self):

        request = self.create_request()

        result = run_secure_anchor_review(
            self.admin,
            request.pk,
        )

        self.assert_route(
            result,
            "awaiting_approval",
        )

        self.assertTrue(
            result["requires_human_review"]
        )

    def test_rejected_graph_route(self):

        request = self.create_request()

        request.status = (
            CustodyAnchorRequest.Status.REJECTED
        )

        request.save(update_fields=["status"])

        result = run_secure_anchor_review(
            self.admin,
            request.pk,
        )

        self.assert_route(result, "blocked")

    def test_error_graph_route(self):

        request = self.create_request()

        request.status = (
            CustodyAnchorRequest.Status.ERROR
        )

        request.save(update_fields=["status"])

        result = run_secure_anchor_review(
            self.admin,
            request.pk,
        )

        self.assert_route(
            result,
            "reconciliation_required",
        )

    def test_approved_graph_route(self):

        request = self.create_request()

        request.status = (
            CustodyAnchorRequest.Status.APPROVED
        )

        request.save(update_fields=["status"])

        with patch(
            "agent.pharma_anchor_guard."
            "rebuild_approved_commitment",
            return_value="0x" + "ab" * 32,
        ):

            result = run_secure_anchor_review(
                self.admin,
                request.pk,
            )

        self.assert_route(
            result,
            "anchor_candidate",
        )

    def test_submitted_graph_route(self):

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

            result = run_secure_anchor_review(
                self.admin,
                request.pk,
            )

        self.assert_route(
            result,
            "reconciliation_required",
        )

    def test_anchored_graph_route(self):

        request = self.create_request()

        request.status = (
            CustodyAnchorRequest.Status.ANCHORED
        )

        request.tx_hash = "0x" + "cd" * 32

        request.save(
            update_fields=["status", "tx_hash"]
        )

        with patch(
            "agent.pharma_anchor_guard."
            "rebuild_approved_commitment",
            return_value="0x" + "ab" * 32,
        ):

            result = run_secure_anchor_review(
                self.admin,
                request.pk,
            )

        self.assert_route(
            result,
            "already_anchored",
        )

    def test_unauthorized_user_cannot_review(self):

        request = self.create_request()

        user = StakeholderUser.objects.create_user(
            username="graph_unauthorized",
            role="PHARMACIST",
        )

        with self.assertRaises(PermissionError):

            run_secure_anchor_review(
                user,
                request.pk,
            )

    def test_missing_approval_denied(self):

        request = self.create_request()

        request.status = (
            CustodyAnchorRequest.Status.APPROVED
        )

        request.save(update_fields=["status"])

        with self.assertRaises(PermissionError):

            run_secure_anchor_review(
                self.admin,
                request.pk,
            )

    def test_invalid_identifier_denied(self):

        with self.assertRaises(ValueError):

            run_secure_anchor_review(
                self.admin,
                True,
            )

    def test_review_does_not_modify_request(self):

        request = self.create_request()

        before = (
            CustodyAnchorRequest.objects
            .filter(pk=request.pk)
            .values()
            .get()
        )

        run_secure_anchor_review(
            self.admin,
            request.pk,
        )

        after = (
            CustodyAnchorRequest.objects
            .filter(pk=request.pk)
            .values()
            .get()
        )

        self.assertEqual(before, after)

    def test_graph_contains_anchor_nodes(self):

        graph = build_pharma_agent(
            anchor_inspector=lambda identifier: {},
        )

        nodes = graph.get_graph().nodes

        self.assertIn("anchor_inspection", nodes)
        self.assertIn("anchor_decision", nodes)
        self.assertIn("intake", nodes)
        self.assertIn("human_review", nodes)
