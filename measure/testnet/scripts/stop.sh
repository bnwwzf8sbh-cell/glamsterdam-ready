#!/usr/bin/env bash
# Stop only the nodes this testnet started (by recorded pid).
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; NET="$ROOT/network"
for PIDF in "$NET"/node*/besu.pid; do
  [ -f "$PIDF" ] || continue
  PID=$(cat "$PIDF")
  if kill -0 "$PID" 2>/dev/null && grep -q besu "/proc/$PID/cmdline" 2>/dev/null; then
    kill "$PID"; for _ in $(seq 1 30); do kill -0 "$PID" 2>/dev/null || break; sleep 1; done
    kill -0 "$PID" 2>/dev/null && kill -9 "$PID"
    echo "stopped $(basename "$(dirname "$PIDF")") ($PID)"
  fi
  rm -f "$PIDF"
done
