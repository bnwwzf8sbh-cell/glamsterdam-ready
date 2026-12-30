// SPDX-License-Identifier: Apache-2.0
pragma solidity 0.8.28;

/// Demonstrates the "hardcoded gas" risk flag: a call that forwards a fixed gas amount
/// to a callee that creates a storage slot. Used only on the local test network.
contract Sink {
    mapping(uint256 => uint256) public slots;
    function write(uint256 key) external { slots[key] = 1; }
}

contract RiskProbe {
    Sink public immutable sink;
    constructor() { sink = new Sink(); }

    /// Forwards exactly `gasForCallee` gas; reverts if the callee runs out.
    function callWithFixedGas(uint256 key, uint256 gasForCallee) external {
        (bool ok,) = address(sink).call{gas: gasForCallee}(abi.encodeCall(Sink.write, (key)));
        require(ok, "callee ran out of fixed gas");
    }

    /// Same write, forwarding all remaining gas.
    function callWithAllGas(uint256 key) external {
        (bool ok,) = address(sink).call(abi.encodeCall(Sink.write, (key)));
        require(ok, "callee failed");
    }
}
