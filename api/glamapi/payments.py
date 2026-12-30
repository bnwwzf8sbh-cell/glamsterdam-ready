"""Pluggable payment gates. Only 'disabled' and two TEST gates exist: no real wallets, invoices or keys.

A gate decides whether a request to a paid route may proceed. To go live, implement PaymentGate.check
with a real L402 (Lightning) or x402 (on-chain) verifier and register it in make_gate(); nothing else changes.
"""
from __future__ import annotations

import base64, hashlib, hmac, json, os, secrets, time


class PaymentGate:
    mode = "base"
    live = False

    def check(self, headers: dict, route: str, price: int) -> tuple[bool, dict, dict]:
        """headers: request headers with lower-case names. Return (allowed, extra_response_headers, challenge_body)."""
        raise NotImplementedError

    def describe(self) -> dict:
        return {"mode": self.mode, "live": self.live}


class DisabledGate(PaymentGate):
    """Everything free. Default for local use and demos."""
    mode = "disabled"

    def check(self, headers, route, price):
        return True, {"X-Payment-Mode": "disabled"}, {}


def _b64(d: bytes) -> str:
    return base64.urlsafe_b64encode(d).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class TestL402Gate(PaymentGate):
    """L402-shaped flow with a fake invoice. 402 + WWW-Authenticate: L402 token="...", invoice="lntest...".
    The test-only /v1/test/pay endpoint returns the preimage; the client then sends
    Authorization: L402 <token>:<preimage-hex>. Nothing touches Lightning."""
    mode = "test-l402"

    def __init__(self, secret: bytes | None = None, ttl: int = 3600):
        self.secret = secret or secrets.token_bytes(32)  # per-process, never stored
        self.ttl = ttl
        self.invoices: dict[str, bytes] = {}  # invoice id -> preimage (test only)

    def _token(self, payment_hash: str, route: str, price: int) -> str:
        body = json.dumps({"h": payment_hash, "r": route, "p": price, "exp": int(time.time()) + self.ttl}, separators=(",", ":")).encode()
        sig = hmac.new(self.secret, body, hashlib.sha256).digest()
        return _b64(body) + "." + _b64(sig)

    def challenge(self, route: str, price: int) -> tuple[dict, dict]:
        pre = secrets.token_bytes(32)
        ph = hashlib.sha256(pre).hexdigest()
        inv = "lntest" + ph[:24]
        self.invoices[inv] = pre
        tok = self._token(ph, route, price)
        hdr = {"WWW-Authenticate": f'L402 token="{tok}", invoice="{inv}"', "X-Payment-Mode": self.mode}
        return hdr, {"error": "payment required", "mode": self.mode, "test": True, "priceSats": price, "invoice": inv, "token": tok,
                     "howToPayInTestMode": "POST /v1/test/pay {\"invoice\": ...} returns a preimage; retry with Authorization: L402 <token>:<preimage>"}

    def pay(self, invoice: str) -> str | None:
        pre = self.invoices.pop(invoice, None)
        return pre.hex() if pre else None

    def check(self, headers, route, price):
        auth = headers.get("authorization") or ""
        if auth.startswith("L402 ") and ":" in auth:
            tok, pre = auth[5:].strip().rsplit(":", 1)
            try:
                body_b, sig_b = tok.split(".")
                body, sig = _unb64(body_b), _unb64(sig_b)
                claims = json.loads(body)
                good = hmac.compare_digest(sig, hmac.new(self.secret, body, hashlib.sha256).digest())
                paid = hashlib.sha256(bytes.fromhex(pre)).hexdigest() == claims["h"]
                if good and paid and claims["exp"] > time.time() and claims["r"] == route and claims["p"] >= price:
                    return True, {"X-Payment-Mode": self.mode}, {}
            except Exception:  # noqa: BLE001 - malformed token: fall through to a fresh challenge
                pass
        hdr, body = self.challenge(route, price)
        return False, hdr, body


class TestX402Gate(PaymentGate):
    """x402-shaped flow on a fake 'test' network: 402 with payment requirements; the client sends
    X-PAYMENT (base64 JSON) obtained from the test-only /v1/test/x402-pay endpoint."""
    mode = "test-x402"

    def __init__(self, secret: bytes | None = None):
        self.secret = secret or secrets.token_bytes(32)
        self.used: set[str] = set()

    def requirements(self, route, price):
        return {"x402Version": 1, "test": True, "accepts": [{"scheme": "exact", "network": "test-only", "asset": "TEST-USD-CENTS",
                "maxAmountRequired": str(price), "resource": route, "payTo": "test-recipient-not-a-wallet",
                "description": "Test mode: no real funds"}]}

    def sign(self, route: str, price: int) -> str:
        nonce = secrets.token_hex(12)
        payload = {"route": route, "amount": price, "nonce": nonce}
        sig = hmac.new(self.secret, json.dumps(payload, sort_keys=True).encode(), hashlib.sha256).hexdigest()
        return base64.b64encode(json.dumps({"x402Version": 1, "scheme": "exact", "network": "test-only", "payload": payload, "sig": sig}).encode()).decode()

    def check(self, headers, route, price):
        raw = headers.get("x-payment")
        if raw:
            try:
                p = json.loads(base64.b64decode(raw))
                pl = p["payload"]
                good = hmac.compare_digest(p["sig"], hmac.new(self.secret, json.dumps(pl, sort_keys=True).encode(), hashlib.sha256).hexdigest())
                if good and pl["route"] == route and pl["amount"] >= price and pl["nonce"] not in self.used:
                    self.used.add(pl["nonce"])
                    return True, {"X-Payment-Mode": self.mode, "X-PAYMENT-RESPONSE": "test-settled"}, {}
            except Exception:  # noqa: BLE001
                pass
        return False, {"X-Payment-Mode": self.mode}, self.requirements(route, price)


def make_gate(mode: str | None = None) -> PaymentGate:
    mode = mode or os.environ.get("GLAM_PAYMENTS", "disabled")
    if mode == "disabled":
        return DisabledGate()
    if mode == "test-l402":
        return TestL402Gate()
    if mode == "test-x402":
        return TestX402Gate()
    raise ValueError(f"payment mode {mode!r} is not available; live gates are not implemented in this build")
