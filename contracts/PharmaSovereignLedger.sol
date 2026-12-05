// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {
    ERC1155
} from "@openzeppelin/contracts/token/ERC1155/ERC1155.sol";

import {
    AccessControl
} from "@openzeppelin/contracts/access/AccessControl.sol";


import {
    ReentrancyGuard
} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";

contract PharmaSovereignLedger is ERC1155, AccessControl, ReentrancyGuard {

    bytes32 public constant ANCHOR_ROLE =
        keccak256("ANCHOR_ROLE");

    struct CustodyCommitment {
        uint256 tokenId;
        uint256 timestamp;
        address verifier;
        bool anchored;
    }

    mapping(bytes32 => CustodyCommitment)
        public commitments;

    uint256 public totalAnchored;

    event CustodyAnchored(
        bytes32 indexed commitmentHash,
        uint256 indexed tokenId,
        address indexed verifier,
        uint256 timestamp
    );

    error InvalidCommitment();
    error DuplicateCommitment();
    error InvalidAdministrator();
    error NonTransferableCertificate();

    constructor(address administrator)
        ERC1155("")
    {
        if (administrator == address(0)) {
            revert InvalidAdministrator();
        }

        _grantRole(
            DEFAULT_ADMIN_ROLE,
            administrator
        );

        _grantRole(
            ANCHOR_ROLE,
            administrator
        );
    }

    function anchorCustodyCommitment(
        bytes32 commitmentHash
    )
        external
        nonReentrant
        onlyRole(ANCHOR_ROLE)
        returns (uint256 tokenId)
    {
        if (commitmentHash == bytes32(0)) {
            revert InvalidCommitment();
        }

        if (commitments[commitmentHash].anchored) {
            revert DuplicateCommitment();
        }

        tokenId = uint256(commitmentHash);

        commitments[commitmentHash] =
            CustodyCommitment({
                tokenId: tokenId,
                timestamp: block.timestamp,
                verifier: msg.sender,
                anchored: true
            });

        totalAnchored += 1;

        emit CustodyAnchored(
            commitmentHash,
            tokenId,
            msg.sender,
            block.timestamp
        );

        _mint(
            msg.sender,
            tokenId,
            1,
            ""
        );
    }

    function verifyCommitment(
        bytes32 commitmentHash
    )
        external
        view
        returns (bool)
    {
        return commitments[commitmentHash].anchored;
    }

    function _update(
        address from,
        address to,
        uint256[] memory ids,
        uint256[] memory values
    )
        internal
        override
    {
        if (from != address(0)) {
            revert NonTransferableCertificate();
        }

        super._update(
            from,
            to,
            ids,
            values
        );
    }

    function supportsInterface(
        bytes4 interfaceId
    )
        public
        view
        override(ERC1155, AccessControl)
        returns (bool)
    {
        return super.supportsInterface(
            interfaceId
        );
    }
}
