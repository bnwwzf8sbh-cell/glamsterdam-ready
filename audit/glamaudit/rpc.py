"""Read-only JSON-RPC helper (eth_getCode / eth_chainId only). Never signs or sends transactions."""
from __future__ import annotations

import json, urllib.request

DEFAULT_RPC = "https://ethereum-rpc.publicnode.com"
ALLOWED = {"eth_getCode", "eth_chainId", "eth_blockNumber"}


def rpc(url: str, method: str, params: list, timeout: float = 15) -> object:
    if method not in ALLOWED:
        raise ValueError(f"{method} is not an allowed read-only method")
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, data=body, headers={"content-type": "application/json", "user-agent": "glamaudit/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(out["error"])
    return out["result"]


def get_code(address: str, url: str = DEFAULT_RPC) -> str:
    if not (address.startswith("0x") and len(address) == 42):
        raise ValueError("address must be 0x + 40 hex characters")
    int(address[2:], 16)
    return rpc(url, "eth_getCode", [address, "latest"])
