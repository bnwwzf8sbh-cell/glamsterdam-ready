#!/usr/bin/env python3
"""Render guide/OPTIMIZATION.md from guide.json and the measured tables."""
import json, sys
from pathlib import Path
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "audit"))
from glamaudit.model import build_model  # noqa: E402

g = json.loads((HERE / "guide.json").read_text())
t = build_model()["table"]
L = [f"# {g['title']}", "", g["intro"], ""]
missing = []
for s in g["sections"]:
    L += [f'<a id="{s["anchor"]}"></a>', f"## {s['title']}", "", f"Priority: **{s['priority']}**", "", s["finding"], "",
          "| Measured transaction | Before | After | Change |", "|---|---:|---:|---:|"]
    for name in s["evidence"]:
        r = t.get(name)
        if not r:
            missing.append(name); continue
        st = "" if r["postStatus"] == 1 else " (reverted after the fork)"
        L.append(f"| {name}{st} | {r['pre']:,} | {r['post']:,} | {r['pct']:+.1f}% |")
    L += ["", "What to do:", ""] + [f"- {d}" for d in s["do"]] + [""]
L += ["---", "", "Source data: data/gas-official.json and data/audit-replay-official.json (official Besu 26.12.1, local private network). This guide is about gas cost, not security."]
(HERE / "OPTIMIZATION.md").write_text("\n".join(L) + "\n")
if missing:
    print("missing evidence rows:", missing); sys.exit(1)
print("wrote guide/OPTIMIZATION.md")
