// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

interface Vm {
    function prank(address sender) external;
    function startPrank(address sender) external;
    function stopPrank() external;
    function expectRevert() external;
    function expectRevert(bytes4 selector) external;
}

abstract contract LocalTest {

    Vm internal constant vm = Vm(
        address(
            uint160(
                uint256(keccak256("hevm cheat code"))
            )
        )
    );

    function assertTrue(bool value) internal pure {
        require(value, "Expected true");
    }

    function assertEq(
        address actual,
        address expected
    ) internal pure {
        require(actual == expected, "Address mismatch");
    }

    function assertEq(
        uint256 actual,
        uint256 expected
    ) internal pure {
        require(actual == expected, "Integer mismatch");
    }
}

import "../PharmaSovereignLedger.sol";
import "../PharmaCustodyToken.sol";


contract PharmaCustodyTokenTest is LocalTest {

    PharmaSovereignLedger internal ledger;

    PharmaCustodyToken internal custody;

    address internal admin = address(0xA11CE);

    address internal pharmacyA = address(0x1001);

    address internal pharmacyB = address(0x1002);

    address internal outsider = address(0x1003);

    address internal binder = address(0x1004);

    uint256 internal constant TOKEN_ID = 1;

    bytes32 internal commitment;


    function setUp() public {

        ledger = new PharmaSovereignLedger(admin);

        custody = new PharmaCustodyToken(
            admin,
            address(ledger)
        );

        commitment = keccak256(
            "SYNTHETIC-CUSTODY-TEST"
        );

        vm.startPrank(admin);

        custody.setPharmacyAuthorization(
            pharmacyA,
            true
        );

        custody.setPharmacyAuthorization(
            pharmacyB,
            true
        );

        custody.registerBatch(
            TOKEN_ID,
            pharmacyA
        );

        ledger.anchorCustodyCommitment(
            commitment
        );

        custody.grantRole(
            custody.COMMITMENT_BINDER_ROLE(),
            binder
        );

        vm.stopPrank();

        vm.prank(binder);

        custody.bindCommitment(
            commitment,
            TOKEN_ID,
            pharmacyA,
            pharmacyB
        );
    }


    function testERC1155Interface() public view {

        assertTrue(
            custody.supportsInterface(0xd9b67a26)
        );
    }


    function testInitialCustody() public view {

        assertEq(
            custody.custodyHolder(TOKEN_ID),
            pharmacyA
        );

        assertEq(
            custody.balanceOf(
                pharmacyA,
                TOKEN_ID
            ),
            1
        );
    }


    function testVerifiedCustodyTransfer() public {

        vm.prank(admin);

        custody.transferCustody(
            TOKEN_ID,
            pharmacyA,
            pharmacyB,
            commitment
        );

        assertEq(
            custody.balanceOf(
                pharmacyA,
                TOKEN_ID
            ),
            0
        );

        assertEq(
            custody.balanceOf(
                pharmacyB,
                TOKEN_ID
            ),
            1
        );

        assertEq(
            custody.custodyHolder(TOKEN_ID),
            pharmacyB
        );

        assertTrue(
            custody.consumedCommitments(commitment)
        );
    }


    function testMissingCommitmentRejected() public {

        vm.expectRevert(
            PharmaCustodyToken.InvalidCommitment.selector
        );

        vm.prank(admin);

        custody.transferCustody(
            TOKEN_ID,
            pharmacyA,
            pharmacyB,
            keccak256("UNREGISTERED")
        );
    }


    function testCommitmentReuseRejected() public {

        vm.startPrank(admin);

        custody.transferCustody(
            TOKEN_ID,
            pharmacyA,
            pharmacyB,
            commitment
        );

        vm.expectRevert(
            PharmaCustodyToken
                .CommitmentAlreadyConsumed.selector
        );

        custody.transferCustody(
            TOKEN_ID,
            pharmacyB,
            pharmacyA,
            commitment
        );

        vm.stopPrank();
    }


    function testUnauthorizedDestinationRejected()
        public
    {

        vm.expectRevert(
            PharmaCustodyToken
                .UnauthorizedPharmacy.selector
        );

        vm.prank(admin);

        custody.transferCustody(
            TOKEN_ID,
            pharmacyA,
            outsider,
            commitment
        );
    }


    function testWrongSourceRejected() public {

        vm.expectRevert(
            PharmaCustodyToken
                .InvalidCustodyHolder.selector
        );

        vm.prank(admin);

        custody.transferCustody(
            TOKEN_ID,
            pharmacyB,
            pharmacyA,
            commitment
        );
    }


    function testUnauthorizedOperatorRejected()
        public
    {

        vm.expectRevert();

        vm.prank(outsider);

        custody.transferCustody(
            TOKEN_ID,
            pharmacyA,
            pharmacyB,
            commitment
        );
    }


    function testDirectTransferRejected() public {

        vm.expectRevert(
            PharmaCustodyToken
                .DirectTransferForbidden.selector
        );

        vm.prank(pharmacyA);

        custody.safeTransferFrom(
            pharmacyA,
            pharmacyB,
            TOKEN_ID,
            1,
            ""
        );
    }


    function testDuplicateBatchRejected() public {

        vm.expectRevert(
            PharmaCustodyToken.InvalidBatch.selector
        );

        vm.prank(admin);

        custody.registerBatch(
            TOKEN_ID,
            pharmacyB
        );
    }


    function testRevokedPharmacyRejected() public {

        vm.startPrank(admin);

        custody.setPharmacyAuthorization(
            pharmacyB,
            false
        );

        vm.expectRevert(
            PharmaCustodyToken
                .UnauthorizedPharmacy.selector
        );

        custody.transferCustody(
            TOKEN_ID,
            pharmacyA,
            pharmacyB,
            commitment
        );

        vm.stopPrank();
    }


    function testDirectBatchTransferRejected() public {

        uint256[] memory ids = new uint256[](1);

        uint256[] memory amounts = new uint256[](1);

        ids[0] = TOKEN_ID;

        amounts[0] = 1;

        vm.expectRevert(
            PharmaCustodyToken
                .DirectTransferForbidden.selector
        );

        vm.prank(pharmacyA);

        custody.safeBatchTransferFrom(
            pharmacyA,
            pharmacyB,
            ids,
            amounts,
            ""
        );
    }

    function testUnboundCommitmentRejected() public {

        bytes32 other = keccak256("UNBOUND");

        vm.prank(admin);

        ledger.anchorCustodyCommitment(other);

        vm.expectRevert(
            PharmaCustodyToken
                .InvalidCommitmentBinding.selector
        );

        vm.prank(admin);

        custody.transferCustody(
            TOKEN_ID,
            pharmacyA,
            pharmacyB,
            other
        );
    }


    function testCommitmentForWrongBatchRejected()
        public
    {

        vm.prank(admin);

        custody.registerBatch(
            2,
            pharmacyA
        );

        vm.expectRevert(
            PharmaCustodyToken
                .InvalidCommitmentBinding.selector
        );

        vm.prank(admin);

        custody.transferCustody(
            2,
            pharmacyA,
            pharmacyB,
            commitment
        );
    }


    function testCommitmentForWrongDestinationRejected()
        public
    {

        vm.prank(admin);

        custody.setPharmacyAuthorization(
            outsider,
            true
        );

        vm.expectRevert(
            PharmaCustodyToken
                .InvalidCommitmentBinding.selector
        );

        vm.prank(admin);

        custody.transferCustody(
            TOKEN_ID,
            pharmacyA,
            outsider,
            commitment
        );
    }


    function testCommitmentRebindingRejected()
        public
    {

        vm.expectRevert(
            PharmaCustodyToken
                .CommitmentAlreadyBound.selector
        );

        vm.prank(binder);

        custody.bindCommitment(
            commitment,
            TOKEN_ID,
            pharmacyA,
            pharmacyB
        );
    }


    function testUnauthorizedBinderRejected()
        public
    {

        bytes32 other = keccak256("OTHER");

        vm.prank(admin);

        ledger.anchorCustodyCommitment(other);

        vm.expectRevert();

        vm.prank(outsider);

        custody.bindCommitment(
            other,
            TOKEN_ID,
            pharmacyA,
            pharmacyB
        );
    }
}
