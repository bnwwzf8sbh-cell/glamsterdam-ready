"""Consistency checks on recorded gas runs (results/gas-*.json)."""
import glob
import json
import unittest
from pathlib import Path

RESULTS = sorted(glob.glob(str(Path(__file__).resolve().parent.parent / "results" / "gas-*.json")))


class RecordedRunTest(unittest.TestCase):
    def setUp(self):
        if not RESULTS:
            self.skipTest("no recorded run")
        self.data = json.loads(Path(RESULTS[-1]).read_text())
        self.fork = self.data["amsterdamTime"]

    def test_phases_on_correct_side_of_fork(self):
        for row in self.data["rows"]:
            if row["phase"] == "pre":
                self.assertLess(row["blockTimestamp"], self.fork, row["name"])
            else:
                self.assertGreaterEqual(row["blockTimestamp"], self.fork, row["name"])

    def test_every_tx_succeeded(self):
        bad = [r["name"] + "/" + r["phase"] for r in self.data["rows"] if r["status"] != 1]
        self.assertEqual(bad, [])

    def test_same_suite_both_phases(self):
        pre = [r["name"] for r in self.data["rows"] if r["phase"] == "pre"]
        post = [r["name"] for r in self.data["rows"] if r["phase"] == "post"]
        self.assertEqual(pre, post)
        self.assertGreater(len(pre), 20)

    def test_gas_used_within_limit(self):
        for r in self.data["rows"]:
            self.assertLessEqual(r["gasUsed"], r["gasLimit"], r["name"])
            self.assertGreaterEqual(r["gasUsed"], 12_000, r["name"])

    def test_markdown_matches_json(self):
        md = Path(RESULTS[-1]).with_suffix(".md").read_text()
        by = {}
        for r in self.data["rows"]:
            by.setdefault(r["name"], {})[r["phase"]] = r["gasUsed"]
        for name, d in by.items():
            self.assertIn(f"| {name} | {d['pre']:,} | {d['post']:,} |", md)


if __name__ == "__main__":
    unittest.main()
