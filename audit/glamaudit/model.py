"""Measured gas table and a small estimate model built from a gas-comparison results file."""
from __future__ import annotations

import json
from pathlib import Path
from . import SUITE

DEFAULT_RESULTS = SUITE / "data" / "gas-official.json"
DEFAULT_REPLAY = SUITE / "data" / "audit-replay-official.json"
EVIDENCE = {
    "eth-to-new-account": "eth transfer to new account",
    "sstore-new": "SSTORE zero->non-zero",
    "sstore-many": "SSTORE 20 new slots",
    "create-child": "CREATE child contract",
    "call-value-new": "CALL with value to new account",
    "calldata-zero": "calldata 1 KiB zero to EOA",
    "fixed-gas-call": "RiskProbe: callWithFixedGas(new slot, 60,000 gas)",
}
# runtime code size (bytes) of the contracts the suite deploys, for the deploy-cost fit
DEPLOY_ARTIFACTS = {
    "deploy GasProbe": SUITE / "measure/gas-comparison/contracts/out/GasProbe.sol/GasProbe.json",
    "deploy HybridHash": Path("/workspace/hybrid-hash-contract/out/HybridHash.sol/HybridHash.json"),
    "deploy FabricV1Storage": Path("/workspace/glamsterdam-projects/glamsterdam-approval-vault/out/FabricV1Storage.sol/FabricV1Storage.json"),
    "deploy ApprovalGatedVault": Path("/workspace/glamsterdam-projects/glamsterdam-approval-vault/out/ApprovalGatedVault.sol/ApprovalGatedVault.json"),
}


def pairs(rows: list[dict]) -> dict[str, dict]:
    by: dict[str, dict] = {}
    for x in rows:
        by.setdefault(x["name"], {})[x["phase"]] = x
    out = {}
    for name, d in by.items():
        if "pre" in d and "post" in d:
            g0, g1 = d["pre"]["gasUsed"], d["post"]["gasUsed"]
            out[name] = {"name": name, "pre": g0, "post": g1, "delta": g1 - g0, "pct": round((g1 - g0) / g0 * 100, 1),
                         "preStatus": d["pre"]["status"], "postStatus": d["post"]["status"], "spec": d["pre"].get("spec")}
    return out


def fit(points: list[tuple[float, float]]) -> tuple[float, float]:
    n = len(points)
    mx = sum(p[0] for p in points) / n; my = sum(p[1] for p in points) / n
    sxx = sum((p[0] - mx) ** 2 for p in points)
    b = sum((p[0] - mx) * (p[1] - my) for p in points) / sxx if sxx else 0.0
    return my - b * mx, b


def build_model(results_path: Path = DEFAULT_RESULTS, extra_rows: list[dict] | None = None) -> dict:
    res = json.loads(Path(results_path).read_text())
    if extra_rows is None and DEFAULT_REPLAY.exists():
        extra_rows = json.loads(DEFAULT_REPLAY.read_text())["rows"]
    table = pairs(res["rows"] + (extra_rows or []))
    deploys = []
    for name, art in DEPLOY_ARTIFACTS.items():
        if name in table and art.exists():
            d = json.loads(art.read_text())
            size = len(d["deployedBytecode"]["object"].removeprefix("0x")) // 2
            initsize = len(d["bytecode"]["object"].removeprefix("0x")) // 2
            deploys.append({"name": name, "runtimeBytes": size, "initcodeBytes": initsize, "pre": table[name]["pre"], "post": table[name]["post"]})
    a0, b0 = fit([(d["runtimeBytes"], d["pre"]) for d in deploys]) if len(deploys) >= 2 else (0, 0)
    a1, b1 = fit([(d["runtimeBytes"], d["post"]) for d in deploys]) if len(deploys) >= 2 else (0, 0)
    g = lambda n: table.get(n, {})
    params = {
        "newSlotDelta": (g("SSTORE 20 new slots").get("delta", 0)) // 20,
        "newAccountDelta": g("eth transfer to new account").get("delta"),
        "createChildDelta": g("CREATE child contract").get("delta"),
        "baseTxDelta": g("self-transfer").get("delta"),
        "deployFitPre": {"intercept": round(a0), "perRuntimeByte": round(b0, 1)},
        "deployFitPost": {"intercept": round(a1), "perRuntimeByte": round(b1, 1)},
    }
    return {"client": res.get("client"), "chainId": res.get("chainId"), "table": table, "deploys": deploys, "params": params}


def estimate_deploy(model: dict, runtime_bytes: int) -> dict:
    p0, p1 = model["params"]["deployFitPre"], model["params"]["deployFitPost"]
    pre = p0["intercept"] + p0["perRuntimeByte"] * runtime_bytes
    post = p1["intercept"] + p1["perRuntimeByte"] * runtime_bytes
    return {"runtimeBytes": runtime_bytes, "pre": int(pre), "post": int(post), "kind": "estimate",
            "basis": f"linear fit over {len(model['deploys'])} measured deployments (runtime size vs gasUsed)"}


def evidence(model: dict, key: str | None) -> dict | None:
    if not key:
        return None
    return model["table"].get(EVIDENCE.get(key, ""))
