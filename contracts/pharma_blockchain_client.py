import hashlib
import json
import re
from pathlib import Path

from web3 import Web3


ROOT = Path(__file__).resolve().parents[1]

RPC_URL = "http://anvil-blockchain:8545"

DEPLOYMENT = (
    ROOT / "contracts" / "deployments"
    / "anvil.local.json"
)

ARTIFACT = (
    ROOT / "contracts" / "out"
    / "PharmaSovereignLedger.sol"
    / "PharmaSovereignLedger.json"
)


def validate_commitment(value):

    if not isinstance(value, str):
        raise ValueError("Invalid commitment type")

    if not re.fullmatch(r"0x[0-9a-fA-F]{64}", value):
        raise ValueError("Invalid commitment format")

    raw = bytes.fromhex(value[2:])

    if raw == bytes(32):
        raise ValueError("Zero commitment forbidden")

    return raw


def verify_opening(commitment, private_material):

    expected = validate_commitment(commitment)

    witness = private_material["witness"]
    salt = private_material["salt"]

    if (
        not isinstance(salt, str)
        or not re.fullmatch(r"[0-9a-f]{64}", salt)
    ):
        raise ValueError("Invalid salt")

    payload = json.dumps(
        {
            "witness": witness,
            "salt": salt,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    actual = hashlib.sha256(
        payload.encode("utf-8")
    ).digest()

    import hmac

    return hmac.compare_digest(expected, actual)


class PharmaBlockchainClient:

    def __init__(self):

        self.w3 = Web3(
            Web3.HTTPProvider(
                RPC_URL,
                request_kwargs={"timeout": 30},
            )
        )

        if not self.w3.is_connected():
            raise ConnectionError("Anvil unavailable")

        if self.w3.eth.chain_id != 31337:
            raise RuntimeError("Only local Anvil allowed")

        metadata = json.loads(
            DEPLOYMENT.read_text()
        )

        artifact = json.loads(
            ARTIFACT.read_text()
        )

        if metadata["chain_id"] != 31337:
            raise RuntimeError("Invalid deployment network")

        genesis = Web3.to_hex(
            self.w3.eth.get_block(0)["hash"]
        )

        if metadata["genesis_hash"] != genesis:
            raise RuntimeError("Blockchain mismatch")

        fingerprint = hashlib.sha256(
            artifact["bytecode"]["object"].encode()
        ).hexdigest()

        if fingerprint != metadata["artifact_sha256"]:
            raise RuntimeError("Artifact mismatch")

        self.address = Web3.to_checksum_address(
            metadata["contract_address"]
        )

        self.sender = Web3.to_checksum_address(
            metadata["administrator"]
        )

        code = self.w3.eth.get_code(self.address)

        if not code:
            raise RuntimeError("Contract not deployed")

        if Web3.to_hex(
            Web3.keccak(code)
        ) != metadata["runtime_code_hash"]:
            raise RuntimeError("Runtime bytecode mismatch")

        self.contract = self.w3.eth.contract(
            address=self.address,
            abi=artifact["abi"],
        )

    def is_anchored(self, commitment):

        raw = validate_commitment(commitment)

        return self.contract.functions.verifyCommitment(
            raw
        ).call()

    def submit_anchor(self, commitment):

        raw = validate_commitment(commitment)

        role = self.contract.functions.ANCHOR_ROLE().call()

        if not self.contract.functions.hasRole(
            role,
            self.sender,
        ).call():
            raise PermissionError("Anchor role missing")

        if self.is_anchored(commitment):
            raise ValueError("Commitment already anchored")

        tx_hash = (
            self.contract.functions
            .anchorCustodyCommitment(raw)
            .transact({"from": self.sender})
        )

        return Web3.to_hex(tx_hash)


    def anchor(self, commitment):

        """Compatibility wrapper for synchronous anchoring."""

        tx_hash = self.submit_anchor(commitment)

        return self.verify_receipt(
            commitment,
            tx_hash,
        )

    def recover_anchor(self, commitment):

        raw = validate_commitment(commitment)

        if not self.is_anchored(commitment):
            return None

        events = self.contract.events.CustodyAnchored().get_logs(
            from_block=0,
            to_block="latest",
            argument_filters={
                "commitmentHash": raw,
            },
        )

        if len(events) != 1:
            raise RuntimeError(
                "Expected exactly one custody anchor event"
            )

        event = events[0]

        if event.get("removed", False):
            raise RuntimeError("Removed blockchain event")

        tx_hash = Web3.to_hex(
            event["transactionHash"]
        )

        result = self.verify_receipt(
            commitment,
            tx_hash,
        )

        if result["is_verified_on_chain"] is not True:
            raise RuntimeError(
                "Recovered receipt is not verified"
            )

        if result["tx_hash"] != tx_hash:
            raise RuntimeError(
                "Recovered transaction mismatch"
            )

        return result

    def verify_receipt(self, commitment, tx_hash):

        raw = validate_commitment(commitment)

        receipt = self.w3.eth.wait_for_transaction_receipt(
            tx_hash,
            timeout=120,
        )

        if receipt["status"] != 1:
            raise RuntimeError("Transaction reverted")

        if receipt["to"] != self.address:
            raise RuntimeError("Invalid receipt destination")

        tx = self.w3.eth.get_transaction(tx_hash)

        if tx["to"] != self.address:
            raise RuntimeError("Invalid transaction destination")

        function, arguments = (
            self.contract.decode_function_input(
                tx["input"]
            )
        )

        if function.fn_name != "anchorCustodyCommitment":
            raise RuntimeError("Unexpected transaction function")

        if arguments["commitmentHash"] != raw:
            raise RuntimeError("Transaction commitment mismatch")

        events = [
            self.contract.events.CustodyAnchored()
            .process_log(log)

            for log in receipt["logs"]

            if log["address"] == self.address
            and log["topics"]
            and log["topics"][0] == Web3.keccak(
                text="CustodyAnchored(bytes32,uint256,address,uint256)"
            )
        ]

        if len(events) != 1:
            raise RuntimeError("Invalid custody event count")

        event = events[0]["args"]

        if event["commitmentHash"] != raw:
            raise RuntimeError("Commitment event mismatch")

        token_id = int.from_bytes(raw, "big")

        if event["tokenId"] != token_id:
            raise RuntimeError("Token ID mismatch")

        if event["verifier"] != tx["from"]:
            raise RuntimeError("Verifier mismatch")

        if not self.is_anchored(commitment):
            raise RuntimeError("Commitment not registered")

        record = self.contract.functions.commitments(
            raw
        ).call()

        if (
            record[0] != token_id
            or record[1] != event["timestamp"]
            or record[2] != event["verifier"]
            or not record[3]
        ):
            raise RuntimeError("On-chain record mismatch")

        balance = self.contract.functions.balanceOf(
            event["verifier"],
            token_id,
        ).call()

        if balance != 1:
            raise RuntimeError("Certificate balance mismatch")

        return {
            "commitment_hash": Web3.to_hex(raw),
            "tx_hash": Web3.to_hex(receipt["transactionHash"]),
            "block_number": receipt["blockNumber"],
            "contract_address": self.address,
            "chain_id": self.w3.eth.chain_id,
            "network_name": "Foundry-Anvil-Local",
            "gas_used": receipt["gasUsed"],
            "token_id": str(token_id),
            "status": "ANCHORED",
            "is_verified_on_chain": True,
            "zk_proof_generated": False,
        }
