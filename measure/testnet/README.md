# glamsterdam-testnet

Test results: [TEST-RESULTS.md](TEST-RESULTS.md)

A private, localhost-only Besu network that activates the Amsterdam (Glamsterdam) fork at a chosen time, so contracts and tools can be tried before and after the fork.

- Consensus: QBFT (proof of authority), 4 validators by default. Amsterdam is post-merge, but Besu accepts timestamp milestones (`shanghaiTime` through `amsterdamTime`) on QBFT private networks, so no beacon/consensus client is needed. QBFT tolerates one faulty validator with 4 nodes.
- Chain id: `2026011427` (not used by any public network we know of).
- Forks: Berlin, London, Shanghai, Cancun, Prague, and Osaka at genesis. Amsterdam at `setup time + --amsterdam-delay` seconds (default 240; `0` = from genesis).
- Network: P2P on `127.0.0.1:30313-30316` with discovery off and static peering. JSON-RPC on `127.0.0.1:18545-18548` with host allowlist `localhost,127.0.0.1`, no CORS, no WebSocket, no Engine API, and no metrics.
- Resources: 512 MB heap per node (`NODE_HEAP`). Four nodes used about 1.6 GB RSS in total.
- Besu binary: the from-source build from `glamsterdam-besu-build` (`BESU_BIN`, default `/workspace/glamsterdam-projects/work/besu-dist/bin/besu`). `JAVA_HOME` defaults to that build's JDK 25.

## Keys

`scripts/setup.py` generates everything secret at setup time into `network/` (mode 700, git-ignored):
- validator node keys, from `besu operator generate-blockchain-config`
- 4 throwaway EOA test accounts (`network/test-accounts.json`, mode 600), each funded with 1,000,000 test ETH in genesis

No real wallet keys are used, and none are committed.

## Run

```bash
python3 scripts/setup.py [--nodes 4] [--amsterdam-delay 300] [--force]   # new genesis + keys
./scripts/start.sh      # starts every node in the background, logs in network/nodeN/besu.log
./scripts/status.sh     # block number, timestamp, and peers per node
./scripts/stop.sh       # stops only the pids this testnet started
```

`network/network.json` lists the chain id, `amsterdamTime`, RPC URLs, and test account addresses for the other tools.

## Verified (30 Dec 2026)

- All 4 nodes peered (3 peers each) and produced 2-second blocks.
- The chain crossed `amsterdamTime` without stalling. Post-fork headers carry `blockAccessListHash` and `slotNumber`, and `eth_config` reports the current fork activation equal to `amsterdamTime`.
- The gas comparison suite (66 transactions) and the approval-vault deployment ran against it.

## Known issue

Besu sometimes logs `IllegalStateException: Unable to get total difficulty from blockchain for mined block` in `QbftRound`/`EthProtocolManager.blockMined` (about 1-3 times per node over 10 minutes). Block production continues. In one earlier run, a single submitted transaction was dropped from the pool without being mined. Re-broadcasting the identical signed transaction is safe, and the gas and vault tools do this automatically. This looks like an issue in the snapshot's QBFT path and is worth reporting upstream if it reproduces on a release.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

See [TEST-RESULTS.md](TEST-RESULTS.md).
