from django.test import TransactionTestCase

from agent.pharma_checkpoint import (
    pharma_checkpoint_store,
    initialize_checkpoint_store,
    anchor_thread_id,
)

from agent.pharma_secure_agent import (
    run_persistent_anchor_review,
)

from tunisovereign_core.models import (
    StakeholderUser,
    CustodyAnchorRequest,
)

from tunisovereign_core.test_pharma_anchor_binding import (
    TestPharmaAnchorBinding,
)


class TestPharmaCheckpoint(TransactionTestCase):

    execution = TestPharmaAnchorBinding.execution
    prepare = TestPharmaAnchorBinding.prepare

    def setUp(self):

        TestPharmaAnchorBinding.setUp(self)

        initialize_checkpoint_store()

    def create_request(self):

        return self.prepare({
            "intent": "REQUEST_TRANSFER",
            "transfer_id": self.transfer.pk,
        })

    def config(self, request):

        return {
            "configurable": {
                "thread_id": anchor_thread_id(
                    self.admin.pk,
                    request.pk,
                ),
            },
        }

    def test_checkpoint_survives_new_connection(self):

        request = self.create_request()

        result = run_persistent_anchor_review(
            self.admin,
            request.pk,
        )

        self.assertEqual(
            result["anchor_route"],
            "awaiting_approval",
        )

        self.assertFalse(result["action_executed"])

        with pharma_checkpoint_store() as saver:

            saved = saver.get_tuple(
                self.config(request)
            )

            self.assertIsNotNone(saved)

            state = saved.checkpoint["channel_values"]

            self.assertEqual(
                state["anchor_request_id"],
                request.pk,
            )

            self.assertEqual(
                state["anchor_route"],
                "awaiting_approval",
            )

            self.assertFalse(
                state["action_executed"]
            )

    def test_reexecution_reads_current_database_status(self):

        request = self.create_request()

        first = run_persistent_anchor_review(
            self.admin,
            request.pk,
        )

        self.assertEqual(
            first["anchor_route"],
            "awaiting_approval",
        )

        request.status = (
            CustodyAnchorRequest.Status.REJECTED
        )

        request.save(update_fields=["status"])

        second = run_persistent_anchor_review(
            self.admin,
            request.pk,
        )

        self.assertEqual(
            second["anchor_route"],
            "blocked",
        )

        self.assertFalse(second["action_executed"])

    def test_unauthorized_user_cannot_resume(self):

        request = self.create_request()

        run_persistent_anchor_review(
            self.admin,
            request.pk,
        )

        user = StakeholderUser.objects.create_user(
            username="checkpoint_pharmacist",
            role="PHARMACIST",
        )

        with self.assertRaises(PermissionError):

            run_persistent_anchor_review(
                user,
                request.pk,
            )

    def test_revoked_administrator_cannot_resume(self):

        request = self.create_request()

        run_persistent_anchor_review(
            self.admin,
            request.pk,
        )

        self.admin.is_active = False

        self.admin.save(
            update_fields=["is_active"]
        )

        with self.assertRaises(PermissionError):

            run_persistent_anchor_review(
                self.admin,
                request.pk,
            )

    def test_thread_isolation(self):

        self.assertNotEqual(
            anchor_thread_id(1, 2),
            anchor_thread_id(2, 2),
        )

        self.assertNotEqual(
            anchor_thread_id(1, 2),
            anchor_thread_id(1, 3),
        )

    def test_invalid_thread_identity(self):

        for invalid in (None, True, "1", 0, -1):

            with self.assertRaises(ValueError):

                anchor_thread_id(invalid, 1)
