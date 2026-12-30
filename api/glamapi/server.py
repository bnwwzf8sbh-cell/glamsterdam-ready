"""Glamsterdam readiness API (stdlib only). Binds 127.0.0.1 by default.

Free:  GET /v1/health, /v1/countdown, /v1/readiness, /v1/gas-table, /v1/pricing, /openapi.json
Paid:  POST /v1/audit/source {"source": "..."}           static risk flags with measured evidence
       POST /v1/audit/bytecode {"bytecode": "0x..."}      bytecode heuristics + deploy estimate
       GET  /v1/audit/address/<0x...>                     read-only eth_getCode, then as bytecode
       POST /v1/estimate/deploy {"runtimeBytes": n}       deploy gas before/after (model)
Test-only (present only in test payment modes): POST /v1/test/pay, POST /v1/test/x402-pay
"""
from __future__ import annotations

import argparse, json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.dont_write_bytecode = True
SUITE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(SUITE / "audit"))
from glamaudit import ACTIVATION_UNIX  # noqa: E402
from glamaudit.static import scan_source, scan_bytecode  # noqa: E402
from glamaudit.model import build_model, estimate_deploy, evidence  # noqa: E402
from glamaudit import rpc as audit_rpc  # noqa: E402
from .payments import make_gate, TestL402Gate, TestX402Gate  # noqa: E402

MAX_BODY = 512 * 1024
# Proposed per-call prices for the owner to confirm (sats for L402, US cents for x402). Test mode only.
PRICES = {"/v1/audit/source": {"sats": 500, "usdCents": 50}, "/v1/audit/bytecode": {"sats": 300, "usdCents": 30},
          "/v1/audit/address": {"sats": 300, "usdCents": 30}, "/v1/estimate/deploy": {"sats": 50, "usdCents": 5}}


class App:
    def __init__(self, gate=None, monitor_path: Path | None = None, code_fetcher=None):
        self.gate = gate or make_gate()
        self.model = build_model()
        self.monitor_path = monitor_path or SUITE / "data" / "monitor-mainnet.json"
        self.code_fetcher = code_fetcher or audit_rpc.get_code

    def price(self, route):
        p = PRICES[route]
        return p["usdCents"] if isinstance(self.gate, TestX402Gate) else p["sats"]

    def countdown(self, now=None):
        now = int(now or time.time())
        s = max(0, ACTIVATION_UNIX - now)
        return {"activationUnix": ACTIVATION_UNIX, "activationGmt": "2027-01-26 14:40:23 GMT", "secondsRemaining": s,
                "days": s // 86400, "hours": s % 86400 // 3600, "minutes": s % 3600 // 60, "activated": s == 0}

    def with_evidence(self, findings):
        for f in findings:
            f["evidence"] = evidence(self.model, f.get("evidenceKey"))
        return findings


def make_handler(app: App):
    class H(BaseHTTPRequestHandler):
        server_version = "glamapi/0.1"

        def log_message(self, fmt, *args):  # keep logs short, never log bodies or headers
            sys.stderr.write(f"{self.command} {self.path.split('?')[0]} {args[1] if len(args) > 1 else ''}\n")

        def send(self, code, obj, headers=None):
            body = json.dumps(obj, indent=2, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                raise ValueError("body too large")
            raw = self.rfile.read(n) if n else b"{}"
            return json.loads(raw or b"{}")

        def gated(self, route) -> dict | None:
            ok, hdr, challenge = app.gate.check({k.lower(): v for k, v in self.headers.items()}, route, app.price(route))
            if not ok:
                self.send(402, challenge, hdr)
                return None
            return hdr

        def do_GET(self):
            p = self.path.split("?")[0].rstrip("/") or "/"
            if p in ("/", "/v1/health"):
                return self.send(200, {"ok": True, "service": "glamsterdam-readiness-api", "version": "0.1.0", "payments": app.gate.describe()})
            if p == "/v1/countdown":
                return self.send(200, app.countdown())
            if p == "/v1/readiness":
                if not app.monitor_path.exists():
                    return self.send(503, {"error": "monitor snapshot not available; run monitor/refresh.sh"})
                snap = json.loads(app.monitor_path.read_text())
                return self.send(200, {"countdown": app.countdown(), "snapshot": snap})
            if p == "/v1/gas-table":
                return self.send(200, {"client": app.model["client"], "rows": list(app.model["table"].values()), "params": app.model["params"]})
            if p == "/v1/pricing":
                return self.send(200, {"payments": app.gate.describe(), "proposedPricesPendingOwnerConfirmation": PRICES})
            if p == "/openapi.json":
                return self.send(200, openapi())
            if p.startswith("/v1/audit/address/"):
                addr = p.rsplit("/", 1)[1]
                if not (len(addr) == 42 and addr.startswith("0x") and all(c in "0123456789abcdefABCDEF" for c in addr[2:])):
                    return self.send(400, {"error": "address must be 0x + 40 hex characters"})
                hdr = self.gated("/v1/audit/address")
                if hdr is None:
                    return
                addr = p.rsplit("/", 1)[1]
                try:
                    code = app.code_fetcher(addr)
                except ValueError as exc:
                    return self.send(400, {"error": str(exc)})
                except Exception as exc:  # noqa: BLE001
                    return self.send(502, {"error": f"could not read code: {exc}"})
                return self.send(200, bytecode_result(app, code, addr), hdr)
            return self.send(404, {"error": "not found"})

        def do_POST(self):
            p = self.path.split("?")[0].rstrip("/")
            try:
                data = self.body()
            except Exception as exc:  # noqa: BLE001
                return self.send(400, {"error": f"bad request: {exc}"})
            if p == "/v1/test/pay" and isinstance(app.gate, TestL402Gate):
                pre = app.gate.pay(str(data.get("invoice", "")))
                return self.send(200, {"preimage": pre, "test": True}) if pre else self.send(404, {"error": "unknown invoice"})
            if p == "/v1/test/x402-pay" and isinstance(app.gate, TestX402Gate):
                route = str(data.get("resource", ""))
                if route not in PRICES:
                    return self.send(400, {"error": "unknown resource"})
                return self.send(200, {"X-PAYMENT": app.gate.sign(route, app.price(route)), "test": True})
            if p == "/v1/audit/source":
                src = data.get("source")
                if not isinstance(src, str) or not src.strip():
                    return self.send(400, {"error": "source (string) required"})
                hdr = self.gated(p)
                if hdr is None:
                    return
                f = app.with_evidence(scan_source(src))
                return self.send(200, {"findings": f, "summary": {s: sum(1 for x in f if x["severity"] == s) for s in ("high", "medium", "low", "info")},
                                       "note": "Pattern-based gas impact review; not a security audit."}, hdr)
            if p == "/v1/audit/bytecode":
                code = data.get("bytecode")
                if not isinstance(code, str) or not code.startswith("0x"):
                    return self.send(400, {"error": "bytecode (0x hex string) required"})
                try:
                    bytes.fromhex(code[2:])
                except ValueError:
                    return self.send(400, {"error": "bytecode is not valid hex"})
                hdr = self.gated(p)
                if hdr is None:
                    return
                return self.send(200, bytecode_result(app, code, None), hdr)
            if p == "/v1/estimate/deploy":
                n = data.get("runtimeBytes")
                if not isinstance(n, int) or not 0 < n <= 49152:
                    return self.send(400, {"error": "runtimeBytes must be an integer between 1 and 49152"})
                hdr = self.gated(p)
                if hdr is None:
                    return
                return self.send(200, estimate_deploy(app.model, n), hdr)
            return self.send(404, {"error": "not found"})

    return H


def bytecode_result(app, code, addr):
    res = scan_bytecode(code)
    size = res["stats"]["sizeBytes"]
    return {"address": addr, **res, "deployEstimate": estimate_deploy(app.model, size) if size else None,
            "empty": size == 0}


def openapi():
    paths = {}
    for p, d in [("/v1/health", "Service health and payment mode"), ("/v1/countdown", "Countdown to Amsterdam activation"),
                 ("/v1/readiness", "Latest mainnet readiness snapshot"), ("/v1/gas-table", "Measured before/after gas table"),
                 ("/v1/pricing", "Proposed per-call prices")]:
        paths[p] = {"get": {"summary": d, "responses": {"200": {"description": "OK"}}}}
    paid = {"402": {"description": "Payment required (L402 or x402 challenge)"}}
    paths["/v1/audit/source"] = {"post": {"summary": "Static risk flags for Solidity source", "responses": {"200": {"description": "Findings"}, **paid}}}
    paths["/v1/audit/bytecode"] = {"post": {"summary": "Bytecode heuristics and deploy estimate", "responses": {"200": {"description": "Result"}, **paid}}}
    paths["/v1/audit/address/{address}"] = {"get": {"summary": "Read-only eth_getCode, then bytecode check", "responses": {"200": {"description": "Result"}, **paid}}}
    paths["/v1/estimate/deploy"] = {"post": {"summary": "Deployment gas before/after from runtime size", "responses": {"200": {"description": "Estimate"}, **paid}}}
    return {"openapi": "3.0.3", "info": {"title": "Glamsterdam Readiness API", "version": "0.1.0"}, "paths": paths}


def serve(host="127.0.0.1", port=18899, gate=None, **kw):
    app = App(gate=gate, **kw)
    srv = ThreadingHTTPServer((host, port), make_handler(app))
    return srv, app


def main(argv=None):
    ap = argparse.ArgumentParser(prog="glamapi")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=18899)
    ap.add_argument("--payments", default=None, help="disabled | test-l402 | test-x402 (default: $GLAM_PAYMENTS or disabled)")
    a = ap.parse_args(argv)
    srv, app = serve(a.host, a.port, make_gate(a.payments))
    print(f"glamapi on http://{a.host}:{a.port} payments={app.gate.mode}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0
