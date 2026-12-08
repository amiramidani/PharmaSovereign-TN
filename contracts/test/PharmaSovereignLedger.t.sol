// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {
    PharmaSovereignLedger
} from "../PharmaSovereignLedger.sol";

import {
    ERC1155Holder
} from "@openzeppelin/contracts/token/ERC1155/utils/ERC1155Holder.sol";

contract UnauthorizedCaller {

    function anchor(
        PharmaSovereignLedger ledger,
        bytes32 commitment
    ) external {
        ledger.anchorCustodyCommitment(commitment);
    }
}

contract ReentrantReceiver is ERC1155Holder {

    PharmaSovereignLedger public ledger;
    bool public attempted;
    bool public blocked;

    constructor(PharmaSovereignLedger target) {
        ledger = target;
    }

    function start(bytes32 commitment) external {
        ledger.anchorCustodyCommitment(commitment);
    }

    function onERC1155Received(
        address,
        address,
        uint256,
        uint256,
        bytes memory
    ) public override returns (bytes4) {

        if (!attempted) {

            attempted = true;

            try ledger.anchorCustodyCommitment(
                keccak256("nested-commitment")
            ) returns (uint256) {

                blocked = false;

            } catch {

                blocked = true;
            }
        }

        return this.onERC1155Received.selector;
    }
}

contract PharmaSovereignLedgerTest is ERC1155Holder {

    PharmaSovereignLedger internal ledger;

    bytes32 internal constant H1 =
        keccak256("pharma-custody-test-1");

    bytes32 internal constant H2 =
        keccak256("pharma-custody-test-2");

    function setUp() public {

        ledger = new PharmaSovereignLedger(
            address(this)
        );
    }

    function testDeploymentRoles() public view {

        require(
            ledger.hasRole(
                ledger.DEFAULT_ADMIN_ROLE(),
                address(this)
            ),
            "Missing administrator role"
        );

        require(
            ledger.hasRole(
                ledger.ANCHOR_ROLE(),
                address(this)
            ),
            "Missing anchor role"
        );

        require(ledger.totalAnchored() == 0);
    }

    function testERC1155Interface() public view {

        require(
            ledger.supportsInterface(0xd9b67a26)
        );

        require(
            ledger.supportsInterface(0x01ffc9a7)
        );
    }

    function testAnchorCommitment() public {

        uint256 id =
            ledger.anchorCustodyCommitment(H1);

        require(id == uint256(H1));

        require(
            ledger.balanceOf(address(this), id) == 1
        );

        require(ledger.totalAnchored() == 1);
    }

    function testVerifyCommitment() public {

        require(!ledger.verifyCommitment(H1));

        ledger.anchorCustodyCommitment(H1);

        require(ledger.verifyCommitment(H1));

        (
            uint256 tokenId,
            uint256 timestamp,
            address verifier,
            bool anchored
        ) = ledger.commitments(H1);

        require(tokenId == uint256(H1));
        require(timestamp == block.timestamp);
        require(verifier == address(this));
        require(anchored);
    }

    function testDuplicateRejected() public {

        ledger.anchorCustodyCommitment(H1);

        try ledger.anchorCustodyCommitment(H1)
            returns (uint256) {

            revert("Duplicate accepted");

        } catch {

            require(ledger.totalAnchored() == 1);
        }
    }

    function testZeroCommitmentRejected() public {

        try ledger.anchorCustodyCommitment(bytes32(0))
            returns (uint256) {

            revert("Zero commitment accepted");

        } catch {

            require(ledger.totalAnchored() == 0);
        }
    }

    function testUnauthorizedAnchorRejected() public {

        UnauthorizedCaller caller =
            new UnauthorizedCaller();

        try caller.anchor(ledger, H1) {

            revert("Unauthorized anchor");

        } catch {

            require(!ledger.verifyCommitment(H1));
        }
    }

    function testRevokedRoleRejected() public {

        UnauthorizedCaller caller =
            new UnauthorizedCaller();

        ledger.grantRole(
            ledger.ANCHOR_ROLE(),
            address(caller)
        );

        ledger.revokeRole(
            ledger.ANCHOR_ROLE(),
            address(caller)
        );

        try caller.anchor(ledger, H1) {

            revert("Revoked role accepted");

        } catch {

            require(ledger.totalAnchored() == 0);
        }
    }

    function testSingleTransferBlocked() public {

        uint256 id =
            ledger.anchorCustodyCommitment(H1);

        try ledger.safeTransferFrom(
            address(this),
            address(0xBEEF),
            id,
            1,
            ""
        ) {

            revert("Certificate transferable");

        } catch {

            require(
                ledger.balanceOf(address(this), id) == 1
            );

            require(
                ledger.balanceOf(address(0xBEEF), id) == 0
            );
        }
    }

    function testBatchTransferBlocked() public {

        uint256[] memory ids = new uint256[](2);
        uint256[] memory values = new uint256[](2);

        ids[0] = ledger.anchorCustodyCommitment(H1);
        ids[1] = ledger.anchorCustodyCommitment(H2);

        values[0] = 1;
        values[1] = 1;

        try ledger.safeBatchTransferFrom(
            address(this),
            address(0xBEEF),
            ids,
            values,
            ""
        ) {

            revert("Batch transfer accepted");

        } catch {

            require(
                ledger.balanceOf(address(this), ids[0]) == 1
            );

            require(
                ledger.balanceOf(address(this), ids[1]) == 1
            );
        }
    }

    function testReentrancyBlocked() public {

        ReentrantReceiver receiver =
            new ReentrantReceiver(ledger);

        ledger.grantRole(
            ledger.ANCHOR_ROLE(),
            address(receiver)
        );

        receiver.start(H1);

        require(receiver.attempted());
        require(receiver.blocked());
        require(ledger.totalAnchored() == 1);
        require(ledger.verifyCommitment(H1));

        require(
            !ledger.verifyCommitment(
                keccak256("nested-commitment")
            )
        );
    }

    function testMultipleCommitments() public {

        ledger.anchorCustodyCommitment(H1);
        ledger.anchorCustodyCommitment(H2);

        require(ledger.totalAnchored() == 2);

        require(ledger.verifyCommitment(H1));
        require(ledger.verifyCommitment(H2));

        require(
            ledger.balanceOf(
                address(this),
                uint256(H1)
            ) == 1
        );

        require(
            ledger.balanceOf(
                address(this),
                uint256(H2)
            ) == 1
        );
    }
}
