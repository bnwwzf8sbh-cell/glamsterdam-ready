#!/usr/bin/env bash
# Rerun the 33-transaction pre/post Amsterdam gas comparison on the official Besu 26.12.1 release.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
export BESU_BIN="$HERE/../besu-official/besu-26.12.1/bin/besu"
export JAVA_HOME=/workspace/glamsterdam-projects/work/tools/jdk
export TESTNET_DIR="$HERE/testnet"
cd "$HERE/testnet" && python3 scripts/setup.py --force --amsterdam-delay 300 --besu "$BESU_BIN" && ./scripts/start.sh
sleep 25
./scripts/status.sh || true
cd "$HERE/gas-comparison" && python3 -m gascompare.run --testnet "$TESTNET_DIR" --out "$HERE/results-official"
RC=$?
cd "$HERE/testnet" && ./scripts/status.sh || true
grep -c IllegalStateException network/node*/besu.log || true
./scripts/stop.sh
echo "DONE rc=$RC"
