import os
import secrets

from unittest.mock import patch

from django.test import TransactionTestCase

from agent.pharma_secure_agent import (
    decide_secure_anchor_request,
)

from tunisovereign_core.models import (
    StakeholderUser,
    OnChainZKReceipt,
)

from tunisovereign_core.pharma_anchor_service import (
    rebuild_approved_commitment,
)

from tunisovereign_core.pharma_submission_service import (
    reserve_anchor_submission,
)

from tunisovereign_core.pharma_transaction_service import (
    persist_submission_hash,
    validate_transaction_hash,
)

from tunisovereign_core.test_pharma_anchor_binding import (
    TestPharmaAnchorBinding,
)


class TestPharmaTransaction(TransactionTestCase):

    execution = TestPharmaAnchorBinding.execution
    prepare = TestPharmaAnchorBinding.prepare

    def setUp(self):

        TestPharmaAnchorBinding.setUp(self)

        environment = patch.dict(
            os.environ,
            {
                "PHARMA_COMMITMENT_SECRET":
                secrets.token_hex(32)
            },
        )

        environment.start()
        self.addCleanup(environment.stop)

        self.tx_hash = "0x" + "ab" * 32
        self.address = "0x" + "11" * 20

    def create_approved_request(self):

        request = self.prepare({
            "intent": "REQUEST_TRANSFER",
            "transfer_id": self.transfer.pk,
        })

        decide_secure_anchor_request(
            self.admin,
            request.pk,
            "APPROVE",
        )

        request.refresh_from_db()

        return request

    def create_reserved_request(self):

        request = self.create_approved_request()

        # Test-only isolation of the pharmaceutical gate.
        # No real pharmaceutical evidence is certified.

        with patch(
            "tunisovereign_core.pharma_submission_service."
            "require_execution_evidence",
            return_value={"execution_allowed": True},
        ):

            result = reserve_anchor_submission(
                self.admin,
                request.pk,
            )

        self.assertTrue(result["reserved"])

        request.refresh_from_db()

        return request

    def persist(self, request, **changes):

        values = {
            "commitment": rebuild_approved_commitment(
                request
            ),
            "tx_hash": self.tx_hash,
            "chain_id": 31338,
            "contract_address": self.address,
        }

        values.update(changes)

        return persist_submission_hash(
            self.admin,
            request.pk,
            **values,
        )

    def test_hash_persisted_durably(self):

        request = self.create_reserved_request()

        result = self.persist(request)

        request.refresh_from_db()

        self.assertTrue(result["created"])

        self.assertEqual(
            request.tx_hash,
            self.tx_hash,
        )

        self.assertEqual(request.chain_id, 31338)

        self.assertEqual(
            request.contract_address,
            self.address,
        )

        self.assertEqual(
            request.status,
            "SUBMITTED",
        )

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )

    def test_repeated_hash_is_idempotent(self):

        request = self.create_reserved_request()

        first = self.persist(request)
        second = self.persist(request)

        self.assertTrue(first["created"])
        self.assertFalse(second["created"])

        self.assertEqual(
            first["tx_hash"],
            second["tx_hash"],
        )

    def test_conflicting_hash_denied(self):

        request = self.create_reserved_request()

        self.persist(request)

        with self.assertRaises(ValueError):

            self.persist(
                request,
                tx_hash="0x" + "cd" * 32,
            )

        request.refresh_from_db()

        self.assertEqual(
            request.tx_hash,
            self.tx_hash,
        )

    def test_wrong_chain_denied(self):

        request = self.create_reserved_request()

        self.persist(request)

        with self.assertRaises(ValueError):

            self.persist(
                request,
                chain_id=31337,
            )

    def test_wrong_contract_denied(self):

        request = self.create_reserved_request()

        self.persist(request)

        with self.assertRaises(ValueError):

            self.persist(
                request,
                contract_address="0x" + "22" * 20,
            )

    def test_wrong_commitment_denied(self):

        request = self.create_reserved_request()

        with self.assertRaises(ValueError):

            self.persist(
                request,
                commitment="0x" + "ff" * 32,
            )

        request.refresh_from_db()

        self.assertIsNone(request.tx_hash)

    def test_approved_without_reservation_denied(self):

        request = self.create_approved_request()

        with self.assertRaises(PermissionError):

            self.persist(request)

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "APPROVED",
        )

        self.assertIsNone(request.tx_hash)

    def test_unauthorized_user_denied(self):

        request = self.create_reserved_request()

        user = StakeholderUser.objects.create_user(
            username="transaction_pharmacist",
            role="PHARMACIST",
        )

        with self.assertRaises(PermissionError):

            persist_submission_hash(
                user,
                request.pk,
                commitment=rebuild_approved_commitment(
                    request
                ),
                tx_hash=self.tx_hash,
                chain_id=31338,
                contract_address=self.address,
            )

    def test_invalid_transaction_hashes_denied(self):

        for value in (
            None,
            True,
            "",
            "0x1234",
            "0x" + "zz" * 32,
            "0x" + "00" * 32,
        ):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    validate_transaction_hash(value)

    def test_invalid_network_identity_denied(self):

        request = self.create_reserved_request()

        for chain in (None, True, -1, 0, "31338"):

            with self.subTest(chain=chain):

                with self.assertRaises(ValueError):

                    self.persist(
                        request,
                        chain_id=chain,
                    )

    def test_invalid_contract_denied(self):

        request = self.create_reserved_request()

        for address in (
            None,
            "invalid",
            "0x" + "00" * 20,
        ):

            with self.subTest(address=address):

                with self.assertRaises(ValueError):

                    self.persist(
                        request,
                        contract_address=address,
                    )

    def test_no_receipt_created_before_confirmation(self):

        request = self.create_reserved_request()

        self.persist(request)

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "SUBMITTED",
        )

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )
