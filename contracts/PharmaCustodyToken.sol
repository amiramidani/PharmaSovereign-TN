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

interface IPharmaCommitmentLedger {

    function verifyCommitment(
        bytes32 commitmentHash
    ) external view returns (bool);
}


contract PharmaCustodyToken is
    ERC1155,
    AccessControl,
    ReentrancyGuard
{

    bytes32 public constant CUSTODY_ROLE =
        keccak256("CUSTODY_ROLE");

    bytes32 public constant COMMITMENT_BINDER_ROLE =
        keccak256("COMMITMENT_BINDER_ROLE");

    IPharmaCommitmentLedger public immutable ledger;

    mapping(bytes32 => bytes32) public commitmentBindings;

    event CommitmentBound(
        bytes32 indexed commitmentHash,
        uint256 indexed tokenId,
        address from,
        address to
    );

    error InvalidCommitmentBinding();
    error CommitmentAlreadyBound();

    mapping(address => bool) public authorizedNodes;

    mapping(uint256 => address) public custodyHolder;

    mapping(bytes32 => bool) public consumedCommitments;

    event PharmacyAuthorizationChanged(
        address indexed pharmacy,
        bool authorized
    );

    event BatchRegistered(
        uint256 indexed tokenId,
        address indexed holder
    );

    event BatchCustodyTransferred(
        uint256 indexed tokenId,
        address indexed from,
        address indexed to,
        bytes32 commitmentHash
    );

    error InvalidAddress();
    error InvalidBatch();
    error UnauthorizedPharmacy();
    error InvalidCustodyHolder();
    error InvalidCommitment();
    error CommitmentAlreadyConsumed();
    error DirectTransferForbidden();


    constructor(
        address administrator,
        address ledgerAddress
    ) ERC1155("") {

        if (
            administrator == address(0) ||
            ledgerAddress == address(0) ||
            ledgerAddress.code.length == 0
        ) {
            revert InvalidAddress();
        }

        ledger = IPharmaCommitmentLedger(
            ledgerAddress
        );

        _grantRole(
            DEFAULT_ADMIN_ROLE,
            administrator
        );

        _grantRole(
            CUSTODY_ROLE,
            administrator
        );
    }


    function bindCommitment(
        bytes32 commitmentHash,
        uint256 tokenId,
        address from,
        address to
    )
        external
        nonReentrant
        onlyRole(COMMITMENT_BINDER_ROLE)
    {
        if (
            commitmentHash == bytes32(0) ||
            !ledger.verifyCommitment(commitmentHash)
        ) {
            revert InvalidCommitment();
        }

        if (
            commitmentBindings[commitmentHash] != bytes32(0)
        ) {
            revert CommitmentAlreadyBound();
        }

        if (
            from == address(0) ||
            to == address(0) ||
            from == to ||
            !authorizedNodes[from] ||
            !authorizedNodes[to] ||
            custodyHolder[tokenId] != from
        ) {
            revert InvalidCommitmentBinding();
        }

        commitmentBindings[commitmentHash] =
            keccak256(
                abi.encode(tokenId, from, to)
            );

        emit CommitmentBound(
            commitmentHash,
            tokenId,
            from,
            to
        );
    }


    function setPharmacyAuthorization(
        address pharmacy,
        bool authorized
    )
        external
        nonReentrant
        onlyRole(DEFAULT_ADMIN_ROLE)
    {

        if (pharmacy == address(0)) {
            revert InvalidAddress();
        }

        authorizedNodes[pharmacy] = authorized;

        emit PharmacyAuthorizationChanged(
            pharmacy,
            authorized
        );
    }


    function registerBatch(
        uint256 tokenId,
        address initialHolder
    )
        external
        nonReentrant
        onlyRole(CUSTODY_ROLE)
    {

        if (
            tokenId == 0 ||
            custodyHolder[tokenId] != address(0)
        ) {
            revert InvalidBatch();
        }

        if (!authorizedNodes[initialHolder]) {
            revert UnauthorizedPharmacy();
        }

        custodyHolder[tokenId] = initialHolder;

        emit BatchRegistered(
            tokenId,
            initialHolder
        );

        _mint(
            initialHolder,
            tokenId,
            1,
            ""
        );
    }


    function transferCustody(
        uint256 tokenId,
        address from,
        address to,
        bytes32 commitmentHash
    )
        external
        nonReentrant
        onlyRole(CUSTODY_ROLE)
    {

        if (
            from == address(0) ||
            to == address(0) ||
            from == to
        ) {
            revert InvalidAddress();
        }

        if (
            !authorizedNodes[from] ||
            !authorizedNodes[to]
        ) {
            revert UnauthorizedPharmacy();
        }

        if (
            custodyHolder[tokenId] != from ||
            balanceOf(from, tokenId) != 1
        ) {
            revert InvalidCustodyHolder();
        }

        if (commitmentHash == bytes32(0)) {
            revert InvalidCommitment();
        }

        if (consumedCommitments[commitmentHash]) {
            revert CommitmentAlreadyConsumed();
        }

        if (!ledger.verifyCommitment(commitmentHash)) {
            revert InvalidCommitment();
        }

        if (
            commitmentBindings[commitmentHash] !=
            keccak256(abi.encode(tokenId, from, to))
        ) {
            revert InvalidCommitmentBinding();
        }

        consumedCommitments[commitmentHash] = true;

        custodyHolder[tokenId] = to;

        emit BatchCustodyTransferred(
            tokenId,
            from,
            to,
            commitmentHash
        );

        _safeTransferFrom(
            from,
            to,
            tokenId,
            1,
            ""
        );
    }


    function safeTransferFrom(
        address,
        address,
        uint256,
        uint256,
        bytes memory
    )
        public
        pure
        override
    {
        revert DirectTransferForbidden();
    }


    function safeBatchTransferFrom(
        address,
        address,
        uint256[] memory,
        uint256[] memory,
        bytes memory
    )
        public
        pure
        override
    {
        revert DirectTransferForbidden();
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
