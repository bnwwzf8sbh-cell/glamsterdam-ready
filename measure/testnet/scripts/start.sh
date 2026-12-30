#!/usr/bin/env bash
# Start every node of ./network. RPC and P2P bind to 127.0.0.1 only.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; NET="$ROOT/network"
BESU="${BESU_BIN:-/workspace/glamsterdam-projects/work/besu-dist/bin/besu}"
HEAP="${NODE_HEAP:-512m}"
export JAVA_HOME="${JAVA_HOME:-/workspace/glamsterdam-projects/work/tools/jdk}"
[ -f "$NET/network.json" ] || { echo "run scripts/setup.py first"; exit 1; }
N=$(python3 -c "import json;print(json.load(open('$NET/network.json'))['nodes'])")
AMS=$(python3 -c "import json;print(json.load(open('$NET/network.json'))['amsterdamTime'])")
if [ "$AMS" -gt 0 ] && [ "$AMS" -lt "$(date +%s)" ] && [ ! -d "$NET/node1/data/database" ]; then
  echo "warning: amsterdamTime $AMS is already in the past; the chain will start post-fork (use setup.py --force for a pre-fork window)"
fi
# Static peering (discovery off): every node dials every other node on 127.0.0.1.
python3 - "$NET" "$N" <<'EOF'
import json, sys
net, n = sys.argv[1], int(sys.argv[2])
enodes = [f"enode://{open(f'{net}/node{i}/data/key.pub').read().strip().removeprefix('0x')}@127.0.0.1:{30312 + i}" for i in range(1, n + 1)]
for i in range(1, n + 1):
    json.dump([e for j, e in enumerate(enodes, 1) if j != i], open(f"{net}/node{i}/data/static-nodes.json", "w"))
EOF
for i in $(seq 1 "$N"); do
  D="$NET/node$i"; PIDF="$D/besu.pid"
  if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then echo "node$i already running"; continue; fi
  P2P=$((30312 + i)); RPC=$((18544 + i))
  JAVA_OPTS="-Xmx$HEAP -XX:+UseSerialGC" BESU_OPTS="-Xmx$HEAP" setsid nohup "$BESU" \
    --data-path="$D/data" --genesis-file="$NET/genesis.json" --node-private-key-file="$D/data/key" \
    --sync-mode=FULL --p2p-host=127.0.0.1 --p2p-interface=127.0.0.1 --p2p-port=$P2P \
    --rpc-http-enabled --rpc-http-host=127.0.0.1 --rpc-http-port=$RPC \
    --rpc-http-api=ETH,NET,WEB3,QBFT,TXPOOL,DEBUG --host-allowlist=localhost,127.0.0.1 \
    --rpc-ws-enabled=false --metrics-enabled=false --engine-rpc-enabled=false \
    --min-gas-price=0 --tx-pool-min-gas-price=0 --logging=INFO --discovery-enabled=false --static-nodes-file="$D/data/static-nodes.json" --sync-min-peers=1 > "$D/besu.log" 2>&1 &
  echo $! > "$PIDF"; echo "node$i pid $(cat "$PIDF") rpc http://127.0.0.1:$RPC p2p 127.0.0.1:$P2P"
done
