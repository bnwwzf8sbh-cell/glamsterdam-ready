// Full-page desktop + mobile screenshots of every route via Chrome DevTools Protocol (Node 22+ WebSocket).
// usage: node scripts/screens.mjs http://127.0.0.1:18977 screens
import { spawn } from "node:child_process";
import { writeFileSync, mkdirSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const base = process.argv[2] || "http://127.0.0.1:18977";
const outDir = process.argv[3] || "screens";
const only = process.argv[4];
mkdirSync(outDir, { recursive: true });
const routes = [["home", "#/"], ["audit", "#/audit"], ["audit-scan", "#/audit?example=1"], ["report", "#/report"], ["guide", "#/guide"], ["api", "#/api"], ["monitor", "#/monitor"], ["pricing", "#/pricing"], ["vault", "#/vault"], ["home-dark", "#/"]];
const devices = [["desktop", 1440, 900, 1, false], ["mobile", 390, 844, 2, true]];
const port = 19333;
const prof = mkdtempSync(join(tmpdir(), "glam-chrome-"));
const chrome = spawn("google-chrome", ["--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ver;
for (let i = 0; i < 50; i++) { try { ver = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); break; } catch { await sleep(200); } }
const page = ver.find((t) => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r));
let id = 0; const pending = new Map();
ws.addEventListener("message", (e) => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } });
const send = (method, params = {}) => new Promise((res) => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
const evalJs = async (expr) => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
await send("Page.enable"); await send("Runtime.enable");
const errors = [];
for (const [dev, w, h, scale, mobile] of devices) {
  for (const [name, hash] of routes) {
    if (only && !name.startsWith(only)) continue;
    await send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: scale, mobile });
    await send("Page.navigate", { url: base + "/" + hash.replace("?example=1", "") });
    await sleep(1500);
    await evalJs(`(function(){document.documentElement.dataset.theme = ${name === "home-dark" ? '"dark"' : '"light"'};})()`);
    if (hash.includes("example=1")) { await evalJs('document.getElementById("exampleBtn").click()'); await sleep(400); }
    const err = await evalJs('(document.querySelector(".notice.bad")||{}).textContent||""');
    if (err) errors.push(`${dev}/${name}: ${err}`);
    const height = await evalJs("Math.ceil(document.documentElement.scrollHeight)");
    const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true, clip: { x: 0, y: 0, width: w, height: Math.min(height, 12000), scale: 1 } });
    writeFileSync(join(outDir, `${name}-${dev}.png`), Buffer.from(shot.result.data, "base64"));
    console.log(`${name}-${dev}.png ${w}x${height}`);
  }
}
// back-navigation check: overview -> pricing -> Back returns to overview; direct open -> Back goes home
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
await send("Page.navigate", { url: base + "/#/" }); await sleep(1200);
await evalJs('sessionStorage.clear(); location.reload()'); await sleep(1500);
await evalJs('location.hash = "#/audit"'); await sleep(800);
await evalJs('location.hash = "#/pricing"'); await sleep(800);
await evalJs('goBack()'); await sleep(800);
const b1 = await evalJs("location.hash");
await evalJs('goBack()'); await sleep(800);
const b2 = await evalJs("location.hash");
await send("Page.navigate", { url: "about:blank" }); await sleep(300);
await evalJs('try{sessionStorage.clear()}catch(e){}');
await send("Page.navigate", { url: base + "/#/vault" }); await sleep(1200);
await evalJs('sessionStorage.clear(); location.reload()'); await sleep(1500);
await evalJs('goBack()'); await sleep(800);
const b3 = await evalJs("location.hash");
console.log(JSON.stringify({ backFromPricing: b1, backAgain: b2, backFromDirectVault: b3, errors }));
ws.close(); chrome.kill();
