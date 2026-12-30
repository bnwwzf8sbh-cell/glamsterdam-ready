# Glamsterdam Ready (/\g): readiness suite

Live site: **https://genesis-glamsterdam.netlify.app** · Test results: [TEST-RESULTS.md](TEST-RESULTS.md)

A sellable suite for the Ethereum Amsterdam (Glamsterdam) upgrade, activating on mainnet at **26 Jan 2027 14:40:23 GMT** (timestamp 1800974423). Built on the five local Glamsterdam projects in `/workspace/glamsterdam-projects` (their repos were not changed). Everything runs locally; nothing is deployed, pushed, or sent to mainnet.

| Folder | What it is |
|---|---|
| `besu-official/` (not in git) | Official Besu 26.12.1 release: download `besu-26.12.1.tar.gz` from https://github.com/besu-eth/besu/releases/tag/26.12.1 and check SHA-256 `4783f63c72b534f89494267513b7e1d25d4c4ab6499a02c9c92e6c2a110b6df2` |
| `measure/` | Rerun of the 33-transaction pre/post-fork gas comparison on the official release, plus the audit replay network. [NOTES.md](measure/NOTES.md), [COMPARISON.md](measure/COMPARISON.md) |
| `audit/` | `glamaudit`: static risk flags (source + bytecode), measured replay of sample transactions before/after the fork, HTML + Markdown reports |
| `api/` | `glamapi`: readiness/audit HTTP API with a pluggable payment gate (`disabled`, `test-l402`, `test-x402`; no live gate) |
| `guide/` | [Optimization guide](guide/OPTIMIZATION.md) tied to the measured findings |
| `monitor/` | `refresh.sh`: pulls public mainnet readiness data from the monitor's read-only mainnet mode |
| `offer/` | [Draft offer](offer/OFFER.md) with **proposed** prices for the owner to confirm |
| `reports/` | Sample reports: HybridHash (mainnet contract) and the RiskProbe hardcoded-gas demo |
| `site/` | The static website as deployed to https://genesis-glamsterdam.netlify.app (no build step; `netlify.toml` publishes the folder) |
| `site/enquire.html` | Enquiry form (Netlify Forms, form name `enquiry`, honeypot `bot-field`); the same form is embedded on the pricing page. Submissions are stored in the Netlify project's Forms tab |
| `docs/screens/` | Screenshots of the live site |
| `data/` | Measured results and monitor snapshots used by everything above |

## Quick start

```bash
# tests (35): static rules, model/report, API + payment gates, site checks
python3 -m unittest discover -s tests -t .

# static scan / report
cd audit && python3 -m glamaudit scan --source contracts/src/RiskProbe.sol
python3 -m glamaudit scan --address 0x079c0ece1e13cc9b92427b8a569b78f8406abaa5   # read-only eth_getCode
python3 -m glamaudit report --spec specs/hybridhash.json --measurements ../data/audit-replay-official.json --out-dir ../reports

# measured replay of your own transactions (local private network only; refuses anything else)
../measure/run-audit-replay.sh          # starts 4 nodes on 127.0.0.1, runs pre/post, stops them

# API (127.0.0.1:18899)
cd ../api && GLAM_PAYMENTS=test-l402 python3 -m glamapi

# monitor data, site data and the deployable zip
../monitor/refresh.sh && ../scripts/package-site.sh   # -> glamsterdam-suite-site.zip
```

A replay spec lists contract artifacts and transactions; see `audit/specs/hybridhash.json` and `audit/glamaudit/replay.py`.

## Limits

- The Amsterdam rules measured are Besu 26.12.1's; other clients were not tested.
- Source flags are pattern matches; this is a gas impact review, not a security audit.
- Payments run in test mode only. Prices are proposals.
- The approval-gated vault is shown as "coming later, pending audit" with no deposit or wallet flow.
- The site's address check calls a public RPC (ethereum-rpc.publicnode.com) from the visitor's browser; the source scan runs entirely in the page.

## Not in this repository

Besu binaries and the release tarball, local chain data and throwaway test keys (`measure/testnet/network/`), Foundry build output (`out/`, `cache/`; rebuild with `forge build`), run logs, zips and caches. Some scripts default to local paths under `/workspace` (the five glamsterdam-* projects and the HybridHash artifact); override them with the environment variables documented in each script.
