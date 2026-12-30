"""glamaudit CLI.

  python3 -m glamaudit scan --source X.sol            # static risk flags (JSON)
  python3 -m glamaudit scan --address 0x... [--rpc URL]  # read-only eth_getCode + bytecode heuristics
  python3 -m glamaudit replay SPEC.json... --out measurements.json   # local private network only
  python3 -m glamaudit report --spec SPEC.json --measurements M.json --out-dir DIR [--address 0x...]
  python3 -m glamaudit model                          # print the measured gas model
"""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

sys.dont_write_bytecode = True
from . import SUITE  # noqa: E402
from .static import scan_source, scan_bytecode  # noqa: E402
from .model import build_model, pairs, DEFAULT_RESULTS  # noqa: E402
from . import report as rep, rpc  # noqa: E402


def cmd_scan(a):
    out = {}
    if a.source:
        out["source"] = scan_source(Path(a.source).read_text())
    if a.address:
        out["bytecode"] = scan_bytecode(rpc.get_code(a.address, a.rpc))
    print(json.dumps(out, indent=2))
    return 0


def make_report(spec_path: Path, measurements: Path, out_dir: Path, address: str | None = None, rpc_url: str = rpc.DEFAULT_RPC,
                results: Path = DEFAULT_RESULTS, notes: list[str] | None = None, slug: str | None = None) -> dict:
    spec = json.loads(spec_path.read_text())
    m = json.loads(measurements.read_text())
    model = build_model(results, extra_rows=m["rows"])
    measured = [r for r in pairs(m["rows"]).values() if r.get("spec") == spec["title"]]
    src = spec.get("source")
    src_path = (spec_path.parent / src).resolve() if src and not Path(src).is_absolute() else (Path(src) if src else None)
    findings = scan_source(src_path.read_text()) if src_path and src_path.exists() else []
    art_path = Path(next(iter(spec["contracts"].values()))["artifact"])
    art_path = art_path if art_path.is_absolute() else (spec_path.parent / art_path).resolve()
    art = json.loads(art_path.read_text())
    runtime = art["deployedBytecode"]["object"].removeprefix("0x")
    abi = art["abi"]
    pure_only = all(x.get("stateMutability") in ("pure", "view") for x in abi if x["type"] == "function")
    ctx = {"title": spec["title"], "target": spec.get("mainnetAddress") or address or "source + local deployment",
           "sourcePath": src_path.name if src_path else None, "findings": findings, "measured": measured,
           "runtimeBytes": len(runtime) // 2, "client": m.get("client"), "pureOnly": pure_only, "notes": list(notes or [])}
    addr = address or spec.get("mainnetAddress")
    if addr:
        try:
            code = rpc.get_code(addr, rpc_url).removeprefix("0x")
            ctx["bytecode"] = scan_bytecode(code)
            strip = lambda h: h[: -2 * (int(h[-4:], 16) + 2)] if len(h) > 4 else h  # drop CBOR metadata
            ctx["codeMatch"] = strip(code.lower()) == strip(runtime.lower())
            ctx["notes"].append(f"Mainnet bytecode for {addr} was read with eth_getCode from {rpc_url} (read-only).")
        except Exception as exc:  # noqa: BLE001
            ctx["notes"].append(f"Could not read mainnet bytecode for {addr}: {exc}")
    out = rep.build(ctx, model)
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = slug or spec["title"].lower().replace(" ", "-")
    (out_dir / f"{slug}-report.md").write_text(out["markdown"])
    (out_dir / f"{slug}-report.html").write_text(out["html"])
    (out_dir / f"{slug}-report.json").write_text(json.dumps(out["data"], indent=2, default=str))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="glamaudit")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("--source"); s.add_argument("--address"); s.add_argument("--rpc", default=rpc.DEFAULT_RPC)
    sub.add_parser("replay", add_help=False)
    r = sub.add_parser("report"); r.add_argument("--spec", required=True); r.add_argument("--measurements", required=True)
    r.add_argument("--out-dir", required=True); r.add_argument("--address"); r.add_argument("--rpc", default=rpc.DEFAULT_RPC)
    r.add_argument("--results", default=str(DEFAULT_RESULTS))
    sub.add_parser("model")
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "replay":
        from .replay import main as replay_main
        return replay_main(argv[1:])
    a = ap.parse_args(argv)
    if a.cmd == "scan":
        return cmd_scan(a)
    if a.cmd == "report":
        out = make_report(Path(a.spec), Path(a.measurements), Path(a.out_dir), a.address, a.rpc, Path(a.results))
        print(f"wrote report for {out['data']['title']} to {a.out_dir}")
        return 0
    if a.cmd == "model":
        print(json.dumps(build_model()["params"], indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
