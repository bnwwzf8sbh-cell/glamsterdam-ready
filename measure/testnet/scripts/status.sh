#!/usr/bin/env bash
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; NET="$ROOT/network"
N=$(python3 -c "import json;print(json.load(open('$NET/network.json'))['nodes'])")
for i in $(seq 1 "$N"); do
  RPC=$((18544 + i))
  rpc() { curl -s -m 3 -H 'Content-Type: application/json' -d "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"$1\",\"params\":$2}" http://127.0.0.1:$RPC; }
  B=$(rpc eth_getBlockByNumber '["latest",false]' | python3 -c "import sys,json;b=json.load(sys.stdin)['result'];print(int(b['number'],16),int(b['timestamp'],16))" 2>/dev/null || echo "down")
  P=$(rpc net_peerCount '[]' | python3 -c "import sys,json;print(int(json.load(sys.stdin)['result'],16))" 2>/dev/null || echo "-")
  echo "node$i rpc :$RPC block/timestamp: $B peers: $P"
done
