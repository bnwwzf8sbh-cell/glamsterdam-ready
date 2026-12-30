# Glamsterdam gas impact report: HybridHash

Generated 2026-12-30 13:59 GMT. Amsterdam (Glamsterdam) activates on Ethereum mainnet at 26 Jan 2027 14:40:23 GMT (27 days away).

- Target: 0x079c0ece1e13cc9b92427b8a569b78f8406abaa5
- Source reviewed: `HybridHash.sol`
- Mainnet bytecode at the address matches the compiled artifact
- Measured with: `besu/v26.12.1/linux-x86_64/openjdk-java-25` on a local private network (pre- and post-fork, gas from mined receipts)

## Summary

- No sample transaction failed after the fork.
- Largest increase: HybridHash: deploy (1,660,625 to 11,702,513 gas, +604.7%).
- Static risk flags: 0

## Measured before and after

| Transaction | Before | After | Change | Impact |
|---|---:|---:|---:|---|
| deploy | 1,660,625 | 11,702,513 | +604.7% | High |
| hybrid(iter=5, len=32) | 2,386,112 | 2,380,112 | -0.3% | Info |
| hybrid(iter=20, len=64) | 3,937,094 | 3,931,094 | -0.2% | Info |
| sha512(64 bytes) | 432,225 | 426,225 | -1.4% | Info |
| sha512(1 KiB) | 2,697,628 | 2,691,628 | -0.2% | Info |
| sha1(64 bytes) | 227,293 | 221,293 | -2.6% | Info |
| hmacSha512(32-byte key, 64 bytes) | 1,459,935 | 1,453,935 | -0.4% | Info |

## Risk flags from source review

None of the rule patterns matched.

## Deployed bytecode check

Runtime size 7,433 bytes; CREATE 0, CREATE2 0, SSTORE 1, CALL 3, stipend patterns 0, SELFDESTRUCT 0.

Bytecode counts are heuristics: constants and data can look like opcodes. Source review is more precise.

## Deployment estimate (model, not measured)

For 7,433 bytes of runtime code: about 1,671,425 gas before and 11,750,868 gas after (linear fit over 4 measured deployments (runtime size vs gasUsed)).

## Recommendations

1. **Budget for deployment cost before 26 Jan, or deploy before the fork.** Deploying this contract measured 1,660,625 gas before and 11,702,513 gas after the fork (+604.7%). If a redeploy is planned, doing it before activation or shrinking runtime code (split libraries, remove unused functions, use clones) avoids most of the increase. Contracts that are already deployed are not affected by this.
2. **Compute-heavy calls get slightly cheaper.** 6 sample transaction(s) cost less after the fork, mostly from the lower per-transaction base cost. No action needed.
3. **Pure functions are free when read with eth_call.** These functions do not change state. Off-chain readers using eth_call pay nothing either way; costs only apply when another contract calls them inside a transaction.

## Method and limits

- Every number in the measured table comes from a mined receipt on a local 4-validator QBFT network running the official Besu release; the same transactions run before and after the fork with fresh deployments.
- The Amsterdam rules are as implemented in that Besu release. Other clients implement the same EIPs, but this report did not test them.
- Gas limits came from eth_estimateGas + 25%; only gasUsed is reported. A transaction that reverts after the fork is shown with its status.
- Source flags are pattern matches and need a human read; they are not a security audit.
- Mainnet bytecode for 0x079c0ece1e13cc9b92427b8a569b78f8406abaa5 was read with eth_getCode from https://ethereum-rpc.publicnode.com (read-only).
