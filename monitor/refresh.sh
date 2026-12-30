#!/usr/bin/env bash
# Refresh the public readiness monitor data from the readiness monitor's read-only mainnet mode.
# Calls only free public JSON-RPC endpoints (eth_chainId, web3_clientVersion, eth_getBlockByNumber, eth_config).
set -euo pipefail
SUITE="$(cd "$(dirname "$0")/.." && pwd)"
MONITOR="${MONITOR_DIR:-/workspace/glamsterdam-projects/glamsterdam-readiness-monitor}"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$MONITOR"
mkdir -p "$SUITE/data" "$SUITE/site/data"
python3 -B -m glamsterdam_readiness mainnet --out "$SUITE/data/monitor-mainnet.json" --page-out "$SUITE/data/monitor-page.json" > /dev/null
cp "$SUITE/data/monitor-mainnet.json" "$SUITE/site/data/monitor.json"
echo "wrote data/monitor-mainnet.json and site/data/monitor.json"
