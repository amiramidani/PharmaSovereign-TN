from unittest.mock import patch

from django.test import SimpleTestCase

from tunisovereign_core.pharma_execution_gate import (
    ExecutionBlocked,
    require_execution_evidence,
)


class TestPharmaExecutionGate(SimpleTestCase):

    def setUp(self):

        self.user = object()

        self.evidence = {
            "transfer_id": 1,
            "execution_allowed": True,
            "expired": False,
            "location_valid": True,
            "thermal_status": "VERIFIED",
            "provenance": "VERIFIED",
            "provenance_verified": True,
            "authenticity_verified": True,
            "quantity_verified": True,
            "blocking_reasons": [],
        }

    def evaluate(self, changes=None):

        evidence = dict(self.evidence)

        evidence.update(changes or {})

        with patch(
            "tunisovereign_core.pharma_execution_gate."
            "inspect_execution_evidence",
            return_value=evidence,
        ):

            return require_execution_evidence(
                self.user,
                1,
            )

    def test_unknown_provenance_denied(self):

        with self.assertRaises(ExecutionBlocked):
            self.evaluate({
                "provenance": "UNKNOWN",
            })

    def test_synthetic_provenance_denied(self):

        with self.assertRaises(ExecutionBlocked):
            self.evaluate({
                "provenance": "SYNTHETIC",
            })

    def test_missing_authenticity_denied(self):

        with self.assertRaises(ExecutionBlocked):
            self.evaluate({
                "authenticity_verified": False,
            })

    def test_missing_quantity_denied(self):

        with self.assertRaises(ExecutionBlocked):
            self.evaluate({
                "quantity_verified": False,
            })

    def test_expired_medicine_denied(self):

        with self.assertRaises(ExecutionBlocked):
            self.evaluate({
                "expired": True,
            })

    def test_wrong_location_denied(self):

        with self.assertRaises(ExecutionBlocked):
            self.evaluate({
                "location_valid": False,
            })

    def test_preliminary_thermal_check_denied(self):

        with self.assertRaises(ExecutionBlocked):
            self.evaluate({
                "thermal_status":
                    "PRELIMINARY_CHECK_PASSED",
            })

    def test_explicit_execution_refusal(self):

        with self.assertRaises(ExecutionBlocked):
            self.evaluate({
                "execution_allowed": False,
            })

    def test_unresolved_restrictions_denied(self):

        with self.assertRaises(ExecutionBlocked):
            self.evaluate({
                "blocking_reasons": [
                    "INSUFFICIENT_HISTORY",
                ],
            })

    def test_wrong_transfer_denied(self):

        with self.assertRaises(ExecutionBlocked):
            self.evaluate({
                "transfer_id": 2,
            })

    def test_missing_fields_denied(self):

        for field in self.evidence:

            with self.subTest(field=field):

                incomplete = dict(self.evidence)

                incomplete.pop(field)

                with patch(
                    "tunisovereign_core."
                    "pharma_execution_gate."
                    "inspect_execution_evidence",
                    return_value=incomplete,
                ):

                    with self.assertRaises(
                        ExecutionBlocked
                    ):

                        require_execution_evidence(
                            self.user,
                            1,
                        )

    def test_complete_mock_evidence_passes(self):

        result = self.evaluate()

        self.assertEqual(
            result,
            self.evidence,
        )
