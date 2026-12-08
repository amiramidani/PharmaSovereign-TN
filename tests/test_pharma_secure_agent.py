import json
import os
import unittest

from uuid import uuid4
from unittest.mock import patch

from agent.pharma_mcp_client import PharmaMCPClient


class TestSecureMCPClient(unittest.TestCase):

    def test_scope_forwarded(self):

        node = str(uuid4())

        client = PharmaMCPClient(
            allowed_node_ids=[node]
        )

        env = client.server_environment()

        self.assertEqual(
            json.loads(env["PHARMA_MCP_NODE_IDS"]),
            [node],
        )

    def test_empty_scope_preserved(self):

        client = PharmaMCPClient(
            allowed_node_ids=[]
        )

        self.assertEqual(
            client.server_environment()[
                "PHARMA_MCP_NODE_IDS"
            ],
            "[]",
        )

    def test_invalid_scope_rejected(self):

        with self.assertRaises(ValueError):

            PharmaMCPClient(
                allowed_node_ids=["invalid"]
            )

    def test_environment_not_mutated(self):

        before = dict(os.environ)

        client = PharmaMCPClient(
            allowed_node_ids=[str(uuid4())]
        )

        client.server_environment()

        self.assertEqual(
            dict(os.environ),
            before,
        )

    def test_scope_overrides_parent(self):

        node = str(uuid4())

        with patch.dict(
            os.environ,
            {"PHARMA_MCP_NODE_IDS": "[]"},
        ):

            client = PharmaMCPClient(
                allowed_node_ids=[node]
            )

            self.assertEqual(
                json.loads(
                    client.server_environment()[
                        "PHARMA_MCP_NODE_IDS"
                    ]
                ),
                [node],
            )
