# Glamsterdam gas optimization guide

Concrete changes ranked by how much the Amsterdam (Glamsterdam) fork moved the measured cost. Every number below is gasUsed from a mined receipt on official Besu 26.12.1, before and after the fork on a local private network. Final behaviour on mainnet follows the client releases scheduled for 26 Jan 2027 14:40:23 GMT.

<a id="fixed-gas"></a>
## 1. Remove hardcoded gas amounts and 2,300-gas stipends

Priority: **Blocker**

A call that forwarded exactly 60,000 gas to a function writing a new storage slot succeeded before the fork and reverted after it. The same call with 150,000 gas still worked. Fixed amounts that were safe for years can stop working on activation day.

| Measured transaction | Before | After | Change |
|---|---:|---:|---:|
| RiskProbe: callWithFixedGas(new slot, 60,000 gas) (reverted after the fork) | 47,758 | 79,856 | +67.2% |
| RiskProbe: callWithFixedGas(new slot, 150,000 gas) | 47,770 | 130,090 | +172.3% |
| SSTORE zero->non-zero | 43,814 | 125,734 | +187.0% |

What to do:

- Forward gasleft() minus a small reserve instead of a constant.
- If a cap is needed (for example to bound a callback), make it an admin-settable parameter so it can be raised without a redeploy.
- Replace transfer() and send() with call{value: ...}("") plus a reentrancy guard, or switch to pull payments.
- Re-run every path that forwards fixed gas on a post-fork network before 26 Jan.

<a id="storage"></a>
## 2. Create fewer new storage slots

Priority: **High**

Writing a fresh slot costs about 87,620 more gas per slot. Updating a slot that already holds a value barely changed (+1,100). A proposal that allocates a new struct (vault proposeWithdraw) went from 118,306 to 464,086.

| Measured transaction | Before | After | Change |
|---|---:|---:|---:|
| SSTORE zero->non-zero | 43,814 | 125,734 | +187.0% |
| SSTORE 20 new slots | 469,208 | 2,221,608 | +373.5% |
| SSTORE non-zero->non-zero | 26,669 | 27,769 | +4.1% |
| SSTORE non-zero->zero (refund) | 21,792 | 22,154 | +1.7% |
| vault proposeWithdraw | 118,306 | 464,086 | +292.3% |

What to do:

- Pack small fields (uint64 timestamps, uint96 amounts, bools, addresses) into one slot.
- Reuse slots: overwrite records in place or keep a free list instead of allocating per action.
- Keep append-only history in events, not storage arrays.
- Avoid creating per-user slots on hot paths; initialise them once, early, or pre-fork if the business case supports it.

<a id="deployments"></a>
## 3. Plan deployments: before the fork, smaller, or as clones

Priority: **High**

Deployments cost 5.7x to 7x more after the fork. The fit over four measured deployments is roughly 216,000 + 1,552 gas per runtime byte after the fork, against 56,000 + 217 per byte before. HybridHash (7,433 bytes) went from 1,660,625 to 11,702,513 gas.

| Measured transaction | Before | After | Change |
|---|---:|---:|---:|
| deploy GasProbe | 420,186 | 2,832,120 | +574.0% |
| deploy HybridHash | 1,660,625 | 11,702,513 | +604.7% |
| deploy FabricV1Storage | 286,543 | 1,860,457 | +549.3% |
| deploy ApprovalGatedVault | 1,210,782 | 8,419,596 | +595.4% |

What to do:

- Deploy planned contracts before 26 Jan 2027 14:40:23 GMT where it makes sense.
- Shrink runtime code: drop unused functions, move rarely used logic into libraries or separate contracts, and turn up the optimizer runs only where it reduces size.
- Test large contracts early. By the measured fit, runtime code above roughly 10.7 KB would use more than 16,777,216 gas to deploy after the fork, and the per-transaction cap (EIP-7825) may then block a single-transaction deploy. This is an estimate, not a measurement.
- Already deployed contracts are not affected.

<a id="create"></a>
## 4. Use clones for runtime CREATE

Priority: **High**

A minimal CREATE from a contract went from 99,856 to 506,330 gas. A constructor that creates one child went from 489,624 to 3,292,618.

| Measured transaction | Before | After | Change |
|---|---:|---:|---:|
| CREATE child contract | 99,856 | 506,330 | +407.1% |
| RiskProbe: deploy (creates a child Sink) | 489,624 | 3,292,618 | +572.5% |

What to do:

- Use EIP-1167 minimal proxies (45 bytes of runtime code) pointing at one implementation.
- Create children lazily, only when first needed.
- Move factory deployments off user-facing transactions.

<a id="accounts"></a>
## 5. Budget for first-time recipients

Priority: **Medium**

Sending ETH to an address that has never existed creates an account: 21,000 to 204,600 for a plain transfer, 56,137 to 217,437 for a value CALL. Transfers to existing accounts are unchanged at 21,000.

| Measured transaction | Before | After | Change |
|---|---:|---:|---:|
| eth transfer to new account | 21,000 | 204,600 | +874.3% |
| CALL with value to new account | 56,137 | 217,437 | +287.3% |
| eth transfer to existing EOA | 21,000 | 21,000 | +0.0% |

What to do:

- Show users a higher fee estimate for first-time recipients.
- In airdrops and payouts, prefer claim (pull) flows over pushing ETH to many new addresses.
- Do not hardcode gas limits for transfers in wallets, relayers, or scripts; estimate each time.

<a id="calldata"></a>
## 6. Shrink calldata

Priority: **Medium**

Zero bytes are no longer cheap: 1 KiB of zeros went from 31,240 to 80,536, the same as 1 KiB of non-zero bytes. 4 KiB to a contract went from 185,700 to 281,496.

| Measured transaction | Before | After | Change |
|---|---:|---:|---:|
| calldata 1 KiB zero to EOA | 31,240 | 80,536 | +157.8% |
| calldata 1 KiB non-zero to EOA | 61,960 | 80,536 | +30.0% |
| calldata 4 KiB to contract | 185,700 | 281,496 | +51.6% |

What to do:

- Send hashes, Merkle proofs or compressed payloads instead of raw data.
- Do not count on zero-padding being cheap (ABI-encoded small numbers are mostly zeros).
- Use blobs for data availability where it fits.

<a id="execution"></a>
## 7. Computation got slightly cheaper

Priority: **Info**

Pure computation, logs and reads each cost about 6,000 gas less per transaction, mostly from the lower base cost. A self-transfer fell from 21,000 to 12,000.

| Measured transaction | Before | After | Change |
|---|---:|---:|---:|
| self-transfer | 21,000 | 12,000 | -42.9% |
| keccak loop x200 | 64,336 | 58,336 | -9.3% |
| emit 10 logs | 36,301 | 30,301 | -16.5% |
| SLOAD 20 cold slots (tx) | 69,260 | 63,260 | -8.7% |
| HybridHash: hybrid(iter=20, len=64) | 3,937,094 | 3,931,094 | -0.2% |

What to do:

- No action needed. Don't move work on-chain because of this alone; the saving is per transaction, not per operation.

---

Source data: data/gas-official.json and data/audit-replay-official.json (official Besu 26.12.1, local private network). This guide is about gas cost, not security.
