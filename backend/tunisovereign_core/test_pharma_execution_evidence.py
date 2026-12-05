from datetime import timedelta

from django.test import SimpleTestCase
from django.utils import timezone

from tunisovereign_core.pharma_execution_evidence import (
    evaluate_thermal_evidence,
)


class TestPharmaThermalEvidence(SimpleTestCase):

    def setUp(self):

        self.now = timezone.now()

        self.previous = (
            self.now - timedelta(minutes=1)
        )

    def test_empty_history_denied(self):

        result = evaluate_thermal_evidence(
            [],
            self.now,
        )

        self.assertEqual(
            result,
            "INSUFFICIENT_HISTORY",
        )

    def test_single_reading_denied(self):

        result = evaluate_thermal_evidence(
            [(self.now, 5)],
            self.now,
        )

        self.assertEqual(
            result,
            "INSUFFICIENT_HISTORY",
        )

    def test_duplicate_timestamps_insufficient(self):

        result = evaluate_thermal_evidence(
            [(self.now, 5), (self.now, 6)],
            self.now,
        )

        self.assertEqual(
            result,
            "INSUFFICIENT_HISTORY",
        )

    def test_low_temperature_denied(self):

        result = evaluate_thermal_evidence(
            [(self.previous, 1.5), (self.now, 5)],
            self.now,
        )

        self.assertEqual(
            result,
            "THERMAL_EXCURSION",
        )

    def test_high_temperature_denied(self):

        result = evaluate_thermal_evidence(
            [(self.previous, 5), (self.now, 9)],
            self.now,
        )

        self.assertEqual(
            result,
            "THERMAL_EXCURSION",
        )

    def test_nonfinite_temperature_denied(self):

        for invalid in (
            float("nan"),
            float("inf"),
            float("-inf"),
        ):

            with self.subTest(value=invalid):

                result = evaluate_thermal_evidence(
                    [(self.now, invalid)],
                    self.now,
                )

                self.assertEqual(
                    result,
                    "INVALID_TELEMETRY",
                )

    def test_future_reading_denied(self):

        result = evaluate_thermal_evidence(
            [
                (
                    self.now + timedelta(hours=1),
                    5,
                )
            ],
            self.now,
        )

        self.assertEqual(
            result,
            "INVALID_TELEMETRY",
        )

    def test_stale_history_denied(self):

        result = evaluate_thermal_evidence(
            [
                (self.now - timedelta(days=2), 5),
                (self.now - timedelta(days=1), 6),
            ],
            self.now,
        )

        self.assertEqual(
            result,
            "STALE_TELEMETRY",
        )

    def test_valid_preliminary_temperature(self):

        result = evaluate_thermal_evidence(
            [
                (self.previous, 2),
                (self.now, 8),
            ],
            self.now,
        )

        self.assertEqual(
            result,
            "PRELIMINARY_CHECK_PASSED",
        )
