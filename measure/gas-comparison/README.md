# glamsterdam-gas-comparison

Test results: [TEST-RESULTS.md](TEST-RESULTS.md)

Runs the same transactions on the local Glamsterdam testnet before and after the Amsterdam fork and reports the gas each one used, taken from its receipt. Every number here comes from a mined receipt. Nothing is estimated or modeled.

## How it works

1. `glamsterdam-testnet` is set up with Amsterdam a few minutes in the future (`setup.py --force --amsterdam-delay 300`) and started.
2. `gascompare/run.py` runs the **pre** phase while the chain head is still before `amsterdamTime`. It checks that every pre-phase receipt is in a block whose timestamp is before the fork.
3. It waits for the fork, then runs the identical suite again (**post**), with fresh deployments and fresh recipient accounts so state is comparable.
4. Each transaction's gas limit is `eth_estimateGas` + 25% (capped at the EIP-7825 limit of 16,777,216), using the same rule in both phases. Only `gasUsed` is reported.

The suite has plain transfers, calldata, `GasProbe` operations (SSTORE patterns, cold SLOAD, KECCAK, LOG, CREATE, BALANCE, value CALL, and access lists), the HybridHash contract (`hybrid` and `sha512`), FabricV1Storage (the Besu snapshot's approval prototype), and ApprovalGatedVault (from `glamsterdam-approval-vault`).

## Run

```bash
cd contracts && forge build && cd ..                       # builds GasProbe
(cd ../glamsterdam-approval-vault && forge build)          # vault + FabricV1Storage artifacts
(cd ../glamsterdam-testnet && python3 scripts/setup.py --force --amsterdam-delay 300 && ./scripts/start.sh)
sleep 20 && python3 -m gascompare.run                      # about 7 minutes; writes results/gas-<UTC>.{json,md}
```

Inputs can be overridden with `TESTNET_DIR`, `HYBRID_HASH_ARTIFACT` (a Foundry artifact JSON for HybridHash; skipped if missing), and `VAULT_OUT`. Requires Python 3.11+ with `web3` 7+ and `eth-account`.

## Measured results (30 Dec 2026)

Client `besu/v26.12-develop-645cbad` built from the snapshot, chain id 2026011427, 4 QBFT validators. Raw data, with tx hashes and block numbers: [`results/gas-20261230T131417Z.json`](results/gas-20261230T131417Z.json). All 66 transactions succeeded (status 1), and none needed a re-broadcast.

| Transaction | Pre-fork gasUsed | Post-fork gasUsed | Delta | Delta % |
|---|---:|---:|---:|---:|
| eth transfer to existing EOA | 21,000 | 21,000 | +0 | +0.0% |
| eth transfer to new account | 21,000 | 204,600 | +183,600 | +874.3% |
| self-transfer | 21,000 | 12,000 | -9,000 | -42.9% |
| calldata 1 KiB non-zero to EOA | 61,960 | 80,536 | +18,576 | +30.0% |
| calldata 1 KiB zero to EOA | 31,240 | 80,536 | +49,296 | +157.8% |
| deploy GasProbe | 420,186 | 2,832,120 | +2,411,934 | +574.0% |
| SSTORE zero->non-zero | 43,814 | 125,734 | +81,920 | +187.0% |
| SSTORE non-zero->non-zero | 26,669 | 27,769 | +1,100 | +4.1% |
| SSTORE non-zero->zero (refund) | 21,792 | 22,154 | +362 | +1.7% |
| SSTORE 20 new slots | 469,208 | 2,221,608 | +1,752,400 | +373.5% |
| SLOAD 20 cold slots (tx) | 69,260 | 63,260 | -6,000 | -8.7% |
| keccak loop x200 | 64,336 | 58,336 | -6,000 | -9.3% |
| emit 10 logs | 36,301 | 30,301 | -6,000 | -16.5% |
| CREATE child contract | 99,856 | 506,330 | +406,474 | +407.1% |
| BALANCE of 10 cold accounts | 55,018 | 53,030 | -1,988 | -3.6% |
| CALL with value to new account | 56,137 | 217,437 | +161,300 | +287.3% |
| calldata 4 KiB to contract | 185,700 | 281,496 | +95,796 | +51.6% |
| access-list tx: 20 cold reads, 5 keys listed | 71,160 | 77,680 | +6,520 | +9.2% |
| deploy HybridHash | 1,660,625 | 11,702,513 | +10,041,888 | +604.7% |
| HybridHash.hybrid(iter=20, len=64) as tx | 3,937,094 | 3,931,094 | -6,000 | -0.2% |
| HybridHash.sha512(64 bytes) as tx | 432,225 | 426,225 | -6,000 | -1.4% |
| deploy FabricV1Storage | 286,543 | 1,860,457 | +1,573,914 | +549.3% |
| FabricV1Storage.approve | 43,577 | 125,597 | +82,020 | +188.2% |
| FabricV1Storage.activate | 26,445 | 27,645 | +1,200 | +4.5% |
| FabricV1Storage.set | 45,742 | 127,662 | +81,920 | +179.1% |
| deploy ApprovalGatedVault | 1,210,782 | 8,419,596 | +7,208,814 | +595.4% |
| vault deposit 1 ETH | 22,491 | 22,491 | +0 | +0.0% |
| vault proposeWithdraw | 118,318 | 464,098 | +345,780 | +292.2% |
| vault approve | 30,578 | 31,778 | +1,200 | +3.9% |
| vault execute withdraw | 42,464 | 46,364 | +3,900 | +9.2% |
| vault proposeSetValue | 80,818 | 257,758 | +176,940 | +218.9% |
| vault approve (2) | 30,578 | 31,778 | +1,200 | +3.9% |
| vault execute setValue | 52,733 | 141,853 | +89,120 | +169.0% |

### Reading the results

- The biggest increases come from **creating state**: new accounts, new storage slots, and contract code. These match the snapshot's Amsterdam gas calculator, which charges state-creation gas separately (EIP-8037 as implemented in this Besu tree). Deployments cost 5-7x more, a value transfer to a new account went from 21,000 to 204,600, and a zero-to-non-zero SSTORE went from 43,814 to 125,734.
- **Execution-only work got cheaper**: KECCAK loops, logs, and cold reads each dropped by about 6,000 gas, mostly from the lower per-transaction base cost under EIP-2780. A self-transfer fell from 21,000 to 12,000.
- **Calldata** now costs the same for zero and non-zero bytes because of the raised floor (EIP-7976 / EIP-7981). 1 KiB of zeros went from 31,240 to 80,536.
- These figures describe this Besu snapshot's implementation of draft EIPs. The final mainnet Glamsterdam parameters may differ.

## Earlier attempts (kept for transparency)

- Attempt 1 used fixed gas limits (100k for transfers, 8M for calls). After the fork, several transactions ran out of gas, including a transfer to a new account and the HybridHash and vault deployments. That is why limits now come from `eth_estimateGas`.
- Attempt 2 stalled when one transaction was dropped by the network without being mined (see the testnet's known issue). Re-broadcasting the identical signed transaction was added. The run above needed no re-broadcasts.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

See [TEST-RESULTS.md](TEST-RESULTS.md).
