from django.test import SimpleTestCase

from tunisovereign_core.pharma_anchor_serializers import (
    AnchorRequestCreateSerializer,
    AnchorEmptyActionSerializer,
    AnchorRequestReadSerializer,
)


class TestPharmaAnchorSerializers(SimpleTestCase):

    def valid_data(self):

        return {
            "transfer_id": 1,
            "agent_execution_id": 2,
        }

    def test_valid_request(self):

        serializer = AnchorRequestCreateSerializer(
            data=self.valid_data()
        )

        self.assertTrue(
            serializer.is_valid(),
            serializer.errors,
        )

        self.assertEqual(
            serializer.validated_data,
            self.valid_data(),
        )

    def test_missing_transfer_denied(self):

        serializer = AnchorRequestCreateSerializer(
            data={"agent_execution_id": 2}
        )

        self.assertFalse(
            serializer.is_valid()
        )

    def test_missing_execution_denied(self):

        serializer = AnchorRequestCreateSerializer(
            data={"transfer_id": 1}
        )

        self.assertFalse(
            serializer.is_valid()
        )

    def test_nonpositive_identifiers_denied(self):

        for value in (0, -1, -100):

            with self.subTest(value=value):

                data = self.valid_data()

                data["transfer_id"] = value

                serializer = (
                    AnchorRequestCreateSerializer(
                        data=data
                    )
                )

                self.assertFalse(
                    serializer.is_valid()
                )

    def test_boolean_identifiers_denied(self):

        for value in (True, False):

            data = self.valid_data()

            data["transfer_id"] = value

            serializer = (
                AnchorRequestCreateSerializer(
                    data=data
                )
            )

            self.assertFalse(
                serializer.is_valid()
            )

    def test_string_identifiers_denied(self):

        data = self.valid_data()

        data["transfer_id"] = "1"

        serializer = AnchorRequestCreateSerializer(
            data=data
        )

        self.assertFalse(
            serializer.is_valid()
        )

    def test_decimal_identifiers_denied(self):

        data = self.valid_data()

        data["transfer_id"] = 1.5

        serializer = AnchorRequestCreateSerializer(
            data=data
        )

        self.assertFalse(
            serializer.is_valid()
        )

    def test_unknown_field_denied(self):

        data = self.valid_data()

        data["unexpected"] = "value"

        serializer = AnchorRequestCreateSerializer(
            data=data
        )

        self.assertFalse(
            serializer.is_valid()
        )

    def test_server_controlled_fields_denied(self):

        forbidden = {
            "status": "ANCHORED",
            "approved_by_id": 1,
            "commitment_hash": "0x1234",
            "tx_hash": "0x1234",
            "chain_id": 31337,
            "contract_address": "0x1234",
            "approved_at": "2026-12-05",
        }

        for field, value in forbidden.items():

            with self.subTest(field=field):

                data = self.valid_data()

                data[field] = value

                serializer = (
                    AnchorRequestCreateSerializer(
                        data=data
                    )
                )

                self.assertFalse(
                    serializer.is_valid()
                )

    def test_empty_action_accepted(self):

        serializer = AnchorEmptyActionSerializer(
            data={}
        )

        self.assertTrue(
            serializer.is_valid(),
            serializer.errors,
        )

    def test_action_payload_injection_denied(self):

        for field in (
            "approved",
            "role",
            "tx_hash",
            "execution_allowed",
            "action",
            "resume",
            "private_material",
        ):

            with self.subTest(field=field):

                serializer = AnchorEmptyActionSerializer(
                    data={field: True}
                )

                self.assertFalse(
                    serializer.is_valid()
                )

    def test_read_serializer_has_no_writable_fields(self):

        serializer = AnchorRequestReadSerializer()

        for name, field in serializer.fields.items():

            with self.subTest(field=name):

                self.assertTrue(
                    field.read_only
                )

        for forbidden in (
            "private_material",
            "witness",
            "salt",
            "secret",
            "private_key",
        ):

            self.assertNotIn(
                forbidden,
                serializer.fields,
            )
