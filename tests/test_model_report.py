import json, unittest
from tests.helpers import SUITE
from glamaudit.model import build_model, estimate_deploy, pairs
from glamaudit import report


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = build_model()

    def test_official_client(self):
        self.assertIn("v26.12.1", self.m["client"])

    def test_measured_values(self):
        t = self.m["table"]
        self.assertEqual((t["eth transfer to new account"]["pre"], t["eth transfer to new account"]["post"]), (21000, 204600))
        self.assertEqual(t["self-transfer"]["post"], 12000)

    def test_deploy_fit_reproduces_measurements(self):
        for d in self.m["deploys"]:
            est = estimate_deploy(self.m, d["runtimeBytes"])
            self.assertLess(abs(est["post"] - d["post"]) / d["post"], 0.25, d["name"])

    def test_pairs_status(self):
        rows = [{"name": "x", "phase": "pre", "gasUsed": 100, "status": 1}, {"name": "x", "phase": "post", "gasUsed": 50, "status": 0}]
        p = pairs(rows)["x"]
        self.assertEqual((p["delta"], p["postStatus"]), (-50, 0))
        self.assertEqual(report.classify(p), "critical")


class ReportTests(unittest.TestCase):
    def test_render(self):
        m = build_model()
        measured = [dict(r) for r in m["table"].values() if r["name"].startswith("deploy HybridHash")]
        out = report.build({"title": "T", "target": "source", "findings": [], "measured": measured, "runtimeBytes": 7433, "client": m["client"]}, m)
        self.assertIn("| deploy HybridHash | 1,660,625 | 11,702,513 |", out["markdown"])
        self.assertIn("<table>", out["html"])
        self.assertIn("model, not measured", out["html"])

    def test_sample_report_exists(self):
        d = SUITE / "reports"
        self.assertTrue((d / "hybridhash-report.md").exists())
        data = json.loads((d / "hybridhash-report.json").read_text())
        self.assertGreaterEqual(len(data["measured"]), 5)
        self.assertTrue(all("v26.12.1" in str(data["client"]) for _ in [0]))


if __name__ == "__main__":
    unittest.main()
