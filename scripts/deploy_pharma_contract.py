import hashlib
import json
from pathlib import Path

from web3 import Web3


ROOT = Path(__file__).resolve().parents[1]

RPC_URL = "http://anvil-blockchain:8545"

ARTIFACT = (
    ROOT / "contracts" / "out"
    / "PharmaSovereignLedger.sol"
    / "PharmaSovereignLedger.json"
)

DEPLOYMENT = (
    ROOT / "contracts" / "deployments"
    / "anvil.local.json"
)


def deploy():

    w3 = Web3(
        Web3.HTTPProvider(
            RPC_URL,
            request_kwargs={"timeout": 30},
        )
    )

    if not w3.is_connected():
        raise ConnectionError("Anvil unavailable")

    if w3.eth.chain_id != 31337:
        raise RuntimeError("Only local Anvil allowed")

    print("[PASS] Local blockchain verified")

    artifact = json.loads(ARTIFACT.read_text())

    abi = artifact["abi"]
    bytecode = artifact["bytecode"]["object"]

    fingerprint = hashlib.sha256(
        bytecode.encode()
    ).hexdigest()

    genesis = Web3.to_hex(
        w3.eth.get_block(0)["hash"]
    )

    if DEPLOYMENT.exists():

        metadata = json.loads(
            DEPLOYMENT.read_text()
        )

        if (
            metadata["chain_id"] != 31337
            or metadata["genesis_hash"] != genesis
            or metadata["artifact_sha256"] != fingerprint
        ):
            raise RuntimeError(
                "Existing deployment does not match"
            )

        address = Web3.to_checksum_address(
            metadata["contract_address"]
        )

        receipt = w3.eth.get_transaction_receipt(
            metadata["deployment_tx_hash"]
        )

        if (
            receipt["status"] != 1
            or receipt["contractAddress"] != address
            or not w3.eth.get_code(address)
        ):
            raise RuntimeError(
                "Previous deployment unavailable"
            )

        if Web3.to_hex(
            Web3.keccak(w3.eth.get_code(address))
        ) != metadata["runtime_code_hash"]:

            raise RuntimeError(
                "Deployed bytecode mismatch"
            )

        administrator = metadata["administrator"]

        print("[PASS] Existing deployment reused")

    else:

        accounts = w3.eth.accounts

        if not accounts:
            raise RuntimeError("No Anvil accounts")

        administrator = accounts[0]

        factory = w3.eth.contract(
            abi=abi,
            bytecode=bytecode,
        )

        tx_hash = factory.constructor(
            administrator
        ).transact({
            "from": administrator,
        })

        print(
            "Deployment transaction:",
            Web3.to_hex(tx_hash),
        )

        receipt = w3.eth.wait_for_transaction_receipt(
            tx_hash,
            timeout=120,
        )

        if receipt["status"] != 1:
            raise RuntimeError("Deployment failed")

        address = receipt["contractAddress"]

        assert address
        assert w3.eth.get_code(address)

        metadata = {
            "contract": "PharmaSovereignLedger",
            "network": "anvil-local",
            "chain_id": w3.eth.chain_id,
            "genesis_hash": genesis,
            "contract_address": address,
            "administrator": administrator,
            "deployment_tx_hash": Web3.to_hex(tx_hash),
            "block_number": receipt["blockNumber"],
            "gas_used": receipt["gasUsed"],
            "artifact_sha256": fingerprint,
            "runtime_code_hash": Web3.to_hex(
                Web3.keccak(w3.eth.get_code(address))
            ),
        }

        print("[PASS] Real deployment transaction mined")

    contract = w3.eth.contract(
        address=address,
        abi=abi,
    )

    assert contract.functions.supportsInterface(
        bytes.fromhex("d9b67a26")
    ).call()

    print("[PASS] ERC-1155 interface verified")

    assert contract.functions.hasRole(
        contract.functions.DEFAULT_ADMIN_ROLE().call(),
        administrator,
    ).call()

    assert contract.functions.hasRole(
        contract.functions.ANCHOR_ROLE().call(),
        administrator,
    ).call()

    print("[PASS] Administrator role verified")
    print("[PASS] Anchor role verified")

    total = contract.functions.totalAnchored().call()

    print("Total anchored commitments:", total)

    if not DEPLOYMENT.exists():

        assert total == 0

        DEPLOYMENT.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary = DEPLOYMENT.with_suffix(".tmp")

        temporary.write_text(
            json.dumps(metadata, indent=2) + "\n"
        )

        temporary.replace(DEPLOYMENT)

    print("[PASS] Deployment metadata available")

    print(json.dumps(metadata, indent=2))

    return metadata


if __name__ == "__main__":
    deploy()
