"""Render a gas impact report (Markdown + self-contained HTML)."""
from __future__ import annotations

import hashlib, html, time
from datetime import datetime, timezone
from . import ACTIVATION_UNIX
from .model import estimate_deploy, evidence

SEV_LABEL = {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low", "info": "Info"}
GUIDE = "../guide/#"


def _n(x):
    return f"{x:,}" if isinstance(x, int) else str(x)


def classify(row: dict) -> str:
    if row["preStatus"] == 1 and row["postStatus"] != 1:
        return "critical"
    if row["pct"] >= 100:
        return "high"
    if row["pct"] >= 20:
        return "medium"
    if row["pct"] < 0:
        return "info"
    return "low"


def build(ctx: dict, model: dict) -> dict:
    """ctx: title, target, sourcePath, findings, bytecode (optional), measured (list of pair rows), runtimeBytes,
    codeMatch (optional), client, notes (list)."""
    measured = ctx.get("measured", [])
    for r in measured:
        r["impact"] = classify(r)
    broken = [r for r in measured if r["impact"] == "critical"]
    worst = max((r for r in measured if r["postStatus"] == 1), key=lambda r: r["pct"], default=None)
    est = estimate_deploy(model, ctx["runtimeBytes"]) if ctx.get("runtimeBytes") else None
    findings = ctx.get("findings", [])
    for f in findings:
        f["evidence"] = evidence(model, f.get("evidenceKey"))
    recs = recommendations(ctx, measured, findings)
    data = {**ctx, "measured": measured, "broken": broken, "worst": worst, "estimate": est, "recommendations": recs,
            "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M GMT"),
            "daysToActivation": max(0, (ACTIVATION_UNIX - int(time.time())) // 86400), "modelParams": model["params"],
            "evidenceClient": model.get("client")}
    return {"data": data, "markdown": to_markdown(data), "html": to_html(data)}


def recommendations(ctx, measured, findings) -> list[dict]:
    recs = []
    ids = {f["id"] for f in findings}
    deploy_rows = [r for r in measured if r["name"].split(": ", 1)[-1].startswith("deploy")]
    if deploy_rows:
        r = deploy_rows[0]
        recs.append({"anchor": "deployments", "title": "Budget for deployment cost before 26 Jan, or deploy before the fork",
                     "text": f"Deploying this contract measured {_n(r['pre'])} gas before and {_n(r['post'])} gas after the fork ({r['pct']:+.1f}%). "
                             "If a redeploy is planned, doing it before activation or shrinking runtime code (split libraries, remove unused functions, "
                             "use clones) avoids most of the increase. Contracts that are already deployed are not affected by this."})
    if any(r["impact"] == "critical" for r in measured):
        recs.append({"anchor": "fixed-gas", "title": "Fix transactions that stop working after the fork",
                     "text": "At least one sample transaction succeeded before the fork and reverted after it. Treat this as a blocker: "
                             "remove hardcoded gas amounts on the failing path and re-test on a post-fork network."})
    if "hardcoded-gas" in ids or "fixed-stipend" in ids:
        recs.append({"anchor": "fixed-gas", "title": "Replace fixed gas amounts and 2,300-gas stipends",
                     "text": "Forward gasleft() or make limits configurable; use call{value: ...} with a reentrancy guard instead of transfer()/send()."})
    if "storage-growth" in ids:
        recs.append({"anchor": "storage", "title": "Reduce new storage slots on hot paths",
                     "text": "Pack fields, reuse slots, and move append-only history to events."})
    if "create" in ids:
        recs.append({"anchor": "create", "title": "Use clones or lazy deployment for runtime CREATE",
                     "text": "EIP-1167 minimal proxies cut the code that each creation pays for."})
    if "calldata-heavy" in ids:
        recs.append({"anchor": "calldata", "title": "Shrink calldata",
                     "text": "Zero bytes are no longer cheap. Send hashes or compressed payloads."})
    cheaper = [r for r in measured if r["pct"] < 0 and r["postStatus"] == 1]
    if cheaper:
        recs.append({"anchor": "execution", "title": "Compute-heavy calls get slightly cheaper",
                     "text": f"{len(cheaper)} sample transaction(s) cost less after the fork, mostly from the lower per-transaction base cost. No action needed."})
    if ctx.get("pureOnly"):
        recs.append({"anchor": "execution", "title": "Pure functions are free when read with eth_call",
                     "text": "These functions do not change state. Off-chain readers using eth_call pay nothing either way; costs only apply when another contract calls them inside a transaction."})
    return recs


def to_markdown(d: dict) -> str:
    L = [f"# Glamsterdam gas impact report: {d['title']}", "",
         f"Generated {d['generatedAt']}. Amsterdam (Glamsterdam) activates on Ethereum mainnet at 26 Jan 2027 14:40:23 GMT ({d['daysToActivation']} days away).", "",
         f"- Target: {d['target']}"]
    if d.get("sourcePath"):
        L.append(f"- Source reviewed: `{d['sourcePath']}`")
    if d.get("codeMatch") is not None:
        L.append(f"- Mainnet bytecode at the address {'matches' if d['codeMatch'] else 'does NOT match'} the compiled artifact")
    L += [f"- Measured with: `{d.get('client')}` on a local private network (pre- and post-fork, gas from mined receipts)", ""]
    L += ["## Summary", ""]
    if d["broken"]:
        L.append(f"- **{len(d['broken'])} transaction(s) succeed before the fork and fail after it.**")
    else:
        L.append("- No sample transaction failed after the fork.")
    if d["worst"]:
        w = d["worst"]; L.append(f"- Largest increase: {w['name']} ({_n(w['pre'])} to {_n(w['post'])} gas, {w['pct']:+.1f}%).")
    L.append(f"- Static risk flags: {len(d['findings'])}" + (f" ({', '.join(sorted({f['severity'] for f in d['findings']}))})" if d['findings'] else ""))
    L += ["", "## Measured before and after", "", "| Transaction | Before | After | Change | Impact |", "|---|---:|---:|---:|---|"]
    for r in d["measured"]:
        st = "" if r["preStatus"] == r["postStatus"] == 1 else f" (status {r['preStatus']} to {r['postStatus']})"
        L.append(f"| {r['name'].split(': ', 1)[-1]}{st} | {_n(r['pre'])} | {_n(r['post'])} | {r['pct']:+.1f}% | {SEV_LABEL[r['impact']]} |")
    L += ["", "## Risk flags from source review", ""]
    if not d["findings"]:
        L += ["None of the rule patterns matched.", ""]
    for f in d["findings"]:
        L.append(f"### [{SEV_LABEL[f['severity']]}] {f['title']}")
        L.append(f"Matches: {f['count']} (first at line {f['hits'][0]['line']}: `{f['hits'][0]['code']}`)  ")
        L.append(f"Why: {f['why']}  ")
        e = f.get("evidence")
        if e:
            L.append(f"Measured evidence: {e['name']}: {_n(e['pre'])} to {_n(e['post'])} gas ({e['pct']:+.1f}%" + (", reverted after the fork" if e['postStatus'] != 1 else "") + ")  ")
        L.append(f"Fix: {f['fix']}")
        L.append("")
    if d.get("bytecode"):
        s = d["bytecode"]["stats"]
        L += ["## Deployed bytecode check", "", f"Runtime size {s['sizeBytes']:,} bytes; CREATE {s['create']}, CREATE2 {s['create2']}, SSTORE {s['sstore']}, CALL {s['call']}, stipend patterns {s['stipendCalls']}, SELFDESTRUCT {s['selfdestruct']}.", "", d["bytecode"]["note"], ""]
    if d.get("estimate"):
        e = d["estimate"]
        L += ["## Deployment estimate (model, not measured)", "", f"For {e['runtimeBytes']:,} bytes of runtime code: about {_n(e['pre'])} gas before and {_n(e['post'])} gas after ({e['basis']}).", ""]
    L += ["## Recommendations", ""]
    for i, r in enumerate(d["recommendations"], 1):
        L.append(f"{i}. **{r['title']}.** {r['text']}")
    L += ["", "## Method and limits", "",
          "- Every number in the measured table comes from a mined receipt on a local 4-validator QBFT network running the official Besu release; the same transactions run before and after the fork with fresh deployments.",
          "- The Amsterdam rules are as implemented in that Besu release. Other clients implement the same EIPs, but this report did not test them.",
          "- Gas limits came from eth_estimateGas + 25%; only gasUsed is reported. A transaction that reverts after the fork is shown with its status.",
          "- Source flags are pattern matches and need a human read; they are not a security audit.",
          *[f"- {n}" for n in d.get("notes", [])], ""]
    return "\n".join(L)


CSS = """:root{--bg:#f5f7fb;--card:#fff;--text:#0d1526;--muted:#5d6b85;--line:#e3e8f1;--accent:#3b6df6;--accent-soft:#e8efff;--ok:#138a4b;--ok-soft:#e3f6ea;--warn:#a86400;--warn-soft:#fff3dc;--bad:#c0322b;--bad-soft:#fde8e7;--violet:#6d4aff;--violet-soft:#eeeafe;--mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;--sans:Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif}
@media (prefers-color-scheme:dark){:root{--bg:#080d18;--card:#101a2e;--text:#e8edf7;--muted:#93a1bb;--line:#1e2a42;--accent:#6ea8ff;--accent-soft:#142444;--ok:#4fd18b;--ok-soft:#0f2e1f;--warn:#f0b44c;--warn-soft:#33260d;--bad:#ff7b72;--bad-soft:#3a1614;--violet:#a995ff;--violet-soft:#211a44}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.55 var(--sans)}main{max-width:1000px;margin:0 auto;padding:28px 20px}
h1{font-size:30px;letter-spacing:-.8px;margin:6px 0}h2{font-size:19px;margin:30px 0 10px}h3{font-size:15px;margin:0 0 6px}.muted{color:var(--muted)}code{font-family:var(--mono);font-size:.9em}
.logo{font-family:var(--mono);font-weight:700;background:#0b1220;color:#6ea8ff;padding:5px 9px;border-radius:10px}.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px;margin:10px 0}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.stat .l{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.05em;font-weight:600}.stat .v{font-size:22px;font-weight:700;margin-top:4px}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:9px 8px;border-bottom:1px solid var(--line)}th{color:var(--muted);font-size:12px;text-transform:uppercase}td.n{text-align:right;font-family:var(--mono)}.wrap{overflow-x:auto}
.badge{display:inline-block;padding:3px 10px;border-radius:999px;font-weight:700;font-size:12px}.critical{background:var(--bad-soft);color:var(--bad)}.high{background:var(--warn-soft);color:var(--warn)}.medium{background:var(--violet-soft);color:var(--violet)}.low{background:var(--accent-soft);color:var(--accent)}.info{background:var(--ok-soft);color:var(--ok)}
.bar{height:6px;border-radius:6px;background:var(--line);overflow:hidden}.bar i{display:block;height:100%;background:var(--accent)}
@media(max-width:720px){.stats{grid-template-columns:1fr 1fr}}"""


def to_html(d: dict) -> str:
    e = html.escape
    rows = []
    mx = max([r["post"] for r in d["measured"]] + [1])
    for r in d["measured"]:
        st = "" if r["preStatus"] == r["postStatus"] == 1 else f" <span class='badge critical'>status {r['preStatus']} → {r['postStatus']}</span>"
        rows.append(f"<tr><td>{e(r['name'].split(': ', 1)[-1])}{st}<div class='bar'><i style='width:{r['post'] / mx * 100:.1f}%'></i></div></td><td class=n>{_n(r['pre'])}</td><td class=n>{_n(r['post'])}</td><td class=n>{r['pct']:+.1f}%</td><td><span class='badge {r['impact']}'>{SEV_LABEL[r['impact']]}</span></td></tr>")
    flags = []
    for f in d["findings"]:
        ev = f.get("evidence")
        evs = f"<p><b>Measured:</b> {e(ev['name'])}: {_n(ev['pre'])} → {_n(ev['post'])} gas ({ev['pct']:+.1f}%{', reverted after the fork' if ev['postStatus'] != 1 else ''})</p>" if ev else ""
        hits = "".join(f"<li>line {h['line']}: <code>{e(h['code'])}</code></li>" for h in f["hits"][:5])
        flags.append(f"<div class=card><h3><span class='badge {f['severity']}'>{SEV_LABEL[f['severity']]}</span> {e(f['title'])}</h3><ul>{hits}</ul><p>{e(f['why'])}</p>{evs}<p><b>Fix:</b> {e(f['fix'])}</p></div>")
    if not flags:
        flags.append("<div class=card>None of the rule patterns matched.</div>")
    w = d["worst"]
    stats = [("Measured txs", str(len(d["measured"]))), ("Break after fork", str(len(d["broken"]))),
             ("Largest increase", f"{w['pct']:+.0f}%" if w else "n/a"), ("Risk flags", str(len(d["findings"])))]
    meta = [f"Target: {e(d['target'])}"]
    if d.get("sourcePath"):
        meta.append(f"Source: <code>{e(d['sourcePath'])}</code>")
    if d.get("codeMatch") is not None:
        meta.append("Mainnet bytecode " + ("matches the compiled artifact" if d["codeMatch"] else "<b>does not match</b> the compiled artifact"))
    meta.append(f"Measured with <code>{e(str(d.get('client')))}</code> on a local private network")
    byte = ""
    if d.get("bytecode"):
        s = d["bytecode"]["stats"]
        byte = f"<h2>Deployed bytecode check</h2><div class=card>Runtime size <b>{s['sizeBytes']:,}</b> bytes · CREATE {s['create']} · CREATE2 {s['create2']} · SSTORE {s['sstore']} · CALL {s['call']} · stipend patterns {s['stipendCalls']} · SELFDESTRUCT {s['selfdestruct']}<p class=muted>{e(d['bytecode']['note'])}</p></div>"
    est = ""
    if d.get("estimate"):
        x = d["estimate"]
        est = f"<h2>Deployment estimate <span class='badge low'>model, not measured</span></h2><div class=card>For {x['runtimeBytes']:,} bytes of runtime code: about <b>{_n(x['pre'])}</b> gas before and <b>{_n(x['post'])}</b> gas after. <span class=muted>{e(x['basis'])}.</span></div>"
    recs = "".join(f"<li><b>{e(r['title'])}.</b> {e(r['text'])}</li>" for r in d["recommendations"])
    notes = "".join(f"<li>{e(n)}</li>" for n in d.get("notes", []))
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Gas impact report: {e(d['title'])}</title><style>{CSS}</style></head>
<body><main><p><span class=logo>/\\g</span> <span class=muted>Glamsterdam readiness · gas impact report</span></p>
<h1>{e(d['title'])}</h1><p class=muted>Generated {e(d['generatedAt'])} · Amsterdam activates 26 Jan 2027 14:40:23 GMT ({d['daysToActivation']} days away)</p>
<div class=card>{'<br>'.join(meta)}</div>
<div class=stats>{''.join(f"<div class='card stat'><div class=l>{a}</div><div class=v>{b}</div></div>" for a, b in stats)}</div>
<h2>Measured before and after</h2><div class="card wrap"><table><thead><tr><th>Transaction</th><th>Before</th><th>After</th><th>Change</th><th>Impact</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<h2>Risk flags from source review</h2>{''.join(flags)}{byte}{est}
<h2>Recommendations</h2><div class=card><ol>{recs}</ol></div>
<h2>Method and limits</h2><div class=card><ul><li>Every measured number comes from a mined receipt on a local 4-validator QBFT network running the official Besu release, with the same transactions before and after the fork.</li><li>Amsterdam rules as implemented in that Besu release; other clients were not tested.</li><li>Source flags are pattern matches that need a human read. This is a gas impact review, not a security audit.</li>{notes}</ul></div>
</main></body></html>"""
