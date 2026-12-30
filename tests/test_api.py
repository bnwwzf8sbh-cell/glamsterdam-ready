import json, threading, unittest, urllib.request, urllib.error
from tests.helpers import SUITE  # noqa: F401
from glamapi.server import serve
from glamapi.payments import DisabledGate, TestL402Gate, TestX402Gate, make_gate

SRC = "contract A { function pay(address payable t) external { t.transfer(1); } }"


class Base(unittest.TestCase):
    gate = DisabledGate

    @classmethod
    def setUpClass(cls):
        fetch = lambda a: "0x6108fc6000f155" if a.lower() != "0x" + "00" * 20 else "0x"
        cls.srv, cls.app = serve("127.0.0.1", 0, cls.gate(), code_fetcher=fetch)
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()

    def req(self, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(self.url + path, data=data, headers={"content-type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, dict(resp.headers), json.loads(resp.read())
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), json.loads(e.read())


class FreeRoutes(Base):
    def test_health(self):
        c, _, b = self.req("/v1/health")
        self.assertEqual((c, b["payments"]["mode"], b["payments"]["live"]), (200, "disabled", False))

    def test_countdown(self):
        c, _, b = self.req("/v1/countdown")
        self.assertEqual(b["activationUnix"], 1800974423)
        b2 = self.app.countdown(now=1800974423 - 86400 - 3600)
        self.assertEqual((b2["days"], b2["hours"]), (1, 1))

    def test_readiness_and_gas(self):
        c, _, b = self.req("/v1/readiness")
        self.assertEqual(c, 200)
        self.assertEqual(b["snapshot"]["amsterdamTime"], 1800974423)
        c, _, g = self.req("/v1/gas-table")
        self.assertIn("v26.12.1", g["client"])

    def test_audit_source_disabled_gate(self):
        c, h, b = self.req("/v1/audit/source", {"source": SRC})
        self.assertEqual(c, 200)
        self.assertEqual(b["findings"][0]["id"], "fixed-stipend")
        self.assertEqual(b["findings"][0]["evidence"]["post"], 204600)

    def test_bad_inputs(self):
        self.assertEqual(self.req("/v1/audit/source", {"source": ""})[0], 400)
        self.assertEqual(self.req("/v1/audit/bytecode", {"bytecode": "0xzz"})[0], 400)
        self.assertEqual(self.req("/v1/estimate/deploy", {"runtimeBytes": 10**9})[0], 400)
        self.assertEqual(self.req("/v1/audit/address/0x123")[0], 400)
        self.assertEqual(self.req("/nope")[0], 404)

    def test_address_and_estimate(self):
        c, _, b = self.req("/v1/audit/address/0x079c0ece1e13cc9b92427b8a569b78f8406abaa5")
        self.assertEqual((c, b["stats"]["stipendCalls"]), (200, 1))
        c, _, b = self.req("/v1/audit/address/0x" + "00" * 20)
        self.assertTrue(b["empty"])
        c, _, e = self.req("/v1/estimate/deploy", {"runtimeBytes": 7433})
        self.assertGreater(e["post"], e["pre"])

    def test_test_endpoints_absent_when_disabled(self):
        self.assertEqual(self.req("/v1/test/pay", {"invoice": "x"})[0], 404)

    def test_openapi(self):
        self.assertIn("/v1/audit/source", self.req("/openapi.json")[2]["paths"])


class L402Flow(Base):
    gate = TestL402Gate

    def test_challenge_pay_retry(self):
        c, h, b = self.req("/v1/audit/source", {"source": SRC})
        self.assertEqual(c, 402)
        self.assertTrue(h["WWW-Authenticate"].startswith("L402 "))
        self.assertTrue(b["test"] and b["invoice"].startswith("lntest"))
        _, _, paid = self.req("/v1/test/pay", {"invoice": b["invoice"]})
        auth = {"Authorization": f"L402 {b['token']}:{paid['preimage']}"}
        c, _, ok = self.req("/v1/audit/source", {"source": SRC}, auth)
        self.assertEqual(c, 200)

    def test_wrong_preimage_and_route(self):
        _, _, b = self.req("/v1/audit/source", {"source": SRC})
        self.assertEqual(self.req("/v1/audit/source", {"source": SRC}, {"Authorization": f"L402 {b['token']}:{'00' * 32}"})[0], 402)
        _, _, paid = self.req("/v1/test/pay", {"invoice": b["invoice"]})
        # token was issued for /v1/audit/source; it must not unlock another route
        self.assertEqual(self.req("/v1/estimate/deploy", {"runtimeBytes": 10}, {"Authorization": f"L402 {b['token']}:{paid['preimage']}"})[0], 402)

    def test_invoice_single_use(self):
        _, _, b = self.req("/v1/audit/source", {"source": SRC})
        self.assertEqual(self.req("/v1/test/pay", {"invoice": b["invoice"]})[0], 200)
        self.assertEqual(self.req("/v1/test/pay", {"invoice": b["invoice"]})[0], 404)


class X402Flow(Base):
    gate = TestX402Gate

    def test_requirements_then_payment(self):
        c, _, b = self.req("/v1/estimate/deploy", {"runtimeBytes": 100})
        self.assertEqual((c, b["accepts"][0]["network"]), (402, "test-only"))
        _, _, p = self.req("/v1/test/x402-pay", {"resource": "/v1/estimate/deploy"})
        c, h, _ = self.req("/v1/estimate/deploy", {"runtimeBytes": 100}, {"X-PAYMENT": p["X-PAYMENT"]})
        self.assertEqual(c, 200)
        # replay of the same payment is refused
        self.assertEqual(self.req("/v1/estimate/deploy", {"runtimeBytes": 100}, {"X-PAYMENT": p["X-PAYMENT"]})[0], 402)


class GateFactory(unittest.TestCase):
    def test_no_live_modes(self):
        with self.assertRaises(ValueError):
            make_gate("live-l402")
        self.assertFalse(make_gate("test-l402").live)


if __name__ == "__main__":
    unittest.main()
