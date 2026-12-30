#!/usr/bin/env python3
"""Run the same transaction suite before and after the Amsterdam fork on the local Glamsterdam
testnet and report measured gasUsed from receipts. Only receipt values are reported.

Phases: 'pre' must run while the chain head is still before amsterdamTime; the tool then waits
for the fork and runs the identical suite again with fresh deployments ('post').
"""
from __future__ import annotations

import argparse, json, os, sys, time
from pathlib import Path

from eth_account import Account
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

HERE = Path(__file__).resolve().parent.parent
DEFAULT_TESTNET = Path(os.environ.get("TESTNET_DIR", "/workspace/glamsterdam-projects/glamsterdam-testnet"))
HYBRID_ARTIFACT = Path(os.environ.get("HYBRID_HASH_ARTIFACT", "/workspace/hybrid-hash-contract/out/HybridHash.sol/HybridHash.json"))
VAULT_OUT = Path(os.environ.get("VAULT_OUT", "/workspace/glamsterdam-projects/glamsterdam-approval-vault/out"))


TX_GAS_CAP = 16_777_216  # EIP-7825


class TxFailed(RuntimeError):
    pass


def artifact(path: Path):
    d = json.loads(path.read_text())
    return d["abi"], d["bytecode"]["object"]


class Runner:
    def __init__(self, w3: Web3, keys: list[str], phase: str):
        self.w3, self.phase = w3, phase
        self.accts = [Account.from_key(k) for k in keys]
        self.rows: list[dict] = []
        self.chain_id = w3.eth.chain_id
        self.rebroadcasts = 0

    def send(self, name: str, acct, tx: dict) -> dict:
        tx = dict(tx)
        tx.setdefault("value", 0)
        tx["from"] = acct.address
        tx["chainId"] = self.chain_id
        tx["nonce"] = self.w3.eth.get_transaction_count(acct.address, "pending")
        tx.pop("gas", None)
        # Gas limit from eth_estimateGas (+25%), capped at the EIP-7825 per-tx limit. The same rule is
        # used before and after the fork; gasUsed from the receipt is what gets reported.
        est_tx = {k: v for k, v in tx.items() if k in ("from", "to", "data", "value", "accessList")}
        try:
            est = self.w3.eth.estimate_gas(est_tx)
            tx["gas"] = min(TX_GAS_CAP, est * 5 // 4 + 5_000)
        except Exception as exc:  # noqa: BLE001
            print(f"  [{self.phase}] {name:<40} estimateGas failed: {str(exc)[:120]}; sending with cap", flush=True)
            tx["gas"] = TX_GAS_CAP
        base = self.w3.eth.get_block("latest")["baseFeePerGas"]
        tx["maxFeePerGas"] = base * 2 + 10**9
        tx["maxPriorityFeePerGas"] = 10**9
        signed = acct.sign_transaction(tx)
        h = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        rc = None
        for attempt in range(8):
            try:
                rc = self.w3.eth.wait_for_transaction_receipt(h, timeout=20)
                break
            except Exception:  # noqa: BLE001 - not mined yet: re-broadcast the identical signed tx
                self.rebroadcasts += 1
                print(f"  [{self.phase}] {name}: not mined after 20s, re-broadcasting the same signed tx", flush=True)
                try:
                    self.w3.eth.send_raw_transaction(signed.raw_transaction)
                except Exception as exc:  # noqa: BLE001 - e.g. already known
                    print(f"    re-broadcast: {str(exc)[:100]}", flush=True)
        if rc is None:
            raise RuntimeError(f"{name}: transaction {h.hex()} not mined")
        blk = self.w3.eth.get_block(rc["blockNumber"])
        row = {"phase": self.phase, "name": name, "status": rc["status"], "gasUsed": rc["gasUsed"],
               "block": rc["blockNumber"], "blockTimestamp": blk["timestamp"], "tx": h.hex(),
               "logs": len(rc["logs"])}
        self.rows.append(row)
        row["gasLimit"] = tx["gas"]
        print(f"  [{self.phase}] {name:<40} gasUsed={rc['gasUsed']:>9} limit={tx['gas']:>9} status={rc['status']} block={rc['blockNumber']}", flush=True)
        return rc

    def deploy(self, name, acct, abi, bytecode, *args, value=0):
        c = self.w3.eth.contract(abi=abi, bytecode=bytecode)
        data = c.constructor(*args).build_transaction({"from": acct.address, "gas": 8_000_000, "nonce": 0, "maxFeePerGas": 1, "maxPriorityFeePerGas": 1})["data"]
        rc = self.send(name, acct, {"data": data, "value": value})
        if rc["status"] != 1:
            raise TxFailed(name)
        return self.w3.eth.contract(address=rc["contractAddress"], abi=abi)

    def call(self, name, acct, fn, value=0, **extra):
        data = fn.build_transaction({"from": acct.address, "gas": 8_000_000, "nonce": 0, "maxFeePerGas": 1, "maxPriorityFeePerGas": 1})["data"]
        return self.send(name, acct, {"to": fn.address, "data": data, "value": value, **extra})


def suite(r: Runner):
    w3 = r.w3
    a, b, c = r.accts[0], r.accts[1], r.accts[2]
    fresh = Account.create().address  # receives value only; key discarded
    r.send("eth transfer to existing EOA", a, {"to": b.address, "value": 10**15, })
    r.send("eth transfer to new account", a, {"to": fresh, "value": 10**15, })
    r.send("self-transfer", a, {"to": a.address, "value": 10**15, })
    r.send("calldata 1 KiB non-zero to EOA", a, {"to": b.address, "data": "0x" + "ab" * 1024})
    r.send("calldata 1 KiB zero to EOA", a, {"to": b.address, "data": "0x" + "00" * 1024})

    probe_abi, probe_bin = artifact(HERE / "contracts/out/GasProbe.sol/GasProbe.json")
    p = r.deploy("deploy GasProbe", a, probe_abi, probe_bin)
    f = p.functions
    r.call("SSTORE zero->non-zero", a, f.storeNew(1, 42))
    r.call("SSTORE non-zero->non-zero", a, f.storeUpdate(1, 43))
    r.call("SSTORE non-zero->zero (refund)", a, f.storeClear(1))
    r.call("SSTORE 20 new slots", a, f.storeMany(100, 20))
    r.call("SLOAD 20 cold slots (tx)", a, f.coldReads(100, 20))
    r.call("keccak loop x200", a, f.hashLoop(200))
    r.call("emit 10 logs", a, f.emitLogs(10))
    r.call("CREATE child contract", a, f.createChild())
    others = [Account.create().address for _ in range(10)]
    r.call("BALANCE of 10 cold accounts", a, f.extBalances(others))
    r.call("CALL with value to new account", a, f.payout(Account.create().address), value=10**15)
    r.call("calldata 4 KiB to contract", a, f.sink(b"\xab" * 4096))
    acl = [{"address": p.address, "storageKeys": ["0x" + (Web3.solidity_keccak(["uint256", "uint256"], [100 + i, 0]).hex().removeprefix("0x")) for i in range(5)]}]
    r.call("access-list tx: 20 cold reads, 5 keys listed", a, f.coldReads(100, 20), accessList=acl)

    def section(fn):
        try:
            fn()
        except TxFailed as exc:
            print(f"  [{r.phase}] deployment failed ({exc}); dependent calls skipped", flush=True)

    def hybrid():
        if not HYBRID_ARTIFACT.exists():
            print("  HybridHash artifact not found; skipped", flush=True)
            return
        habi, hbin = artifact(HYBRID_ARTIFACT)
        h = r.deploy("deploy HybridHash", a, habi, hbin)
        r.call("HybridHash.hybrid(iter=20, len=64) as tx", a, h.functions.hybrid(b"password", b"saltsalt", 20, 64))
        r.call("HybridHash.sha512(64 bytes) as tx", a, h.functions.sha512(b"\x11" * 64))
    section(hybrid)

    fabric = VAULT_OUT / "FabricV1Storage.sol/FabricV1Storage.json"
    vault = VAULT_OUT / "ApprovalGatedVault.sol/ApprovalGatedVault.json"
    def fab():
        if not fabric.exists():
            return
        fabi, fbin = artifact(fabric)
        fs = r.deploy("deploy FabricV1Storage", a, fabi, fbin, b.address)
        r.call("FabricV1Storage.approve", b, fs.functions.approve())
        r.call("FabricV1Storage.activate", a, fs.functions.activate())
        r.call("FabricV1Storage.set", a, fs.functions.set(7))
    section(fab)

    def vlt():
        if not vault.exists():
            return
        vabi, vbin = artifact(vault)
        v = r.deploy("deploy ApprovalGatedVault", a, vabi, vbin, b.address, 0, 86400)
        r.send("vault deposit 1 ETH", c, {"to": v.address, "value": 10**18, })
        r.call("vault proposeWithdraw", a, v.functions.proposeWithdraw(c.address, 10**17))
        pid = v.functions.proposalCount().call()
        r.call("vault approve", b, v.functions.approve(pid))
        r.call("vault execute withdraw", a, v.functions.execute(pid))
        r.call("vault proposeSetValue", a, v.functions.proposeSetValue(99))
        pid = v.functions.proposalCount().call()
        r.call("vault approve (2)", b, v.functions.approve(pid))
        r.call("vault execute setValue", a, v.functions.execute(pid))
    section(vlt)


def head_ts(w3):
    return w3.eth.get_block("latest")["timestamp"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--testnet", default=str(DEFAULT_TESTNET))
    ap.add_argument("--rpc", default=None)
    ap.add_argument("--out", default=str(HERE / "results"))
    ap.add_argument("--margin", type=int, default=90, help="seconds of pre-fork window the pre phase needs")
    a = ap.parse_args()
    net = Path(a.testnet) / "network"
    meta = json.loads((net / "network.json").read_text())
    keys = [k["privateKey"] for k in json.loads((net / "test-accounts.json").read_text())]
    w3 = Web3(Web3.HTTPProvider(a.rpc or meta["rpc"][0], request_kwargs={"timeout": 30}))
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)  # QBFT extraData
    fork = meta["amsterdamTime"]
    if fork == 0 or head_ts(w3) > fork - a.margin:
        print(f"chain head is too close to / past amsterdamTime {fork}; re-run testnet setup.py --force with a fresh delay", file=sys.stderr)
        return 2
    rows = []
    print(f"pre-fork phase (fork at {fork}, head {head_ts(w3)})", flush=True)
    pre = Runner(w3, keys, "pre"); suite(pre); rows += pre.rows
    bad = [x for x in pre.rows if x["blockTimestamp"] >= fork]
    if bad:
        print(f"{len(bad)} pre-fork txs landed after the fork; increase the delay", file=sys.stderr)
        return 3
    while head_ts(w3) < fork + 4:
        time.sleep(2)
    print(f"post-fork phase (head {head_ts(w3)})", flush=True)
    post = Runner(w3, keys, "post"); suite(post); rows += post.rows
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    client = w3.client_version
    result = {"client": client, "chainId": meta["chainId"], "amsterdamTime": fork,
              "rebroadcasts": pre.rebroadcasts + post.rebroadcasts, "rows": rows}
    (out / f"gas-{stamp}.json").write_text(json.dumps(result, indent=2))
    md = [f"# Gas before vs after Amsterdam (measured receipts)\n", f"Client: `{client}`, chain id {meta['chainId']}, amsterdamTime {fork}\n",
          "| Transaction | Pre-fork gasUsed | Post-fork gasUsed | Delta | Delta % |", "|---|---:|---:|---:|---:|"]
    by = {}
    for x in rows:
        by.setdefault(x["name"], {})[x["phase"]] = x
    for name, d in by.items():
        if "pre" in d and "post" in d:
            g0, g1 = d["pre"]["gasUsed"], d["post"]["gasUsed"]
            st = "" if d["pre"]["status"] == d["post"]["status"] == 1 else f" (status {d['pre']['status']}/{d['post']['status']})"
            md.append(f"| {name}{st} | {g0:,} | {g1:,} | {g1 - g0:+,} | {(g1 - g0) / g0 * 100:+.1f}% |")
    (out / f"gas-{stamp}.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
