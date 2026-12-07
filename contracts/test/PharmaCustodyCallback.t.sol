// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {LocalTest} from "./PharmaCustodyToken.t.sol";
import {PharmaCustodyToken} from "../PharmaCustodyToken.sol";
import {PharmaSovereignLedger} from "../PharmaSovereignLedger.sol";
import {IERC1155Receiver} from "@openzeppelin/contracts/token/ERC1155/IERC1155Receiver.sol";

contract CallbackProbe is IERC1155Receiver {
    PharmaCustodyToken immutable custody;
    bytes32 immutable commitment;
    address immutable destination;
    bool public rejectToken;
    uint256 public blockedCalls;
    constructor(PharmaCustodyToken c, bytes32 h, address d) {
        custody = c; commitment = h; destination = d;
    }
    function setReject(bool value) external { rejectToken = value; }
    function supportsInterface(bytes4 id) external pure returns (bool) {
        return id == type(IERC1155Receiver).interfaceId || id == 0x01ffc9a7;
    }
    function attempt(bytes memory data) internal {
        (bool ok, bytes memory reason) = address(custody).call(data);
        require(!ok && reason.length >= 4, "callback was not blocked");
        bytes4 selector;
        assembly { selector := mload(add(reason, 32)) }
        require(selector == bytes4(keccak256("ReentrancyGuardReentrantCall()")), "wrong rejection");
        blockedCalls++;
    }
    function onERC1155Received(address, address, uint256 id, uint256, bytes calldata) external returns (bytes4) {
        require(msg.sender == address(custody), "unexpected sender");
        require(custody.custodyHolder(id) == address(this), "holder not updated");
        require(custody.balanceOf(address(this), id) == 1, "balance not updated");
        if (rejectToken) revert("receiver rejected token");
        attempt(abi.encodeCall(custody.registerBatch, (uint256(99), address(this))));
        attempt(abi.encodeCall(custody.setPharmacyAuthorization, (destination, false)));
        attempt(abi.encodeCall(custody.bindCommitment, (commitment, id, address(this), destination)));
        attempt(abi.encodeCall(custody.transferCustody, (id, address(this), destination, commitment)));
        return IERC1155Receiver.onERC1155Received.selector;
    }
    function onERC1155BatchReceived(address, address, uint256[] calldata, uint256[] calldata, bytes calldata) external pure returns (bytes4) {
        revert("unexpected batch");
    }
}

contract PharmaCustodyCallbackTest is LocalTest {
    PharmaCustodyToken custody;
    PharmaSovereignLedger ledger;
    CallbackProbe receiver;
    address constant ADMIN = address(0xA11CE);
    address constant SOURCE = address(0x1001);
    bytes32 constant H = keccak256("callback-test");
    function setUp() public {
        ledger = new PharmaSovereignLedger(ADMIN);
        custody = new PharmaCustodyToken(ADMIN, address(ledger));
        receiver = new CallbackProbe(custody, H, SOURCE);
        vm.startPrank(ADMIN);
        custody.grantRole(custody.DEFAULT_ADMIN_ROLE(), address(receiver));
        custody.grantRole(custody.CUSTODY_ROLE(), address(receiver));
        custody.grantRole(custody.COMMITMENT_BINDER_ROLE(), address(receiver));
        custody.grantRole(custody.COMMITMENT_BINDER_ROLE(), ADMIN);
        custody.setPharmacyAuthorization(SOURCE, true);
        custody.setPharmacyAuthorization(address(receiver), true);
        custody.registerBatch(1, SOURCE);
        ledger.anchorCustodyCommitment(H);
        custody.bindCommitment(H, 1, SOURCE, address(receiver));
        vm.stopPrank();
    }
    function testReceiverCannotReenterPrivilegedOperations() public {
        vm.prank(ADMIN);
        custody.transferCustody(1, SOURCE, address(receiver), H);
        assertEq(receiver.blockedCalls(), 4);
        assertEq(custody.custodyHolder(1), address(receiver));
        assertTrue(custody.consumedCommitments(H));
        assertTrue(custody.authorizedNodes(SOURCE));
        assertEq(custody.custodyHolder(99), address(0));
    }
    function testRejectedReceiverRollsBackAllCustodyState() public {
        receiver.setReject(true);
        vm.prank(ADMIN);
        vm.expectRevert();
        custody.transferCustody(1, SOURCE, address(receiver), H);
        assertEq(custody.custodyHolder(1), SOURCE);
        assertEq(custody.balanceOf(SOURCE, 1), 1);
        assertEq(custody.balanceOf(address(receiver), 1), 0);
        assertTrue(!custody.consumedCommitments(H));
    }
    function testMintCallbackCannotReenter() public {
        vm.prank(ADMIN);
        custody.registerBatch(2, address(receiver));
        assertEq(receiver.blockedCalls(), 4);
        assertEq(custody.custodyHolder(2), address(receiver));
        assertTrue(!custody.consumedCommitments(H));
    }
}
