# Test results (30 Dec 2026)

| Suite | Result |
|---|---|
| `python3 -m unittest discover -s tests -t .` (static rules 9, model/report 6, API + payment gates 13, site 7) | **35/35 passed** |
| Official Besu 26.12.1 gas run (33 transactions x 2 phases) | 66/66 succeeded, 0 re-broadcasts; 31/33 identical to the snapshot build, 2 differ by 12-24 gas (random-address calldata) |
| Audit replay on Besu 26.12.1 (HybridHash 7 txs + RiskProbe 4 txs, x 2 phases) | 22 mined; the 60,000-gas fixed call succeeded before the fork and reverted after it, as the hardcoded-gas flag predicts |
| Live API smoke test, `test-l402` mode on 127.0.0.1:18899 | health 200; paid route 402 -> test pay -> retry 200; unpaid address route 402; server stopped |
| Website, headless Chrome, 9 routes x desktop/mobile + dark | no load errors; Back: pricing -> audit -> overview, direct-opened page -> overview |
| Existing readiness monitor tests (read-only run) | 24/24 passed |
| Vendored gas-comparison tests | 5/5 passed |

No mainnet transactions were sent. Mainnet access was read-only: eth_getCode for HybridHash 0x079c0ece1e13cc9b92427b8a569b78f8406abaa5 (bytecode matches the compiled artifact) and the monitor's public-endpoint checks.
