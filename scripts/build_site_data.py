#!/usr/bin/env python3
"""Copy suite data into site/data and site/reports so the static site is self-contained."""
import json, shutil, sys
from pathlib import Path
sys.dont_write_bytecode = True
SUITE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SUITE / "audit"))
from glamaudit.model import build_model  # noqa: E402

site = SUITE / "site"; data = site / "data"; reports = site / "reports"
data.mkdir(parents=True, exist_ok=True); reports.mkdir(exist_ok=True)
m = build_model()
json.dump({"client": m["client"], "params": m["params"], "deploys": m["deploys"],
           "rows": [{k: r[k] for k in ("name", "pre", "post", "delta", "pct", "preStatus", "postStatus")} for r in m["table"].values()]},
          open(data / "gas.json", "w"), indent=1)
cmp = json.loads((SUITE / "data/official-vs-snapshot.json").read_text())
json.dump({k: cmp[k] for k in ("snapshotClient", "officialClient", "transactions", "identical", "differences", "allOfficialSucceeded", "officialRebroadcasts")},
          open(data / "comparison.json", "w"), indent=1)
for src, dst in [("audit/glamaudit/rules.json", "rules.json"), ("guide/guide.json", "guide.json"), ("offer/offer.json", "offer.json"),
                 ("data/monitor-mainnet.json", "monitor.json")]:
    shutil.copy(SUITE / src, data / dst)
for slug in ("hybridhash", "riskprobe"):
    for ext in ("html", "md"):
        shutil.copy(SUITE / f"reports/{slug}-report.{ext}", reports / f"{slug}-report.{ext}")
    shutil.copy(SUITE / f"reports/{slug}-report.json", data / f"report-{slug}.json")
shutil.copy(SUITE / "guide/OPTIMIZATION.md", reports / "optimization-guide.md")
print("site data refreshed")
