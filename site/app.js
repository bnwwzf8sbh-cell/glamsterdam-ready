/* Glamsterdam Ready: static single-page site. Hash routes, no tracking. The only form is the Netlify enquiry form on the pricing page. */
(function () {
  "use strict";
  var ACT = 1800974423; // 26 Jan 2027 14:40:23 GMT
  var RPC = "https://ethereum-rpc.publicnode.com";
  var app = document.getElementById("app");
  var cache = {};
  var timers = [];

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function n(x) { return typeof x === "number" ? x.toLocaleString("en-GB") : esc(x); }
  function pct(x) { return (x > 0 ? "+" : "") + x.toFixed(1) + "%"; }
  function load(name) {
    if (!cache[name]) cache[name] = fetch("./data/" + name + ".json", { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error(name + " " + r.status); return r.json(); });
    return cache[name];
  }
  function toast(msg, kind) {
    var t = document.createElement("div"); t.className = "toast " + (kind || ""); t.textContent = msg;
    document.getElementById("toasts").appendChild(t); setTimeout(function () { t.remove(); }, 4200);
  }
  function clearTimers() { timers.forEach(clearInterval); timers = []; }

  /* ---------- navigation + back ---------- */
  function route() {
    var h = location.hash.replace(/^#/, "") || "/";
    var q = h.indexOf("?"); var path = q >= 0 ? h.slice(0, q) : h; var params = new URLSearchParams(q >= 0 ? h.slice(q + 1) : "");
    return { path: path.replace(/\/+$/, "") || "/", params: params };
  }
  function stack(v) {
    if (v !== undefined) { try { sessionStorage.setItem("glam-stack", JSON.stringify(v.slice(-50))); } catch (e) {} return v; }
    try { return JSON.parse(sessionStorage.getItem("glam-stack") || "[]"); } catch (e) { return []; }
  }
  function recordNav() {
    var h = location.hash || "#/", s = stack();
    if (s.length > 1 && s[s.length - 2] === h) s.pop();      // moved back one step
    else if (s[s.length - 1] !== h) s.push(h);
    stack(s);
  }
  window.goBack = function () {
    if (stack().length > 1) history.back();   // previous page inside this site
    else location.hash = "#/";               // opened directly: go to the overview
  };
  function backbar(label) {
    return '<div class="backbar"><button class="btn small ghost" type="button" onclick="goBack()" aria-label="Go back">← Back</button>' +
      '<span class="crumb"><a href="#/">Overview</a> / <b>' + esc(label) + "</b></span></div>";
  }
  function head(title, sub, right) {
    return '<div class="page-head"><div><h1>' + title + "</h1>" + (sub ? "<p>" + sub + "</p>" : "") + "</div>" + (right || "") + "</div>";
  }

  /* ---------- countdown ---------- */
  function parts(now) {
    var s = Math.max(0, ACT - Math.floor(now / 1000));
    return { s: s, d: Math.floor(s / 86400), h: Math.floor(s % 86400 / 3600), m: Math.floor(s % 3600 / 60), sec: s % 60 };
  }
  function pad(x) { return (x < 10 ? "0" : "") + x; }
  function countdownHtml() {
    return '<div class="countdown" id="cd">' + ["days", "hours", "minutes", "seconds"].map(function (k) {
      return '<div class="cd-box"><b data-k="' + k + '">–</b><small>' + k + "</small></div>"; }).join("") + "</div>";
  }
  function tick() {
    var p = parts(Date.now());
    var el = document.getElementById("cd");
    if (el) {
      var v = { days: p.d, hours: pad(p.h), minutes: pad(p.m), seconds: pad(p.sec) };
      el.querySelectorAll("b").forEach(function (b) { b.textContent = v[b.dataset.k]; });
    }
    var lab = document.getElementById("netLabel");
    if (lab) lab.textContent = p.s > 0 ? "Amsterdam in " + p.d + "d " + pad(p.h) + "h" : "Amsterdam is live";
  }

  /* ---------- shared renderers ---------- */
  function byName(gas) { var o = {}; gas.rows.forEach(function (r) { o[r.name] = r; }); return o; }
  function bars(rows, opts) {
    opts = opts || {};
    var max = Math.max.apply(null, rows.map(function (r) { return Math.abs(r.pct); }).concat([1]));
    return '<div class="bars">' + rows.map(function (r) {
      var broken = r.preStatus === 1 && r.postStatus !== 1;
      var w = Math.max(2, Math.abs(r.pct) / max * 100);
      return '<div class="bar-row"><div class="label">' + esc(opts.strip ? r.name.split(": ").pop() : r.name) +
        (broken ? ' <span class="badge critical">reverts after fork</span>' : "") +
        ' <span class="muted small">' + n(r.pre) + " → " + n(r.post) + '</span></div><div class="track"><div class="fill ' +
        (broken ? "broken" : r.pct < 0 ? "down" : "") + '" style="width:' + w.toFixed(1) + '%"></div></div><div class="pct ' +
        (r.pct < 0 ? "ok-text" : r.pct > 100 ? "bad-text" : "") + '">' + pct(r.pct) + "</div></div>";
    }).join("") + "</div>";
  }
  function gasTable(rows, strip) {
    return '<div class="table-wrap"><table class="table"><thead><tr><th>Transaction</th><th class="num">Before</th><th class="num">After</th><th class="num">Change</th></tr></thead><tbody>' +
      rows.map(function (r) {
        var broken = r.preStatus === 1 && r.postStatus !== 1;
        return "<tr><td>" + esc(strip ? r.name.split(": ").pop() : r.name) + (broken ? ' <span class="badge critical">reverted after fork</span>' : "") +
          '</td><td class="num">' + n(r.pre) + '</td><td class="num">' + n(r.post) + '</td><td class="num ' + (r.pct < 0 ? "ok-text" : r.pct > 100 ? "bad-text" : "") + '">' + pct(r.pct) + "</td></tr>";
      }).join("") + "</tbody></table></div>";
  }
  function findingHtml(f) {
    var ev = f.evidence;
    return '<div class="finding"><h4><span class="badge ' + esc(f.severity) + '">' + esc(f.severity) + "</span>" + esc(f.title) +
      (f.count ? ' <span class="muted small">' + f.count + " match" + (f.count > 1 ? "es" : "") + "</span>" : "") + "</h4>" +
      (f.hits ? f.hits.slice(0, 3).map(function (h) { return '<div class="small muted">line ' + h.line + ": <code>" + esc(h.code) + "</code></div>"; }).join("") : "") +
      "<p>" + esc(f.why || "") + "</p>" +
      (ev ? '<div class="evidence">Measured on Besu 26.12.1: <b>' + esc(ev.name) + "</b> " + n(ev.pre) + " → " + n(ev.post) + " gas (" + pct(ev.pct) + (ev.postStatus !== 1 ? ", reverted after the fork" : "") + ")</div>" : "") +
      (f.fix ? "<p><b>Fix:</b> " + esc(f.fix) + "</p>" : "") + "</div>";
  }

  /* ---------- in-browser scanner (same rules.json as the Python auditor) ---------- */
  function strip(src) {
    var out = "", i = 0, L = src.length;
    while (i < L) {
      var c = src[i], nx = src[i + 1];
      if (c === "/" && nx === "/") { var j = src.indexOf("\n", i); if (j < 0) j = L; out += " ".repeat(j - i); i = j; }
      else if (c === "/" && nx === "*") { var k = src.indexOf("*/", i + 2); k = k < 0 ? L : k + 2; out += src.slice(i, k).replace(/[^\n]/g, " "); i = k; }
      else if (c === '"' || c === "'") { var e = i + 1; while (e < L && src[e] !== c && src[e] !== "\n") e += src[e] === "\\" ? 2 : 1; e = Math.min(e + 1, L); out += c + " ".repeat(Math.max(0, e - i - 2)) + (e - i >= 2 ? c : ""); i = e; }
      else { out += c; i++; }
    }
    return out;
  }
  function scanSource(src, rules, gasIdx) {
    var lines = strip(src).split("\n"), raw = src.split("\n"), res = [];
    var evMap = { "eth-to-new-account": "eth transfer to new account", "sstore-new": "SSTORE zero->non-zero", "sstore-many": "SSTORE 20 new slots",
      "create-child": "CREATE child contract", "call-value-new": "CALL with value to new account", "calldata-zero": "calldata 1 KiB zero to EOA",
      "fixed-gas-call": "RiskProbe: callWithFixedGas(new slot, 60,000 gas)" };
    rules.source.forEach(function (r) {
      var rx = new RegExp(r.pattern, "g"), hits = [];
      lines.forEach(function (line, idx) {
        rx.lastIndex = 0; var m;
        while ((m = rx.exec(line))) {
          if (r.id === "create" && /^new\s+(bytes|string|u?int\d*|address|bool)\b/.test(m[0])) continue;
          hits.push({ line: idx + 1, code: raw[idx].trim().slice(0, 160) }); break;
        }
      });
      if (hits.length) res.push(Object.assign({}, r, { count: hits.length, hits: hits, evidence: gasIdx[evMap[r.evidenceKey]] }));
    });
    var order = { high: 0, medium: 1, low: 2, info: 3 };
    return res.sort(function (a, b) { return order[a.severity] - order[b.severity]; });
  }
  function scanBytecode(hex) {
    hex = hex.replace(/^0x/, ""); var b = [], i;
    for (i = 0; i < hex.length; i += 2) b.push(parseInt(hex.substr(i, 2), 16));
    var ops = [], pc = 0;
    while (pc < b.length) { var op = b[pc], k = op >= 0x60 && op <= 0x7f ? op - 0x5f : 0; ops.push([op, b.slice(pc + 1, pc + 1 + k)]); pc += 1 + k; }
    var cnt = function (o) { return ops.filter(function (x) { return x[0] === o; }).length; };
    var stip = 0;
    ops.forEach(function (x, idx) { if (x[0] === 0x61 && x[1][0] === 0x08 && x[1][1] === 0xfc && ops.slice(idx + 1, idx + 25).some(function (y) { return y[0] === 0xf1; })) stip++; });
    return { size: b.length, create: cnt(0xf0), create2: cnt(0xf5), sstore: cnt(0x55), call: cnt(0xf1), selfdestruct: cnt(0xff), stipend: stip };
  }
  function estimate(params, bytes) {
    var a = params.deployFitPre, b = params.deployFitPost;
    return { pre: Math.round(a.intercept + a.perRuntimeByte * bytes), post: Math.round(b.intercept + b.perRuntimeByte * bytes) };
  }

  /* ---------- pages ---------- */
  var pages = {};

  pages["/"] = function () {
    return load("gas").then(function (gas) {
      var g = byName(gas);
      var hh = g["deploy HybridHash"];
      var stat = function (label, val, sub) { return '<div class="stat"><div class="label">' + label + '</div><div class="value">' + val + '</div><div class="sub">' + sub + "</div></div>"; };
      var top = gas.rows.filter(function (r) { return r.name.indexOf("RiskProbe") < 0 && r.name.indexOf("HybridHash:") < 0; })
        .sort(function (a, b) { return b.pct - a.pct; });
      var pick = top.slice(0, 6).concat(top.slice(-3));
      return '<section class="hero"><div class="eyebrow">● Ethereum mainnet upgrade · 26 Jan 2027 · 14:40:23 GMT</div>' +
        '<h1>Is your contract <span class="tld">Glamsterdam</span>-ready?</h1>' +
        "<p>The Amsterdam (Glamsterdam) upgrade reprices state creation. We replay your own transactions before and after the fork on the official Besu release and show what breaks, what costs more, and what to change.</p>" +
        countdownHtml() + '<div class="cd-note">until Amsterdam activates on Ethereum mainnet (timestamp 1800974423)</div>' +
        '<form class="search" id="homeSearch" role="search" autocomplete="off"><input id="homeQ" type="text" aria-label="Contract address or Solidity" placeholder="Contract address 0x… or paste Solidity source" /><button class="btn primary" type="submit">Check</button></form>' +
        '<div class="chips"><a class="chip" href="#/report">HybridHash sample report</a><a class="chip" href="#/report?focus=risk">Hardcoded-gas demo</a><a class="chip" href="#/guide">Optimization guide</a><a class="chip" href="#/api">Readiness API</a><a class="chip" href="#/monitor">Mainnet monitor</a></div></section>' +
        '<div class="grid four">' +
        stat("Transfer to a new account", n(g["eth transfer to new account"].post), "was " + n(g["eth transfer to new account"].pre) + " gas") +
        stat("New storage slot", n(g["SSTORE zero->non-zero"].post), "was " + n(g["SSTORE zero->non-zero"].pre) + " gas") +
        stat("Deploy HybridHash", "×" + (hh.post / hh.pre).toFixed(1), n(hh.pre) + " → " + n(hh.post)) +
        stat("Self-transfer", n(g["self-transfer"].post), "was " + n(g["self-transfer"].pre) + " gas · cheaper") + "</div>" +
        '<div class="features">' +
        '<div class="feature"><h3>🔎 Gas impact audit</h3><p>Your contracts and sample transactions, replayed before and after the fork. HTML and Markdown report with risk flags for fixed gas stipends, hardcoded gas limits, storage growth and CREATE.</p><a class="more" href="#/audit">Scan a contract →</a></div>' +
        '<div class="feature"><h3>⚡ Readiness API</h3><p>Countdown, mainnet readiness and the measured gas table for free; audit and estimate calls paid per request over L402 or x402 (test mode today).</p><a class="more" href="#/api">API docs →</a></div>' +
        '<div class="feature"><h3>📡 Mainnet monitor</h3><p>Read-only checks of public Ethereum endpoints: client versions, current fork, and whether Amsterdam is reported as scheduled.</p><a class="more" href="#/monitor">Open monitor →</a></div></div>' +
        '<div class="section-title"><h2>What changed: measured on official Besu 26.12.1</h2><a class="btn small" href="#/report">Full table</a></div>' +
        '<div class="card">' + bars(pick) + '<p class="muted small" style="margin:14px 0 0">gasUsed from mined receipts on a local 4-validator network, same transactions before and after the fork. ' + esc(gas.client) + ".</p></div>" +
        '<div class="section-title"><h2>Coming later</h2></div><div class="feature soon"><h3>🔐 Approval-gated vault <span class="badge soon">pending audit</span></h3><p>Operator proposes, a separate approver approves, with optional P-256 approval. Not available until it has an independent security audit.</p><a class="more" href="#/vault">Learn more →</a></div>';
    }).then(function (html) {
      app.innerHTML = html; tick();
      document.getElementById("homeSearch").addEventListener("submit", function (e) {
        e.preventDefault(); var v = document.getElementById("homeQ").value.trim();
        if (/^0x[0-9a-fA-F]{40}$/.test(v)) location.hash = "#/audit?addr=" + v;
        else if (v) { try { sessionStorage.setItem("glam-src", v); } catch (e2) {} location.hash = "#/audit?src=1"; }
        else location.hash = "#/audit";
      });
    });
  };

  pages["/audit"] = function (params) {
    return Promise.all([load("rules"), load("gas")]).then(function (d) {
      var rules = d[0], gas = d[1], gi = byName(gas);
      app.innerHTML = backbar("Audit") + head("Gas impact audit", "Start with a free quick scan here. A full audit replays your own transactions before and after the fork and measures every one of them.") +
        '<div class="grid two"><div class="card"><h2>Quick scan</h2>' +
        '<div class="notice">Source is scanned inside this page and never uploaded. Address checks read public bytecode from a public Ethereum RPC (' + esc(RPC.replace("https://", "")) + ").</div>" +
        '<div class="field"><label for="src">Solidity source</label><textarea id="src" class="src" spellcheck="false" placeholder="// paste a contract"></textarea></div>' +
        '<div class="row"><button class="btn primary" id="scanBtn" type="button">Scan source</button><button class="btn" id="exampleBtn" type="button">Load risky example</button></div>' +
        '<hr class="sep"><div class="field"><label for="addr">Mainnet contract address</label><div class="row"><input id="addr" type="text" placeholder="0x…" /><button class="btn" id="addrBtn" type="button">Check address</button></div></div>' +
        '<div id="scanOut"></div></div>' +
        '<div><div class="card"><h2>Full audit</h2><div class="steps" style="flex-direction:column">' +
        '<div class="step active"><b>1. Inputs</b><br>Source or verified address, plus the transactions that matter to you.</div>' +
        '<div class="step"><b>2. Replay</b><br>Same transactions before and after the fork on official Besu 26.12.1, gas from mined receipts.</div>' +
        '<div class="step"><b>3. Report</b><br>HTML + Markdown: what breaks, what costs more, risk flags, fixes.</div>' +
        '<div class="step"><b>4. Retest</b><br>After your fixes, on a post-fork network.</div></div>' +
        '<a class="btn primary" href="#/report">See a sample report</a> <a class="btn" href="#/pricing">Proposed pricing</a></div>' +
        '<div class="card" style="margin-top:16px"><h3>What the scan flags</h3><table class="table"><tbody>' +
        rules.source.map(function (r) { return '<tr><td><span class="badge ' + r.severity + '">' + r.severity + "</span></td><td>" + esc(r.title) + "</td></tr>"; }).join("") +
        "</tbody></table></div></div></div>";
      var out = document.getElementById("scanOut");
      function runSrc() {
        var src = document.getElementById("src").value;
        if (!src.trim()) { toast("Paste some Solidity first", "bad"); return; }
        var f = scanSource(src, rules, gi);
        out.innerHTML = '<h3 style="margin-top:16px">' + f.length + " risk flag" + (f.length === 1 ? "" : "s") + "</h3>" +
          (f.length ? f.map(findingHtml).join("") : '<div class="notice ok">No rule matched. A full audit still measures deployment and call costs.</div>');
      }
      function runAddr() {
        var a = document.getElementById("addr").value.trim();
        if (!/^0x[0-9a-fA-F]{40}$/.test(a)) { toast("Enter a 0x address with 40 hex characters", "bad"); return; }
        out.innerHTML = '<p class="muted"><span class="spinner"></span> Reading bytecode…</p>';
        fetch(RPC, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "eth_getCode", params: [a, "latest"] }) })
          .then(function (r) { return r.json(); }).then(function (j) {
            var code = j.result || "0x";
            if (code === "0x") { out.innerHTML = '<div class="notice warn">No contract code at this address on Ethereum mainnet.</div>'; return; }
            var s = scanBytecode(code), e = estimate(gas.params, s.size);
            out.innerHTML = '<h3 style="margin-top:16px">Bytecode check</h3><div class="grid two"><div class="stat"><div class="label">Runtime size</div><div class="value">' + n(s.size) + ' B</div></div>' +
              '<div class="stat"><div class="label">Redeploy estimate</div><div class="value">' + n(e.post) + '</div><div class="sub">was about ' + n(e.pre) + " gas · model, not measured</div></div></div>" +
              '<table class="table" style="margin-top:10px"><tbody><tr><td>CREATE / CREATE2</td><td class="num">' + s.create + " / " + s.create2 + "</td></tr><tr><td>SSTORE</td><td class=\"num\">" + s.sstore +
              "</td></tr><tr><td>2,300-gas stipend patterns</td><td class=\"num\">" + s.stipend + "</td></tr><tr><td>CALL</td><td class=\"num\">" + s.call + "</td></tr></tbody></table>" +
              '<p class="muted small">Opcode counts are heuristics (data can look like opcodes). Paste the verified source for precise flags.</p>';
          }).catch(function () { out.innerHTML = '<div class="notice bad">Could not reach the public RPC. Try again later.</div>'; });
      }
      document.getElementById("scanBtn").onclick = runSrc;
      document.getElementById("addrBtn").onclick = runAddr;
      document.getElementById("exampleBtn").onclick = function () {
        document.getElementById("src").value = "contract Payout {\n    mapping(address => uint256) public owed;\n    function pay(address payable to) external { to.transfer(owed[to]); }\n    function notify(address hook) external {\n        (bool ok,) = hook.call{gas: 60000}(abi.encodeWithSignature(\"ping()\"));\n        require(ok);\n    }\n    function spawn() external returns (address) { return address(new Payout()); }\n}\n";
        runSrc();
      };
      var pre = null; try { pre = params.get("src") ? sessionStorage.getItem("glam-src") : null; } catch (e) {}
      if (pre) { document.getElementById("src").value = pre; runSrc(); }
      if (params.get("addr")) { document.getElementById("addr").value = params.get("addr"); runAddr(); }
    });
  };

  pages["/report"] = function (params) {
    return Promise.all([load("report-hybridhash"), load("report-riskprobe"), load("gas"), load("comparison")]).then(function (d) {
      var hh = d[0], rp = d[1], gas = d[2], cmp = d[3];
      var bc = hh.bytecode ? hh.bytecode.stats : null;
      var suiteRows = gas.rows.filter(function (r) { return r.name.indexOf("RiskProbe") < 0 && r.name.indexOf("HybridHash:") < 0; });
      app.innerHTML = backbar("Sample report") + head("Sample report: HybridHash", "A real gas impact report on the HybridHash contract deployed on Ethereum mainnet. Generated " + esc(hh.generatedAt) + ".",
        '<div class="row"><a class="btn primary" href="./reports/hybridhash-report.html" target="_blank" rel="noopener">Open full report</a><a class="btn" href="./reports/hybridhash-report.md" target="_blank" rel="noopener">Markdown</a></div>') +
        '<div class="grid four"><div class="stat"><div class="label">Measured transactions</div><div class="value">' + hh.measured.length + '</div><div class="sub">each before and after the fork</div></div>' +
        '<div class="stat"><div class="label">Break after fork</div><div class="value ok-text">' + hh.broken.length + '</div><div class="sub">no sample reverted</div></div>' +
        '<div class="stat"><div class="label">Deployment</div><div class="value bad-text">' + pct(hh.worst.pct) + '</div><div class="sub">' + n(hh.worst.pre) + " → " + n(hh.worst.post) + "</div></div>" +
        '<div class="stat"><div class="label">Mainnet bytecode</div><div class="value ' + (hh.codeMatch ? "ok-text" : "warn-text") + '">' + (hh.codeMatch ? "match" : "unchecked") + '</div><div class="sub"><a href="https://etherscan.io/address/' + esc(hh.target) + '" target="_blank" rel="noopener">' + esc(hh.target.slice(0, 8) + "…" + hh.target.slice(-4)) + "</a></div></div></div>" +
        '<div class="split" style="margin-top:16px"><div class="card"><h3>Before and after</h3>' + bars(hh.measured, { strip: true }) + "</div>" +
        '<div class="card"><h3>Findings</h3><p>No risk patterns matched: HybridHash is pure computation with no storage writes, fixed gas or runtime CREATE.' + (bc ? " Runtime code is " + n(bc.sizeBytes) + " bytes." : "") + "</p>" +
        "<ol>" + hh.recommendations.map(function (r) { return "<li><b>" + esc(r.title) + ".</b> " + esc(r.text) + "</li>"; }).join("") + "</ol></div></div>" +
        '<div class="section-title" id="risk"><h2>Demo: a hardcoded gas limit that breaks on activation</h2><a class="btn small" href="./reports/riskprobe-report.html" target="_blank" rel="noopener">Open demo report</a></div>' +
        '<div class="card"><p>A small test contract forwards a fixed amount of gas to a function that writes a new storage slot. With 60,000 gas it worked before the fork and <b class="bad-text">reverted after it</b>. With 150,000 gas it still worked.</p>' +
        gasTable(rp.measured, true) + '<h3 style="margin-top:16px">Flags raised from its source</h3>' + rp.findings.map(findingHtml).join("") + "</div>" +
        '<div class="section-title"><h2>Reference measurements</h2><span class="muted small">' + esc(gas.client) + "</span></div>" +
        '<div class="notice">Rerun on the official Besu 26.12.1 release (SHA-256 verified): ' + cmp.identical + " of " + cmp.transactions + " transactions gave identical gas to the earlier snapshot build. The " + cmp.differences.length +
        " that differ moved by 12 to 24 gas, consistent with randomly generated test addresses containing different numbers of zero bytes in calldata. All " + cmp.transactions * 2 + " transactions succeeded.</div>" +
        '<div class="card">' + gasTable(suiteRows) + "</div>";
      if (params.get("focus") === "risk") { var el = document.getElementById("risk"); if (el) el.scrollIntoView(); }
    });
  };

  pages["/guide"] = function () {
    return Promise.all([load("guide"), load("gas")]).then(function (d) {
      var g = d[0], gi = byName(d[1]);
      app.innerHTML = backbar("Guide") + head("Optimization guide", esc(g.intro), '<a class="btn" href="./reports/optimization-guide.md" target="_blank" rel="noopener">Markdown</a>') +
        '<div class="chips" style="justify-content:flex-start;margin-bottom:12px">' + g.sections.map(function (s) { return '<a class="chip" href="#/guide?s=' + s.anchor + '">' + esc(s.title.replace(/^\d+\.\s*/, "")) + "</a>"; }).join("") + "</div>" +
        g.sections.map(function (s) {
          var rows = s.evidence.map(function (k) { return gi[k]; }).filter(Boolean);
          var pr = { Blocker: "critical", High: "high", Medium: "medium", Info: "info" }[s.priority] || "low";
          return '<div class="card guide-sec" id="g-' + s.anchor + '" style="margin-bottom:16px"><h2>' + esc(s.title) + ' <span class="badge ' + pr + '">' + esc(s.priority) + "</span></h2><p>" + esc(s.finding) + "</p>" +
            '<div class="split"><div>' + gasTable(rows) + "</div><div><h3>What to do</h3><ul>" + s.do.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul></div></div></div>";
        }).join("");
      var s = route().params.get("s"); if (s) { var el = document.getElementById("g-" + s); if (el) el.scrollIntoView(); }
    });
  };

  pages["/api"] = function () {
    return load("offer").then(function () {
      var eps = [
        ["GET", "/v1/health", "free", "Service status and payment mode"],
        ["GET", "/v1/countdown", "free", "Seconds, days, hours to activation"],
        ["GET", "/v1/readiness", "free", "Latest mainnet readiness snapshot from the monitor"],
        ["GET", "/v1/gas-table", "free", "Measured before/after table (official Besu 26.12.1)"],
        ["GET", "/v1/pricing", "free", "Payment mode and proposed per-call prices"],
        ["POST", "/v1/audit/source", "500 sats / $0.50", "Risk flags for Solidity source, each with measured evidence"],
        ["POST", "/v1/audit/bytecode", "300 sats / $0.30", "Bytecode heuristics plus a deployment estimate"],
        ["GET", "/v1/audit/address/{address}", "300 sats / $0.30", "Read-only eth_getCode, then the bytecode check"],
        ["POST", "/v1/estimate/deploy", "50 sats / $0.05", "Deployment gas before and after from runtime size"]];
      app.innerHTML = backbar("API") + head("Readiness API", "A small HTTP API for audits and readiness checks with a pluggable payment gate. Prices are proposals pending owner confirmation.") +
        '<div class="notice warn"><b>Not hosted publicly yet.</b> This page documents the API; there is no public endpoint to call today, and nothing on this site sends requests to it. Payments exist in <b>test mode only</b>: fake invoices, no wallets, no real funds. The free <a href="#/audit">quick scan</a> and <a href="#/monitor">live mainnet check</a> run in your browser instead.</div>' +
        '<div class="card"><div class="table-wrap"><table class="table"><thead><tr><th>Method</th><th>Path</th><th>Price (proposed)</th><th>What it returns</th></tr></thead><tbody>' +
        eps.map(function (e) { return '<tr><td><span class="ep ' + (e[0] === "POST" ? "post" : "") + '">' + e[0] + "</span></td><td><code>" + esc(e[1]) + "</code></td><td>" + (e[2] === "free" ? '<span class="badge info">free</span>' : esc(e[2])) + "</td><td>" + esc(e[3]) + "</td></tr>"; }).join("") +
        "</tbody></table></div></div>" +
        '<div class="split" style="margin-top:16px"><div class="card"><h3>L402 flow (Lightning-style)</h3><ol class="small"><li>Call a paid route; get <code>402</code> with <code>WWW-Authenticate: L402 token="…", invoice="…"</code>.</li><li>Pay the invoice; you receive a preimage. In test mode, <code>POST /v1/test/pay</code> returns it.</li><li>Retry with <code>Authorization: L402 &lt;token&gt;:&lt;preimage&gt;</code>.</li></ol>' +
        '<pre class="code">curl -s -X POST $API/v1/audit/source \\\n  -H "content-type: application/json" \\\n  -d \'{"source":"contract A { function f(address payable t) external { t.transfer(1); } }"}\'\n# → 402 + invoice + token\ncurl -s -X POST $API/v1/test/pay -d \'{"invoice":"lntest…"}\'\ncurl -s -X POST $API/v1/audit/source \\\n  -H "Authorization: L402 $TOKEN:$PREIMAGE" -d \'{"source":"…"}\'</pre></div>' +
        '<div class="card"><h3>x402 flow (HTTP 402 payments)</h3><ol class="small"><li>Call a paid route; get <code>402</code> with JSON payment requirements (<code>accepts[]</code>).</li><li>Build a payment for that resource. In test mode, <code>POST /v1/test/x402-pay</code> returns one on the fake <code>test-only</code> network.</li><li>Retry with the <code>X-PAYMENT</code> header. Each payment works once.</li></ol>' +
        '<pre class="code">GLAM_PAYMENTS=test-x402 python3 -m glamapi\ncurl -s -X POST $API/v1/estimate/deploy \\\n  -d \'{"runtimeBytes":7433}\'\n# → 402 {"x402Version":1,"accepts":[…]}\n</pre></div></div>' +
        '<div class="card" style="margin-top:16px"><h3>Example response: <code>POST /v1/estimate/deploy</code></h3><pre class="code">{\n  "runtimeBytes": 7433,\n  "pre": 1671425,\n  "post": 11750868,\n  "kind": "estimate",\n  "basis": "linear fit over 4 measured deployments (runtime size vs gasUsed)"\n}</pre><p class="muted small">Modes: <code>disabled</code> (free, default), <code>test-l402</code>, <code>test-x402</code>. A live gate plugs in behind the same interface. OpenAPI description at <code>/openapi.json</code>.</p></div>';
    });
  };

  pages["/monitor"] = function () {
    return load("monitor").then(function (m) {
      var s = m.summary || {};
      app.innerHTML = backbar("Monitor") + head("Mainnet readiness monitor", "Read-only checks of free public Ethereum endpoints. Saved snapshot from " + esc(m.generatedGmt) + "; it is not refreshed automatically on this site. Use the live check for the current block.") +
        countdownHtml() +
        '<div class="grid four"><div class="stat"><div class="label">Activation</div><div class="value" style="font-size:18px">' + esc(m.activationGmt) + '</div><div class="sub">timestamp ' + m.amsterdamTime + "</div></div>" +
        '<div class="stat"><div class="label">Current fork</div><div class="value">' + esc(m.currentFork) + '</div><div class="sub">as reported by eth_config</div></div>' +
        '<div class="stat"><div class="label">Schedule</div><div class="value ' + (m.matchesSnapshotTime ? "ok-text" : "warn-text") + '">' + esc(m.state) + '</div><div class="sub">' + (m.activationMismatches && m.activationMismatches.length ? m.activationMismatches.length + " source(s) disagree" : "all upstream sources agree") + "</div></div>" +
        '<div class="stat"><div class="label">Endpoints reachable</div><div class="value">' + esc((s.reachable != null ? s.reachable : "–") + " / " + (s.endpoints != null ? s.endpoints : m.endpoints.length)) + '</div><div class="sub">public JSON-RPC, no keys</div></div></div>' +
        '<div class="card" style="margin-top:16px"><div class="row" style="justify-content:space-between"><div><h3 style="margin:0">Live check from your browser</h3><p class="muted small" style="margin:4px 0 0">The table below is a saved snapshot. This button asks one public endpoint (' + esc(RPC.replace("https://", "")) + ') for its latest block and fork right now, read-only.</p></div><button class="btn primary" id="liveBtn" type="button">Check live now</button></div><div id="liveOut"></div></div>' +
        '<div class="section-title"><h2>Endpoints</h2></div><div class="card"><div class="table-wrap"><table class="table"><thead><tr><th>Endpoint</th><th>Client</th><th class="num">Block</th><th>Current fork</th><th>Next fork</th><th>Amsterdam</th></tr></thead><tbody>' +
        m.endpoints.map(function (e) {
          var ok = e.reachable;
          return "<tr><td><span class=\"dot " + (ok ? "ok" : "bad") + '"></span> ' + esc(e.endpoint.replace("https://", "")) + '</td><td class="small">' + esc(e.clientVersion || "unknown") + '</td><td class="num">' + (e.blockNumber ? n(e.blockNumber) : "–") +
            "</td><td>" + esc(e.currentFork || "unknown") + "</td><td>" + esc(e.nextFork || "unknown") + "</td><td>" + esc(e.amsterdamScheduled || "unknown") + "</td></tr>";
        }).join("") + "</tbody></table></div>" +
        '<p class="muted small">"not reported" means the endpoint answered eth_config with no next fork. Under EIP-7910 that is also what a node on a release from before the mainnet schedule returns, so it is not proof that the fork is unscheduled.</p></div>' +
        '<div class="section-title"><h2>Activation time sources</h2></div><div class="card"><table class="table"><tbody>' +
        (m.activationSources || []).map(function (x) { return "<tr><td>" + (x.matchesSnapshot ? '<span class="ok-text">✓</span>' : '<span class="bad-text">✗</span>') + '</td><td><a href="' + esc(x.url) + '" target="_blank" rel="noopener">' + esc(x.source) + '</a></td><td class="num">' + x.amsterdamTime + "</td></tr>"; }).join("") +
        "</tbody></table></div>";
      tick();
      document.getElementById("liveBtn").onclick = function () {
        var out = document.getElementById("liveOut");
        out.innerHTML = '<p class="muted"><span class="spinner"></span> Asking ' + esc(RPC.replace("https://", "")) + "…</p>";
        var call = function (method, params) {
          return fetch(RPC, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: method, params: params || [] }) })
            .then(function (r) { return r.json(); }).then(function (j) { if (j.error) throw new Error(j.error.message || "error"); return j.result; });
        };
        Promise.all([call("eth_getBlockByNumber", ["latest", false]), call("eth_config").catch(function () { return null; })]).then(function (res) {
          var b = res[0], c = res[1];
          var age = Math.max(0, Math.floor(Date.now() / 1000) - parseInt(b.timestamp, 16));
          var gmt = function (t) { return new Date(Number(t) * 1000).toISOString().replace("T", " ").slice(0, 16) + " GMT"; };
          var cur = c && c.current ? "forkId " + (c.current.forkId || "?") + (c.current.activationTime != null ? " · active since " + gmt(c.current.activationTime) : "") : "eth_config not supported";
          var next = !c ? "eth_config not supported" : !c.next ? "none reported" : (Number(c.next.activationTime) === ACT ? "Amsterdam · " : "") + gmt(c.next.activationTime);
          out.innerHTML = '<table class="table" style="margin-top:10px"><tbody><tr><td>Latest block</td><td class="num">' + n(parseInt(b.number, 16)) + " (" + age + ' s ago)</td></tr><tr><td>Current fork (eth_config)</td><td class="num">' + esc(cur) + '</td></tr><tr><td>Next fork (eth_config)</td><td class="num">' + esc(next) + "</td></tr></tbody></table>";
        }).catch(function () { out.innerHTML = '<div class="notice warn">The public endpoint did not answer. The snapshot below still applies; try again later.</div>'; });
      };
    });
  };

  var ENQUIRY_FORM = "<form class=\"enquiry\" id=\"enquiryForm\" name=\"enquiry\" method=\"POST\" action=\"/enquire-thanks.html\" data-netlify=\"true\" netlify-honeypot=\"bot-field\"><input type=\"hidden\" name=\"form-name\" value=\"enquiry\" />\n      <p class=\"hp\" aria-hidden=\"true\"><label>Leave this empty <input name=\"bot-field\" tabindex=\"-1\" autocomplete=\"off\" /></label></p>\n      <div class=\"grid two\">\n        <div class=\"field\"><label for=\"p-name\">Name</label><input id=\"p-name\" name=\"name\" type=\"text\" required maxlength=\"120\" autocomplete=\"name\" /></div>\n        <div class=\"field\"><label for=\"p-email\">Email</label><input id=\"p-email\" name=\"email\" type=\"email\" required maxlength=\"200\" autocomplete=\"email\" /></div>\n      </div>\n      <div class=\"field\"><label for=\"p-package\">Package</label><select id=\"p-package\" name=\"package\" required><option value=\"\">Choose a package…</option><option value=\"Audit Starter ($490 per contract)\" data-id=\"starter\">Audit Starter ($490 per contract)</option><option value=\"Audit Standard ($1,450 per engagement)\" data-id=\"standard\">Audit Standard ($1,450 per engagement)</option><option value=\"Audit Extended ($3,900 per protocol)\" data-id=\"extended\">Audit Extended ($3,900 per protocol)</option><option value=\"Readiness API (pay per call)\" data-id=\"api\">Readiness API (pay per call)</option><option value=\"Optimization work (from $120 per hour)\" data-id=\"optimize\">Optimization work (from $120 per hour)</option><option value=\"Not sure yet\" data-id=\"unsure\">Not sure yet</option></select></div>\n      <div class=\"field\"><label for=\"p-contract\">Contract address or repository <span class=\"muted\">(optional)</span></label><input id=\"p-contract\" name=\"contract\" type=\"text\" maxlength=\"300\" placeholder=\"0x… or https://github.com/…\" /></div>\n      <div class=\"field\"><label for=\"p-message\">Message</label><textarea id=\"p-message\" name=\"message\" required maxlength=\"4000\" rows=\"5\" placeholder=\"What do you deploy or call, and when? Which transactions matter most?\"></textarea></div>\n      <div class=\"notice warn small\"><b>Don't send secrets.</b> Never send private keys, seed phrases, passwords or API keys. A gas impact audit only needs public source code or contract addresses.</div>\n      <p class=\"muted small\">We use your name, email and message only to reply to this enquiry. Submissions are stored with Netlify, the site's host, and are not shared or used for marketing.</p><div class=\"row\"><button class=\"btn primary\" type=\"submit\">Send enquiry</button><a class=\"btn ghost\" href=\"/enquire.html\">Open as a page</a></div></form>";
  function wireEnquiry(params) {
    var f = document.getElementById("enquiryForm"); if (!f) return;
    var sel = f.querySelector('select[name="package"]');
    var pick = function (id) { var o = sel.querySelector('option[data-id="' + String(id).replace(/[^a-z]/g, "") + '"]'); if (o) sel.value = o.value; };
    if (params && params.get("package")) { pick(params.get("package")); document.getElementById("enquire").scrollIntoView(); }
    document.querySelectorAll("[data-enquire]").forEach(function (b) {
      b.addEventListener("click", function () { pick(b.getAttribute("data-enquire")); document.getElementById("enquire").scrollIntoView({ behavior: "smooth" }); setTimeout(function () { f.querySelector('input[name="name"]').focus({ preventScroll: true }); }, 400); });
    });
    f.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!f.reportValidity()) return;
      var btn = f.querySelector('button[type="submit"]'); btn.disabled = true; btn.textContent = "Sending…";
      var body = new URLSearchParams(new FormData(f)).toString();
      fetch("/", { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: body }).then(function (r) {
        if (!r.ok) throw new Error(r.status);
        document.getElementById("enquiryBox").innerHTML = '<div class="notice ok"><b>Thanks, your enquiry was sent.</b> We\'ll reply to the email address you gave.</div>';
      }).catch(function () {
        btn.disabled = false; btn.textContent = "Send enquiry";
        toast("Could not send right now. Please try again, or use the enquiry page.", "bad");
      });
    });
  }

  pages["/pricing"] = function (params) {
    return load("offer").then(function (o) {
      app.innerHTML = backbar("Pricing") + head("Pricing", esc(o.window)) +
        '<div class="notice warn"><b>Proposed pricing, pending owner confirmation.</b> Prices and delivery times below are drafts and are not yet offered to anyone.</div>' +
        '<div class="price-grid">' + o.tiers.map(function (t) {
          return '<div class="price-card' + (t.highlight ? " featured" : "") + '">' + (t.highlight ? '<span class="badge registered" style="align-self:flex-start">Suggested starting point</span>' : "") +
            "<h3 style=\"margin:0\">" + esc(t.name) + '</h3><div><span class="amount">' + esc(t.price) + '</span> <span class="unit">' + esc(t.unit) + "</span></div><ul>" +
            t.includes.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul>" +
            t.excludes.map(function (x) { return '<div class="no">✕ ' + esc(x) + "</div>"; }).join("") +
            (t.id === "quick" ? '<a class="btn small" style="margin-top:auto;align-self:flex-start" href="#/audit">Run quick scan</a>' : '<button class="btn small' + (t.highlight ? " primary" : "") + '" style="margin-top:auto;align-self:flex-start" type="button" data-enquire="' + esc(t.id) + '">Enquire</button>') + "</div>";
        }).join("") + "</div>" +
        '<div class="card" style="margin-top:16px"><h3>Every quote states</h3><ul>' + o.notIncluded.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul></div>" +
        '<div class="card" id="enquire" style="margin-top:16px"><h2 style="margin-top:0">Enquire about an audit</h2><p class="muted">Pick a package or ask a question. We reply by email.</p><div id="enquiryBox">' + ENQUIRY_FORM + "</div></div>";
      wireEnquiry(params);
    });
  };

  pages["/vault"] = function () {
    return load("gas").then(function (gas) {
      var rows = gas.rows.filter(function (r) { return /vault/i.test(r.name); });
      app.innerHTML = backbar("Vault") + head('Approval-gated vault <span class="badge soon" style="vertical-align:middle">coming later · pending audit</span>', "A treasury contract where every action needs a second, separate approval. It is not available: there are no deposits and no wallet connection on this site.") +
        '<div class="notice warn">Not offered until it has an independent security audit. Nothing here asks for funds or a wallet.</div>' +
        '<div class="grid three"><div class="feature"><h3>Two roles</h3><p>The operator proposes; a different approver approves or rejects. The operator can never approve its own proposal.</p></div>' +
        '<div class="feature"><h3>Every action is a proposal</h3><p>Withdrawals, value changes, approver rotation and key changes each need a fresh approval, expire after a set time, and run at most once.</p></div>' +
        '<div class="feature"><h3>Optional P-256 approval</h3><p>An approval can be a secp256r1 signature checked by the P256VERIFY precompile (EIP-7951), bound to the chain, vault and proposal.</p></div></div>' +
        '<div class="section-title"><h2>Measured gas on the local test network</h2></div><div class="card">' + gasTable(rows) +
        '<p class="muted small">From the Besu 26.12.1 measurement run. Creating a proposal allocates new storage, so it costs much more after the fork.</p></div>';
    });
  };

  pages["/404"] = function () {
    app.innerHTML = backbar("Not found") + '<div class="card"><h2>Page not found</h2><p>That page does not exist. <a href="#/">Go to the overview</a>.</p></div>';
    return Promise.resolve();
  };

  /* ---------- router ---------- */
  function render() {
    clearTimers();
    var r = route();
    var key = r.path.split("/").slice(0, 2).join("/") || "/";
    if (key === "") key = "/";
    var page = pages[key] || pages["/404"];
    document.querySelectorAll("#tabs a").forEach(function (a) {
      var t = a.getAttribute("href").replace(/^#/, "");
      a.classList.toggle("active", t === key);
      if (t === key) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    var act = document.querySelector("#tabs a.active"); if (act && act.scrollIntoView) act.scrollIntoView({ block: "nearest", inline: "center" });
    app.innerHTML = '<p class="muted" style="text-align:center;padding:40px"><span class="spinner"></span> Loading…</p>';
    Promise.resolve(page(r.params)).then(function () {
      timers.push(setInterval(tick, 1000)); tick();
      var titles = { "/": "Overview", "/audit": "Audit", "/report": "Sample report", "/guide": "Guide", "/api": "API", "/monitor": "Monitor", "/pricing": "Pricing", "/vault": "Vault" };
      document.title = (titles[key] ? titles[key] + " · " : "") + "Glamsterdam Ready /\\g";
      if (!r.params.get("s") && !r.params.get("focus")) window.scrollTo(0, 0);
    }).catch(function (e) {
      app.innerHTML = backbar("Error") + '<div class="notice bad">Could not load this page: ' + esc(e.message) + "</div>";
    });
  }
  window.addEventListener("hashchange", function () { recordNav(); render(); });
  document.getElementById("themeBtn").addEventListener("click", function () {
    var t = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = t; try { localStorage.setItem("glam-theme", t); } catch (e) {}
  });
  if (!stack().length || stack()[stack().length - 1] !== (location.hash || "#/")) stack([location.hash || "#/"]);
  render();
})();
