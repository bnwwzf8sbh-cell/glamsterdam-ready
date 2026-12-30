# Test results

Run locally on 30 Dec 2026 against the running 4-node network (chain id 2026011427, built Besu `v26.12-develop-645cbad`), after its Amsterdam fork.

Command: `python3 -m unittest discover -s tests -v` ([tests/test_network.py](tests/test_network.py))

| Test | Result |
| --- | --- |
| test_amsterdam_scheduled (eth_config lists amsterdamTime) | ok |
| test_chain_id_and_peers (every node on 2026011427 with 3 peers) | ok |
| test_host_allowlist (foreign Host header refused) | ok |
| test_nodes_agree_on_head | ok |
| test_ports_bound_to_loopback_only (RPC and P2P on 127.0.0.1 only) | ok |
| test_post_fork_header_fields (blockAccessListHash and slotNumber present) | ok |

**6/6 passed.** The first run flagged `[::ffff:127.0.0.1]` (IPv4-mapped loopback) as non-loopback. The test now accepts that form too.

Also observed: blocks kept coming every 2 seconds through the fork, and the gas comparison suite (66 transactions) and the vault deployment ran against this network.
