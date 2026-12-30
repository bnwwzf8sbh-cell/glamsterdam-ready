# Glamsterdam gas impact report: RiskProbe

Generated 2026-12-30 13:59 GMT. Amsterdam (Glamsterdam) activates on Ethereum mainnet at 26 Jan 2027 14:40:23 GMT (27 days away).

- Target: source + local deployment
- Source reviewed: `RiskProbe.sol`
- Measured with: `besu/v26.12.1/linux-x86_64/openjdk-java-25` on a local private network (pre- and post-fork, gas from mined receipts)

## Summary

- **1 transaction(s) succeed before the fork and fail after it.**
- Largest increase: RiskProbe: deploy (creates a child Sink) (489,624 to 3,292,618 gas, +572.5%).
- Static risk flags: 3 (high, medium)

## Measured before and after

| Transaction | Before | After | Change | Impact |
|---|---:|---:|---:|---|
| deploy (creates a child Sink) | 489,624 | 3,292,618 | +572.5% | High |
| callWithFixedGas(new slot, 60,000 gas) (status 1 to 0) | 47,758 | 79,856 | +67.2% | Critical |
| callWithFixedGas(new slot, 150,000 gas) | 47,770 | 130,090 | +172.3% | High |
| callWithAllGas(new slot) | 47,452 | 129,772 | +173.5% | High |

## Risk flags from source review

### [High] Hardcoded gas forwarded to a call
Matches: 1 (first at line 17: `(bool ok,) = address(sink).call{gas: gasForCallee}(abi.encodeCall(Sink.write, (key)));`)  
Why: A fixed gas amount that covered a callee's storage write before the fork may not after it. In our measured demo, a call forwarding exactly 60,000 gas to a function that writes a new storage slot succeeded before the fork and reverted after it.  
Measured evidence: RiskProbe: callWithFixedGas(new slot, 60,000 gas): 47,758 to 79,856 gas (+67.2%, reverted after the fork)  
Fix: Forward gasleft() (minus a reserve) or make the limit a configurable parameter; re-measure the callee on a post-fork network.

### [High] Contract creation at runtime (new / CREATE / CREATE2)
Matches: 1 (first at line 13: `constructor() { sink = new Sink(); }`)  
Why: Creating contracts is charged for new code and a new account. A minimal CREATE went from 99,856 to 506,330 gas (+407%) in our measurements.  
Measured evidence: CREATE child contract: 99,856 to 506,330 gas (+407.1%)  
Fix: Use minimal proxies (EIP-1167) or clones of a shared implementation, deploy lazily, and batch factories off the hot path.

### [Medium] Writes that create new storage slots
Matches: 1 (first at line 7: `mapping(uint256 => uint256) public slots;`)  
Why: Writing to a fresh slot carries a new state-creation charge. 20 new slots went from 469,208 to 2,221,608 gas in our measurements; updates to existing slots barely changed.  
Measured evidence: SSTORE 20 new slots: 469,208 to 2,221,608 gas (+373.5%)  
Fix: Pack values into fewer slots, reuse slots instead of allocating new ones, keep append-only data in events, and avoid per-user slot creation on hot paths.

## Deployment estimate (model, not measured)

For 1,499 bytes of runtime code: about 381,967 gas before and 2,541,894 gas after (linear fit over 4 measured deployments (runtime size vs gasUsed)).

## Recommendations

1. **Budget for deployment cost before 26 Jan, or deploy before the fork.** Deploying this contract measured 489,624 gas before and 3,292,618 gas after the fork (+572.5%). If a redeploy is planned, doing it before activation or shrinking runtime code (split libraries, remove unused functions, use clones) avoids most of the increase. Contracts that are already deployed are not affected by this.
2. **Fix transactions that stop working after the fork.** At least one sample transaction succeeded before the fork and reverted after it. Treat this as a blocker: remove hardcoded gas amounts on the failing path and re-test on a post-fork network.
3. **Replace fixed gas amounts and 2,300-gas stipends.** Forward gasleft() or make limits configurable; use call{value: ...} with a reentrancy guard instead of transfer()/send().
4. **Reduce new storage slots on hot paths.** Pack fields, reuse slots, and move append-only history to events.
5. **Use clones or lazy deployment for runtime CREATE.** EIP-1167 minimal proxies cut the code that each creation pays for.

## Method and limits

- Every number in the measured table comes from a mined receipt on a local 4-validator QBFT network running the official Besu release; the same transactions run before and after the fork with fresh deployments.
- The Amsterdam rules are as implemented in that Besu release. Other clients implement the same EIPs, but this report did not test them.
- Gas limits came from eth_estimateGas + 25%; only gasUsed is reported. A transaction that reverts after the fork is shown with its status.
- Source flags are pattern matches and need a human read; they are not a security audit.
