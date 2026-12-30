#!/usr/bin/env python3
"""Generate a fresh private Glamsterdam (Amsterdam) QBFT test network.

Everything secret is generated here, at setup time, into ./network (git-ignored):
validator node keys (by besu operator generate-blockchain-config) and throwaway
EOA test accounts (by eth_account). Nothing is reused from any real wallet.
"""
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NET = ROOT / "network"
DEFAULT_BESU = os.environ.get("BESU_BIN", "/workspace/glamsterdam-projects/work/besu-dist/bin/besu")

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nodes", type=int, default=4, help="number of QBFT validators (>=4 tolerates one fault)")
    ap.add_argument("--chain-id", type=int, default=2026011427)
    ap.add_argument("--amsterdam-delay", type=int, default=240,
                    help="seconds after setup when Amsterdam activates (0 = active from genesis)")
    ap.add_argument("--block-period", type=int, default=2)
    ap.add_argument("--accounts", type=int, default=4, help="throwaway funded test accounts")
    ap.add_argument("--force", action="store_true", help="replace an existing ./network")
    ap.add_argument("--besu", default=DEFAULT_BESU)
    a = ap.parse_args()

    if NET.exists():
        if not a.force:
            print(f"{NET} exists; pass --force to regenerate (stop the network first)", file=sys.stderr)
            return 1
        shutil.rmtree(NET)
    NET.mkdir(parents=True)
    os.chmod(NET, 0o700)

    from eth_account import Account
    accounts = [Account.create() for _ in range(a.accounts)]
    keys = [{"address": acct.address, "privateKey": acct.key.hex()} for acct in accounts]
    kf = NET / "test-accounts.json"
    kf.write_text(json.dumps(keys, indent=2))
    os.chmod(kf, 0o600)

    now = int(time.time())
    amsterdam = 0 if a.amsterdam_delay == 0 else now + a.amsterdam_delay
    cfg = {
        "genesis": {
            "config": {
                "chainId": a.chain_id,
                "berlinBlock": 0, "londonBlock": 0,
                "shanghaiTime": 0, "cancunTime": 0, "pragueTime": 0, "osakaTime": 0,
                "amsterdamTime": amsterdam,
                "qbft": {"blockperiodseconds": a.block_period, "epochlength": 30000,
                         "requesttimeoutseconds": max(4, 2 * a.block_period)},
            },
            "nonce": "0x0",
            "timestamp": hex(now),
            "gasLimit": hex(60_000_000),
            "difficulty": "0x1",
            "mixHash": "0x63746963616c2062797a616e74696e65206661756c7420746f6c6572616e6365",
            "coinbase": "0x0000000000000000000000000000000000000000",
            "alloc": {k["address"][2:].lower(): {"balance": hex(1_000_000 * 10**18)} for k in keys},
        },
        "blockchain": {"nodes": {"generate": True, "count": a.nodes}},
    }
    (NET / "qbft-config.json").write_text(json.dumps(cfg, indent=2))
    env = dict(os.environ)
    env.setdefault("JAVA_HOME", "/workspace/glamsterdam-projects/work/tools/jdk")
    out = NET / "generated"
    subprocess.run([a.besu, "operator", "generate-blockchain-config",
                    f"--config-file={NET / 'qbft-config.json'}", f"--to={out}", "--private-key-file-name=key"],
                   check=True, stdout=subprocess.DEVNULL, env=env)
    shutil.copy(out / "genesis.json", NET / "genesis.json")
    node_dirs = sorted((out / "keys").iterdir())
    for i, nd in enumerate(node_dirs, start=1):
        d = NET / f"node{i}"
        (d / "data").mkdir(parents=True)
        shutil.copy(nd / "key", d / "data" / "key")
        shutil.copy(nd / "key.pub", d / "data" / "key.pub")
        os.chmod(d / "data" / "key", 0o600)
    shutil.rmtree(out / "keys")
    meta = {"chainId": a.chain_id, "amsterdamTime": amsterdam, "genesisTime": now,
            "nodes": len(node_dirs), "blockPeriod": a.block_period,
            "rpc": [f"http://127.0.0.1:{18545 + i}" for i in range(len(node_dirs))],
            "accounts": [k["address"] for k in keys]}
    (NET / "network.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
