#!/usr/bin/env python3
"""Compare the official Besu 26.12.1 gas run with the earlier snapshot-build run."""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
snap = json.loads((HERE / "gas-comparison/results/gas-20261230T131417Z.json").read_text())
off = json.loads((HERE.parent / "data/gas-official.json").read_text())

def table(res):
    t = {}
    for r in res["rows"]:
        t.setdefault(r["name"], {})[r["phase"]] = r["gasUsed"]
    return t

s, o = table(snap), table(off)
rows, diffs = [], []
for name in s:
    a, b = s[name], o.get(name, {})
    row = {"name": name, "snapPre": a.get("pre"), "snapPost": a.get("post"), "offPre": b.get("pre"), "offPost": b.get("post")}
    row["same"] = row["snapPre"] == row["offPre"] and row["snapPost"] == row["offPost"]
    rows.append(row)
    if not row["same"]:
        diffs.append(row)
ok_status = all(r["status"] == 1 for r in off["rows"])
out = {"snapshotClient": snap["client"], "officialClient": off["client"], "transactions": len(rows), "identical": len(rows) - len(diffs),
       "differences": diffs, "allOfficialSucceeded": ok_status, "officialRebroadcasts": off.get("rebroadcasts"), "rows": rows}
(HERE.parent / "data/official-vs-snapshot.json").write_text(json.dumps(out, indent=2))
md = ["# Official Besu 26.12.1 vs snapshot build", "",
      f"- Snapshot: `{snap['client']}` (run 30 Dec 2026 13:14 GMT)", f"- Official: `{off['client']}` (release tarball, SHA-256 verified)",
      f"- {len(rows)} transactions per phase; {len(rows) - len(diffs)} identical in both phases; {len(diffs)} differ.",
      f"- All {len(off['rows'])} official-run transactions succeeded: {ok_status}. Re-broadcasts: {off.get('rebroadcasts')}.", "",
      "| Transaction | Snapshot pre | Official pre | Snapshot post | Official post |", "|---|---:|---:|---:|---:|"]
for r in diffs:
    md.append(f"| {r['name']} | {r['snapPre']:,} | {r['offPre']:,} | {r['snapPost']:,} | {r['offPost']:,} |")
md += ["", "## Full official table", "", "| Transaction | Before | After | Change |", "|---|---:|---:|---:|"]
for r in rows:
    md.append(f"| {r['name']} | {r['offPre']:,} | {r['offPost']:,} | {(r['offPost'] - r['offPre']) / r['offPre'] * 100:+.1f}% |")
(HERE / "COMPARISON.md").write_text("\n".join(md) + "\n")
print("\n".join(md[:12 + len(diffs)]))
