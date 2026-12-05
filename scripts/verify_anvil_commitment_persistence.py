import hashlib
import json
import secrets
import sys
from pathlib import Path

from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]

ARTIFACT = (
    ROOT / "contracts/out/PharmaSovereignLedger.sol"
    / "PharmaSovereignLedger.json"
)

BASELINE = (
    ROOT / "contracts/deployments"
    / "anvil.commitment-test.local.json"
)

RPC_URL = "http://host.docker.internal:18545"
EXPECTED_CHAIN_ID = 31338


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def connect():

    w3 = Web3(
        Web3.HTTPProvider(
            RPC_URL,
            request_kwargs={"timeout": 30}
        )
    )

    require(
        w3.is_connected(),
        "Isolated Anvil unavailable"
    )

    require(
        w3.eth.chain_id == EXPECTED_CHAIN_ID,
        "Unsafe network: expected chain 31338"
    )

    artifact = json.loads(ARTIFACT.read_text())

    return w3, artifact


def capture(w3, contract, commitment, tx_hash):

    receipt = w3.eth.get_transaction_receipt(
        tx_hash
    )

    require(
        receipt["status"] == 1,
        "Anchor transaction failed"
    )

    require(
        receipt["to"] == contract.address,
        "Unexpected receipt destination"
    )

    token_id, timestamp, verifier, anchored = (
        contract.functions.commitments(
            commitment
        ).call()
    )

    events = (
        contract.events.CustodyAnchored()
        .process_receipt(receipt, errors=__import__(
            "web3.logs", fromlist=["DISCARD"]
        ).DISCARD)
    )

    require(
        len(events) == 1,
        "Expected one CustodyAnchored event"
    )

    event = events[0]["args"]

    require(
        event["commitmentHash"] == commitment,
        "Event commitment mismatch"
    )

    require(
        event["tokenId"] == token_id,
        "Event token mismatch"
    )

    require(
        anchored is True,
        "Commitment not anchored"
    )

    require(
        contract.functions.verifyCommitment(
            commitment
        ).call(),
        "Commitment verification failed"
    )

    require(
        token_id == int.from_bytes(
            commitment, "big"
        ),
        "Unexpected token identifier"
    )

    balance = contract.functions.balanceOf(
        verifier, token_id
    ).call()

    require(
        balance == 1,
        "ERC-1155 balance mismatch"
    )

    total = (
        contract.functions.totalAnchored().call()
    )

    require(
        total == 1,
        "Expected exactly one commitment"
    )

    return {
        "chain_id": w3.eth.chain_id,
        "genesis_hash": Web3.to_hex(
            w3.eth.get_block(0)["hash"]
        ),
        "contract_address": contract.address,
        "runtime_code_hash": Web3.to_hex(
            Web3.keccak(
                w3.eth.get_code(contract.address)
            )
        ),
        "commitment": Web3.to_hex(commitment),
        "token_id": token_id,
        "timestamp": timestamp,
        "verifier": verifier,
        "anchored": anchored,
        "total_anchored": total,
        "erc1155_balance": balance,
        "transaction_hash": Web3.to_hex(
            receipt["transactionHash"]
        ),
        "block_number": receipt["blockNumber"],
        "block_hash": Web3.to_hex(
            receipt["blockHash"]
        ),
        "gas_used": receipt["gasUsed"],
        "receipt_status": receipt["status"],
    }


def prepare():

    require(
        not BASELINE.exists(),
        "Baseline exists: do not redeploy"
    )

    w3, artifact = connect()

    require(
        len(w3.eth.accounts) > 0,
        "No Anvil development account"
    )

    administrator = w3.eth.accounts[0]

    factory = w3.eth.contract(
        abi=artifact["abi"],
        bytecode=artifact["bytecode"]["object"]
    )

    deploy_hash = factory.constructor(
        administrator
    ).transact({"from": administrator})

    deployment = (
        w3.eth.wait_for_transaction_receipt(
            deploy_hash
        )
    )

    require(
        deployment["status"] == 1,
        "Test deployment failed"
    )

    contract = w3.eth.contract(
        address=deployment["contractAddress"],
        abi=artifact["abi"]
    )

    print("[PASS] Isolated contract deployed")

    require(
        contract.functions.totalAnchored().call() == 0,
        "Initial counter must be zero"
    )

    payload = json.dumps(
        {
            "lot": "TEST-PERSISTENCE-001",
            "origin": "TEST-PHARMACY-A",
            "destination": "TEST-PHARMACY-B",
            "quantity": 20,
        },
        sort_keys=True,
        separators=(",", ":")
    ).encode()

    commitment = hashlib.sha256(
        secrets.token_bytes(32) + payload
    ).digest()

    tx_hash = (
        contract.functions.anchorCustodyCommitment(
            commitment
        ).transact({"from": administrator})
    )

    w3.eth.wait_for_transaction_receipt(
        tx_hash
    )

    result = capture(
        w3, contract, commitment, tx_hash
    )

    BASELINE.write_text(
        json.dumps(result, indent=2)
    )

    print(json.dumps(result, indent=2))
    print("[PASS] Real commitment anchored")
    print("[PASS] ERC-1155 certificate verified")
    print("[PASS] Commitment baseline saved")


def verify():

    w3, artifact = connect()

    require(
        BASELINE.is_file(),
        "Baseline missing"
    )

    expected = json.loads(
        BASELINE.read_text()
    )

    contract = w3.eth.contract(
        address=expected["contract_address"],
        abi=artifact["abi"]
    )

    commitment = bytes.fromhex(
        expected["commitment"][2:]
    )

    actual = capture(
        w3,
        contract,
        commitment,
        expected["transaction_hash"]
    )

    differences = {
        key: {
            "before": expected.get(key),
            "after": value
        }
        for key, value in actual.items()
        if expected.get(key) != value
    }

    require(
        not differences,
        json.dumps(differences, indent=2)
    )

    print(json.dumps(actual, indent=2))
    print("[PASS] Commitment restored")
    print("[PASS] Transaction receipt restored")
    print("[PASS] ERC-1155 balance preserved")


if __name__ == "__main__":

    if len(sys.argv) != 2:
        raise SystemExit(
            "Usage: prepare or verify"
        )

    if sys.argv[1] == "prepare":
        prepare()

    elif sys.argv[1] == "verify":
        verify()

    else:
        raise SystemExit("Unknown command")
