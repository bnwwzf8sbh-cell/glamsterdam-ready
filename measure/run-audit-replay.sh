#!/usr/bin/env bash
# Replay the audit sample specs (HybridHash + RiskProbe) before/after the fork on official Besu 26.12.1.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; SUITE="$HERE/.."
export BESU_BIN="$SUITE/besu-official/besu-26.12.1/bin/besu"
export JAVA_HOME=/workspace/glamsterdam-projects/work/tools/jdk
cd "$HERE/testnet" && python3 scripts/setup.py --force --amsterdam-delay 200 --besu "$BESU_BIN" >/dev/null && ./scripts/start.sh
sleep 25
cd "$SUITE/audit" && python3 -m glamaudit replay specs/hybridhash.json specs/risk-demo.json --testnet "$HERE/testnet" --out "$SUITE/data/audit-replay-official.json"
RC=$?
cd "$HERE/testnet" && ./scripts/stop.sh
echo "DONE rc=$RC"
