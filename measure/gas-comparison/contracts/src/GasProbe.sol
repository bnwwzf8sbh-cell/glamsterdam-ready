// SPDX-License-Identifier: Apache-2.0
pragma solidity 0.8.28;

/// Representative EVM operations whose cost the Amsterdam (Glamsterdam) fork reprices.
contract GasProbe {
    mapping(uint256 => uint256) public slots;
    event Ping(uint256 indexed i, bytes32 data);

    function storeNew(uint256 key, uint256 value) external { slots[key] = value; }      // zero -> non-zero
    function storeUpdate(uint256 key, uint256 value) external { slots[key] = value; }   // non-zero -> non-zero
    function storeClear(uint256 key) external { delete slots[key]; }                     // non-zero -> zero (refund)

    function storeMany(uint256 start, uint256 n) external {
        for (uint256 i = 0; i < n; i++) slots[start + i] = i + 1;
    }

    function coldReads(uint256 start, uint256 n) external view returns (uint256 acc) {
        for (uint256 i = 0; i < n; i++) acc += slots[start + i];
    }

    function hashLoop(uint256 n) external pure returns (bytes32 h) {
        for (uint256 i = 0; i < n; i++) h = keccak256(abi.encode(h, i));
    }

    function emitLogs(uint256 n) external {
        for (uint256 i = 0; i < n; i++) emit Ping(i, bytes32(i));
    }

    function createChild() external returns (address c) {
        c = address(new Child());
    }

    function extBalances(address[] calldata who) external view returns (uint256 total) {
        for (uint256 i = 0; i < who.length; i++) total += who[i].balance;
    }

    function payout(address payable to) external payable {
        (bool ok,) = to.call{value: msg.value}("");
        require(ok, "send failed");
    }

    function sink(bytes calldata) external {}
}

contract Child {
    uint256 public x = 1;
}
