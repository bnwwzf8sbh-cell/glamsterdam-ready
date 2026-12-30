# Official Besu 26.12.1 vs snapshot build

- Snapshot: `besu/v26.12-develop-645cbad/linux-x86_64/openjdk-java-25` (run 30 Dec 2026 13:14 GMT)
- Official: `besu/v26.12.1/linux-x86_64/openjdk-java-25` (release tarball, SHA-256 verified)
- 33 transactions per phase; 31 identical in both phases; 2 differ.
- All 66 official-run transactions succeeded: True. Re-broadcasts: 0.

| Transaction | Snapshot pre | Official pre | Snapshot post | Official post |
|---|---:|---:|---:|---:|
| BALANCE of 10 cold accounts | 55,018 | 55,030 | 53,030 | 53,006 |
| vault proposeWithdraw | 118,318 | 118,306 | 464,098 | 464,086 |

## Full official table

| Transaction | Before | After | Change |
|---|---:|---:|---:|
| eth transfer to existing EOA | 21,000 | 21,000 | +0.0% |
| eth transfer to new account | 21,000 | 204,600 | +874.3% |
| self-transfer | 21,000 | 12,000 | -42.9% |
| calldata 1 KiB non-zero to EOA | 61,960 | 80,536 | +30.0% |
| calldata 1 KiB zero to EOA | 31,240 | 80,536 | +157.8% |
| deploy GasProbe | 420,186 | 2,832,120 | +574.0% |
| SSTORE zero->non-zero | 43,814 | 125,734 | +187.0% |
| SSTORE non-zero->non-zero | 26,669 | 27,769 | +4.1% |
| SSTORE non-zero->zero (refund) | 21,792 | 22,154 | +1.7% |
| SSTORE 20 new slots | 469,208 | 2,221,608 | +373.5% |
| SLOAD 20 cold slots (tx) | 69,260 | 63,260 | -8.7% |
| keccak loop x200 | 64,336 | 58,336 | -9.3% |
| emit 10 logs | 36,301 | 30,301 | -16.5% |
| CREATE child contract | 99,856 | 506,330 | +407.1% |
| BALANCE of 10 cold accounts | 55,030 | 53,006 | -3.7% |
| CALL with value to new account | 56,137 | 217,437 | +287.3% |
| calldata 4 KiB to contract | 185,700 | 281,496 | +51.6% |
| access-list tx: 20 cold reads, 5 keys listed | 71,160 | 77,680 | +9.2% |
| deploy HybridHash | 1,660,625 | 11,702,513 | +604.7% |
| HybridHash.hybrid(iter=20, len=64) as tx | 3,937,094 | 3,931,094 | -0.2% |
| HybridHash.sha512(64 bytes) as tx | 432,225 | 426,225 | -1.4% |
| deploy FabricV1Storage | 286,543 | 1,860,457 | +549.3% |
| FabricV1Storage.approve | 43,577 | 125,597 | +188.2% |
| FabricV1Storage.activate | 26,445 | 27,645 | +4.5% |
| FabricV1Storage.set | 45,742 | 127,662 | +179.1% |
| deploy ApprovalGatedVault | 1,210,782 | 8,419,596 | +595.4% |
| vault deposit 1 ETH | 22,491 | 22,491 | +0.0% |
| vault proposeWithdraw | 118,306 | 464,086 | +292.3% |
| vault approve | 30,578 | 31,778 | +3.9% |
| vault execute withdraw | 42,464 | 46,364 | +9.2% |
| vault proposeSetValue | 80,818 | 257,758 | +218.9% |
| vault approve (2) | 30,578 | 31,778 | +3.9% |
| vault execute setValue | 52,733 | 141,853 | +169.0% |
