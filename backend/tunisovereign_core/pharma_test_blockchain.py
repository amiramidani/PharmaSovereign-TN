"""
Isolated Anvil client for integration tests only.

Never use this client in application execution paths.
"""

import json
import os

from django.db import connection
from web3 import Web3

from contracts.pharma_blockchain_client import (
    PharmaBlockchainClient,
    ARTIFACT,
    ROOT,
)


class IsolatedPharmaBlockchainClient(
    PharmaBlockchainClient
):

    def __init__(self):

        with connection.cursor() as cursor:

            cursor.execute("SELECT current_database()")

            database = cursor.fetchone()[0]

        if database != "test_tunisovereign_db":
            raise RuntimeError(
                "Isolated Django test database required"
            )

        if os.environ.get("PHARMA_ISOLATED_TEST_RPC", "http://host.docker.internal:18545") not in {"http://host.docker.internal:18545", "http://host.docker.internal:18548"}:
            raise RuntimeError("Only dedicated test endpoints allowed")

        self.w3 = Web3(
            Web3.HTTPProvider(
                os.environ.get("PHARMA_ISOLATED_TEST_RPC", "http://host.docker.internal:18545"),
                request_kwargs={"timeout": 30},
            )
        )

        if not self.w3.is_connected():
            raise ConnectionError(
                "Isolated Anvil unavailable"
            )

        if self.w3.eth.chain_id != 31338:
            raise RuntimeError(
                "Only isolated chain 31338 allowed"
            )

        metadata_path = (
            ROOT
            / "contracts/deployments"
            / "anvil.commitment-test.local.json"
        )

        metadata = json.loads(
            metadata_path.read_text()
        )

        artifact = json.loads(
            ARTIFACT.read_text()
        )

        if metadata["chain_id"] != 31338:
            raise RuntimeError(
                "Invalid test metadata"
            )

        genesis = Web3.to_hex(
            self.w3.eth.get_block(0)["hash"]
        )

        if genesis != metadata["genesis_hash"]:
            raise RuntimeError(
                "Isolated blockchain genesis mismatch"
            )

        self.address = Web3.to_checksum_address(
            metadata["contract_address"]
        )

        self.sender = Web3.to_checksum_address(
            metadata["verifier"]
        )

        code = self.w3.eth.get_code(
            self.address
        )

        if not code:
            raise RuntimeError(
                "Test contract not deployed"
            )

        if Web3.to_hex(
            Web3.keccak(code)
        ) != metadata["runtime_code_hash"]:

            raise RuntimeError(
                "Test contract bytecode mismatch"
            )

        self.contract = self.w3.eth.contract(
            address=self.address,
            abi=artifact["abi"],
        )

        role = (
            self.contract.functions
            .ANCHOR_ROLE().call()
        )

        if not self.contract.functions.hasRole(
            role,
            self.sender,
        ).call():

            raise PermissionError(
                "Test anchor role missing"
            )
