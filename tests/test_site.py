import json, re, unittest
from pathlib import Path
from tests.helpers import SUITE

SITE = SUITE / "site"
DELIVERABLES = [SITE, SUITE / "reports", SUITE / "guide", SUITE / "offer", SUITE / "README.md"]


def files():
    for d in DELIVERABLES:
        if d.is_file():
            yield d
        else:
            yield from (p for p in d.rglob("*") if p.is_file() and p.suffix in (".html", ".js", ".css", ".json", ".md", ".toml", ".txt"))


class SiteTests(unittest.TestCase):
    def test_required_files(self):
        for f in ("index.html", "app.js", "styles.css", "netlify.toml", "reports/hybridhash-report.html", "data/gas.json", "data/monitor.json"):
            self.assertTrue((SITE / f).exists(), f)

    def test_data_parses(self):
        for p in (SITE / "data").glob("*.json"):
            json.loads(p.read_text())

    def test_all_routes_defined(self):
        js = (SITE / "app.js").read_text()
        for r in ("/", "/audit", "/report", "/guide", "/api", "/monitor", "/pricing", "/vault"):
            self.assertIn(f'pages["{r}"]', js)
        self.assertIn("goBack", js)

    def test_no_personal_names_or_affiliation_claims(self):
        for p in files():
            t = p.read_text(errors="ignore")
            self.assertNotRegex(t, re.compile("asrhem"[::-1], re.I), str(p))
            self.assertNotRegex(t, re.compile(r"(partner|endorsed by|in partnership with|official)[^.]{0,40}ethereum foundation", re.I), str(p))
            if SITE in p.parents:
                self.assertNotRegex(t, re.compile(r"testimonial|trusted by|our clients", re.I), str(p))
        self.assertIn("Not affiliated with the Ethereum Foundation", (SITE / "index.html").read_text())

    def test_enquiry_form_is_netlify_with_honeypot(self):
        idx = (SITE / "index.html").read_text()
        page = (SITE / "enquire.html").read_text()
        js = (SITE / "app.js").read_text().replace(chr(92) + '"', '"')
        for html in (idx, page):
            self.assertIn('name="enquiry"', html)
            self.assertIn('data-netlify="true"', html)
            self.assertIn('netlify-honeypot="bot-field"', html)
        for field in ('name="name"', 'name="email"', 'name="package"', 'name="contract"', 'name="message"', 'name="bot-field"'):
            self.assertIn(field, page); self.assertIn(field, idx); self.assertIn(field, js)
        self.assertIn("seed phrases", page)
        self.assertNotIn("localhost", js)
        self.assertNotRegex(idx + page + js, r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}")  # no published email address
        self.assertIn("form-action 'self'", (SITE / "netlify.toml").read_text())
        self.assertNotRegex(idx + page + js, r"(?i)x\.com|twitter")

    def test_pricing_marked_proposed(self):
        offer = json.loads((SITE / "data/offer.json").read_text())
        self.assertIn("PROPOSED", offer["status"])
        self.assertIn("pending owner confirmation", (SITE / "app.js").read_text())

    def test_vault_not_depositable(self):
        js = (SITE / "app.js").read_text()
        block = js[js.index('pages["/vault"]'):js.index('pages["/404"]')]
        self.assertIn("pending audit", block)
        self.assertNotRegex(block, r"(?i)ethereum\.request|eth_sendTransaction|connect wallet")


if __name__ == "__main__":
    unittest.main()
