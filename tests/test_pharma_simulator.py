"""Reproducible pharmaceutical telemetry tests."""

import unittest
from datetime import datetime, timezone

from simulator.tunisian_simulator import (
    SCENARIOS,
    make_packets,
    make_scenario_packets,
    make_multi_batch_packets,
)

from security import verify_packet


class TestPharmaSimulator(unittest.TestCase):

    def packets(self, scenario, seed=42):

        return list(make_scenario_packets(
            batch_code="06130000123455|LOT-001",
            governorate="Tunis",
            scenario=scenario,
            seed=seed,
        ))

    def test_original_compatibility(self):

        self.assertEqual(
            len(list(make_packets())),
            60,
        )

    def test_all_scenarios(self):

        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario):

                self.assertEqual(
                    len(self.packets(scenario)),
                    60,
                )

    def test_reproducibility(self):

        for scenario in SCENARIOS:

            first = self.packets(scenario)
            second = self.packets(scenario)

            self.assertEqual(
                [p.SerializeToString() for p in first],
                [p.SerializeToString() for p in second],
            )

    def test_different_seeds(self):

        first = self.packets("normal", 42)
        second = self.packets("normal", 43)

        self.assertNotEqual(
            [p.value for p in first],
            [p.value for p in second],
        )

    def test_normal_temperature(self):

        self.assertTrue(all(
            2 <= p.value <= 8
            for p in self.packets("normal")
        ))

    def test_overheating(self):

        packets = self.packets("overheating")

        self.assertTrue(all(
            p.value > 8
            for p in packets[40:50]
        ))

    def test_freezing(self):

        packets = self.packets("freezing")

        self.assertTrue(all(
            p.value < 2
            for p in packets[40:50]
        ))

    def test_drift(self):

        packets = self.packets("drift")

        self.assertGreater(
            packets[49].value,
            packets[40].value,
        )

        self.assertGreater(
            packets[49].value,
            8,
        )

    def test_spike(self):

        packets = self.packets("spike")

        excursions = [
            p for p in packets
            if not 2 <= p.value <= 8
        ]

        self.assertEqual(len(excursions), 1)

    def test_stuck_sensor(self):

        packets = self.packets("stuck_sensor")

        self.assertEqual(
            {p.value for p in packets[40:50]},
            {5.0},
        )

    def test_hmac_signatures(self):

        for scenario in SCENARIOS:

            self.assertTrue(all(
                verify_packet(p)
                for p in self.packets(scenario)
            ))

    def test_tampered_packet(self):

        packet = self.packets("normal")[0]

        packet.value += 1

        self.assertFalse(verify_packet(packet))

    def test_five_minute_interval(self):

        packets = self.packets("normal")

        timestamps = [
            datetime.fromisoformat(p.iso_timestamp)
            for p in packets
        ]

        for first, second in zip(
            timestamps,
            timestamps[1:],
        ):

            self.assertEqual(
                (second - first).total_seconds(),
                300,
            )

    def test_multiple_batches(self):

        configurations = [
            {
                "batch_code": "06130000123455|LOT-001",
                "governorate": "Tunis",
                "scenario": "overheating",
            },
            {
                "batch_code": "06130000123455|LOT-002",
                "governorate": "Sfax",
                "scenario": "freezing",
            },
            {
                "batch_code": "06130000123455|LOT-003",
                "governorate": "Jendouba",
                "scenario": "normal",
            },
        ]

        packets = list(
            make_multi_batch_packets(configurations)
        )

        self.assertEqual(len(packets), 180)

        self.assertEqual(
            len({p.batch_code for p in packets}),
            3,
        )

        for config in configurations:

            subset = [
                p for p in packets
                if p.batch_code == config["batch_code"]
            ]

            self.assertEqual(len(subset), 60)

            self.assertTrue(all(
                p.governorate == config["governorate"]
                for p in subset
            ))

    def test_invalid_scenario(self):

        with self.assertRaises(ValueError):
            self.packets("UNKNOWN")


if __name__ == "__main__":
    unittest.main()
