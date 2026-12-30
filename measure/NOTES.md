# Official Besu 26.12.1 rerun: notes

## Download and verification (30 Dec 2026)

- Release: https://github.com/besu-eth/besu/releases/tag/26.12.1 (published 21 Dec 2026 09:33 GMT; headline "Amsterdam scheduled on Mainnet", timestamp 1800974423).
- File: `besu-26.12.1.tar.gz` (192,096,280 bytes).
- SHA-256 `4783f63c72b534f89494267513b7e1d25d4c4ab6499a02c9c92e6c2a110b6df2`: matches the release's `.sha256` asset (`sha256sum -c` OK), the hash in the release notes, and GitHub's asset digest.
- `besu --version`: `besu/v26.12.1/linux-x86_64/openjdk-java-25` (run with the JDK 25 from the earlier build).

## Run

- `run-official.sh`: copies of glamsterdam-testnet and glamsterdam-gas-comparison (this folder), BESU_BIN pointed at the official release, fresh genesis and throwaway keys, Amsterdam 300 s after genesis, 4 QBFT validators on 127.0.0.1 only. Same 33-transaction suite before and after the fork. Results: `results-official/` and `../data/gas-official.json`.
- `run-audit-replay.sh`: second network on the same release for the audit sample specs (HybridHash, RiskProbe). Results: `../data/audit-replay-official.json`.
- Both networks were stopped after their runs (stop.sh; no Besu process left).

## Differences from the snapshot build

See [COMPARISON.md](COMPARISON.md). 31 of 33 transactions gave identical gasUsed in both phases. Two differ by 12 to 24 gas:

| Transaction | Snapshot pre | Official pre | Snapshot post | Official post |
|---|---:|---:|---:|---:|
| BALANCE of 10 cold accounts | 55,018 | 55,030 | 53,030 | 53,006 |
| vault proposeWithdraw | 118,318 | 118,306 | 464,098 | 464,086 |

Both transactions pass freshly generated addresses as calldata; every test run generates new addresses, and the gaps are multiples of 12 gas (16 vs 4 gas per non-zero vs zero calldata byte). That points to different numbers of zero bytes in random addresses, not to a rule change between the snapshot and the release. No measurement in the suite changed beyond that.

Other observations on the release:
- All 66 transactions succeeded and none needed a re-broadcast.
- The QBFT log error seen on the snapshot (`IllegalStateException: Unable to get total difficulty from blockchain for mined block`) also appears on 26.12.1: 0, 0, 2 and 1 times on the four nodes during the ~10-minute run. Block production continued.
