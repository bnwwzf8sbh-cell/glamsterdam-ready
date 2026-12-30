"""Replay sample transactions before and after the Amsterdam fork on the local private network.

Reuses the measured-receipt Runner from glamsterdam-gas-comparison (vendored copy in measure/gas-comparison).
A spec is JSON:
{
  "title": "HybridHash",
  "contracts": {"hh": {"artifact": "path/to/Foundry.json", "args": []}},
  "transactions": [
    {"name": "deploy HybridHash", "deploy": "hh"},
    {"name": "sha512 of 64 bytes", "contract": "hh", "function": "sha512", "args": ["0x11..."], "from": 0, "value": 0}
  ]
}
Argument helpers: "$account0".."$account3" (test accounts), "$new" (a fresh, never-used address),
"$contract:<id>" (address of a deployed spec contract). Hex strings are passed to bytes parameters as bytes.
"""
from __future__ import annotations

import argparse, json, sys, time
from pathlib import Path

sys.dont_write_bytecode = True
from . import SUITE  # noqa: E402

sys.path.insert(0, str(SUITE / "measure" / "gas-comparison"))
from gascompare.run import Runner, TxFailed, artifact, head_ts  # noqa: E402
from eth_account import Account  # noqa: E402
from web3 import Web3  # noqa: E402
from web3.middleware import ExtraDataToPOAMiddleware  # noqa: E402

LOCAL_HOSTS = ("127.0.0.1", "localhost")


def resolve(spec_path: Path, p: str) -> Path:
    q = Path(p)
    return q if q.is_absolute() else (spec_path.parent / q).resolve()


def convert(arg, abi_type: str, r: Runner, deployed: dict):
    if isinstance(arg, str):
        if arg.startswith("$account"):
            return r.accts[int(arg.removeprefix("$account"))].address
        if arg == "$new":
            return Account.create().address
        if arg.startswith("$contract:"):
            return deployed[arg.split(":", 1)[1]].address
        if abi_type.startswith("bytes") and arg.startswith("0x"):
            return bytes.fromhex(arg[2:])
        if abi_type.startswith(("uint", "int")):
            return int(arg, 0)
    if isinstance(arg, list):
        inner = abi_type[:-2] if abi_type.endswith("[]") else abi_type
        return [convert(x, inner, r, deployed) for x in arg]
    return arg


def run_spec(r: Runner, spec: dict, spec_path: Path) -> list[dict]:
    deployed, abis = {}, {}
    start = len(r.rows)
    for cid, c in spec["contracts"].items():
        abis[cid] = artifact(resolve(spec_path, c["artifact"]))
    for t in spec["transactions"]:
        acct = r.accts[t.get("from", 0)]
        name = f"{spec['title']}: {t['name']}"
        try:
            if "deploy" in t:
                cid = t["deploy"]; abi, binary = abis[cid]
                ctor = next((x for x in abi if x["type"] == "constructor"), {"inputs": []})
                args = [convert(a, i["type"], r, deployed) for a, i in zip(spec["contracts"][cid].get("args", []), ctor["inputs"])]
                deployed[cid] = r.deploy(name, acct, abi, binary, *args, value=t.get("value", 0))
            else:
                c = deployed[t["contract"]]
                fn_abi = next(x for x in c.abi if x.get("name") == t["function"] and x["type"] == "function")
                args = [convert(a, i["type"], r, deployed) for a, i in zip(t.get("args", []), fn_abi["inputs"])]
                r.call(name, acct, getattr(c.functions, t["function"])(*args), value=t.get("value", 0))
        except TxFailed as exc:
            print(f"  [{r.phase}] deployment failed ({exc}); later transactions of this spec skipped", flush=True)
            break
        except KeyError as exc:
            print(f"  [{r.phase}] {name}: skipped, missing {exc}", flush=True)
    for row in r.rows[start:]:
        row["spec"] = spec["title"]
    return r.rows[start:]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="glamaudit replay")
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--testnet", default=str(SUITE / "measure" / "testnet"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--margin", type=int, default=60)
    a = ap.parse_args(argv)
    net = Path(a.testnet) / "network"
    meta = json.loads((net / "network.json").read_text())
    rpc = meta["rpc"][0]
    if not any(h in rpc for h in LOCAL_HOSTS):
        print("refusing: replay only runs against a local test network", file=sys.stderr)
        return 2
    keys = [k["privateKey"] for k in json.loads((net / "test-accounts.json").read_text())]
    w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 30}))
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    if w3.eth.chain_id != meta["chainId"] or w3.eth.chain_id == 1:
        print("refusing: chain id mismatch", file=sys.stderr)
        return 2
    fork = meta["amsterdamTime"]
    if fork == 0 or head_ts(w3) > fork - a.margin:
        print(f"chain head too close to amsterdamTime {fork}; run setup.py --force with a fresh delay", file=sys.stderr)
        return 2
    specs = [(Path(p), json.loads(Path(p).read_text())) for p in a.specs]
    rows = []
    pre = Runner(w3, keys, "pre")
    for p, s in specs:
        rows += run_spec(pre, s, p)
    if any(x["blockTimestamp"] >= fork for x in pre.rows):
        print("pre-phase transactions landed after the fork; increase the delay", file=sys.stderr)
        return 3
    while head_ts(w3) < fork + 4:
        time.sleep(2)
    post = Runner(w3, keys, "post")
    for p, s in specs:
        rows += run_spec(post, s, p)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"client": w3.client_version, "chainId": meta["chainId"], "amsterdamTime": fork,
                               "measuredAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                               "rebroadcasts": pre.rebroadcasts + post.rebroadcasts,
                               "specs": [s["title"] for _, s in specs], "rows": rows}, indent=2))
    print(f"wrote {out}")
    return 0
