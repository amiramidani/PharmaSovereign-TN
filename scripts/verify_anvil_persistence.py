import json
import sys
from pathlib import Path

from web3 import Web3

from contracts.pharma_blockchain_client import (
    PharmaBlockchainClient,
)

ROOT = Path(__file__).resolve().parents[1]

DEPLOYMENT = (
    ROOT
    / "contracts"
    / "deployments"
    / "anvil.local.json"
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def capture_state():

    metadata = json.loads(
        DEPLOYMENT.read_text()
    )

    client = PharmaBlockchainClient()

    w3 = client.w3
    contract = client.contract

    address = Web3.to_checksum_address(
        metadata["contract_address"]
    )

    administrator = Web3.to_checksum_address(
        metadata["administrator"]
    )

    receipt = w3.eth.get_transaction_receipt(
        metadata["deployment_tx_hash"]
    )

    require(
        receipt["status"] == 1,
        "Deployment receipt failed",
    )

    require(
        receipt["contractAddress"] == address,
        "Deployment address mismatch",
    )

    require(
        receipt["blockNumber"]
        == metadata["block_number"],
        "Deployment block mismatch",
    )

    require(
        receipt["gasUsed"] == metadata["gas_used"],
        "Deployment gas mismatch",
    )

    require(
        contract.functions.supportsInterface(
            bytes.fromhex("d9b67a26")
        ).call(),
        "ERC-1155 interface unavailable",
    )

    admin_role = (
        contract.functions.DEFAULT_ADMIN_ROLE().call()
    )

    anchor_role = (
        contract.functions.ANCHOR_ROLE().call()
    )

    require(
        contract.functions.hasRole(
            admin_role,
            administrator,
        ).call(),
        "Administrator role missing",
    )

    require(
        contract.functions.hasRole(
            anchor_role,
            administrator,
        ).call(),
        "Anchor role missing",
    )

    deployment_block = w3.eth.get_block(
        receipt["blockNumber"]
    )

    require(
        deployment_block["hash"]
        == receipt["blockHash"],
        "Deployment block hash mismatch",
    )

    state = {
        "chain_id": w3.eth.chain_id,
        "genesis_hash": Web3.to_hex(
            w3.eth.get_block(0)["hash"]
        ),
        "contract_address": address,
        "administrator": administrator,
        "runtime_code_hash": Web3.to_hex(
            Web3.keccak(w3.eth.get_code(address))
        ),
        "deployment_tx_hash": Web3.to_hex(
            receipt["transactionHash"]
        ),
        "deployment_block": receipt["blockNumber"],
        "deployment_block_hash": Web3.to_hex(
            receipt["blockHash"]
        ),
        "deployment_gas_used": receipt["gasUsed"],
        "total_anchored": (
            contract.functions.totalAnchored().call()
        ),
        "erc1155_supported": True,
        "administrator_role": True,
        "anchor_role": True,
    }

    return state


def main():

    current = capture_state()

    if len(sys.argv) == 2:

        expected = json.loads(
            Path(sys.argv[1]).read_text()
        )

        differences = {
            key: {
                "before": expected.get(key),
                "after": value,
            }
            for key, value in current.items()
            if expected.get(key) != value
        }

        if differences:
            print(
                json.dumps(differences, indent=2),
                file=sys.stderr,
            )
            raise RuntimeError(
                "Blockchain persistence mismatch"
            )

        print(
            "[PASS] Blockchain state restored",
            file=sys.stderr,
        )

    print(json.dumps(current, indent=2))


if __name__ == "__main__":
    main()
