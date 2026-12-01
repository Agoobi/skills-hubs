// Quay màn hình bản demo BizClaw như người thật: con trỏ giả có vòng sáng khi bấm, di chuột cong, gõ có nhịp.
// Ghi khung bằng CDP screencast, ráp thành mp4 30 fps, kèm <tên>.markers.json (mốc thời gian theo giây trong mp4).
// Dùng: const s = await startSession("raw", { outDir }); await s.run(async () => { await s.begin("/dashboard"); ... });
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

export const BASE = process.env.REC_BASE ?? "http://127.0.0.1:3210";
const STATE = process.env.REC_STATE ?? fileURLToPath(new URL("../../tmp/state.json", import.meta.url));
const CURSOR_JS = `
(() => {
  const install = () => {
    if (document.getElementById('__cur')) return;
    const c = document.createElement('div'); c.id = '__cur';
    c.innerHTML = '<svg width="30" height="30" viewBox="0 0 24 24"><path d="M4 2.5 L4 19.5 L8.6 15.3 L11.6 22 L14.6 20.7 L11.7 14.1 L18 14.1 Z" fill="#111" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/></svg>';
    Object.assign(c.style, {position:'fixed', left:'0', top:'0', width:'30px', height:'30px', zIndex:2147483647, pointerEvents:'none', transform:'translate(-4px,-2px)', filter:'drop-shadow(0 2px 3px rgba(0,0,0,.35))'});
    document.documentElement.appendChild(c);
    const pos = window.__curPos || {x: 960, y: 540};
    c.style.left = pos.x + 'px'; c.style.top = pos.y + 'px';
    addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; window.__curPos = {x:e.clientX,y:e.clientY}; try{sessionStorage.setItem('__cur', JSON.stringify(window.__curPos))}catch{} }, true);
    addEventListener('mousedown', e => {
      const r = document.createElement('div');
      Object.assign(r.style, {position:'fixed', left:(e.clientX-18)+'px', top:(e.clientY-18)+'px', width:'36px', height:'36px', borderRadius:'50%', border:'3px solid rgba(37,99,255,.95)', background:'rgba(37,99,255,.18)', zIndex:2147483646, pointerEvents:'none', transition:'transform .45s ease-out, opacity .45s ease-out'});
      document.documentElement.appendChild(r);
      requestAnimationFrame(() => { r.style.transform = 'scale(1.9)'; r.style.opacity = '0'; });
      setTimeout(() => r.remove(), 500);
    }, true);
  };
  try { window.__curPos = JSON.parse(sessionStorage.getItem('__cur')) || undefined; } catch {}
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install); else install();
  new MutationObserver(() => { if (!document.getElementById('__cur') && document.body) install(); }).observe(document, {childList:true, subtree:true});
})();`;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

export async function startSession(name, { outDir = "rec" } = {}) {
  const dir = path.resolve(outDir, name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(path.join(dir, "frames"), { recursive: true });
  const browser = await chromium.launch({ args: ["--hide-scrollbars", "--font-render-hinting=none"] });
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1, storageState: STATE, locale: "vi-VN", timezoneId: "Asia/Ho_Chi_Minh" });
  await ctx.addInitScript(CURSOR_JS);
  const page = await ctx.newPage();
  const cdp = await ctx.newCDPSession(page);
  const frames = [];
  let n = 0;
  cdp.on("Page.screencastFrame", async (f) => {
    const file = path.join(dir, "frames", `${String(n++).padStart(6, "0")}.jpg`);
    fs.writeFileSync(file, Buffer.from(f.data, "base64"));
    frames.push({ file, t: f.metadata.timestamp });
    cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }).catch(() => {});
  });
  const markers = [];
  let t0 = null;
  let mouse = { x: 960, y: 540 };

  const s = {
    page, ctx,
    async begin(pathname) {
      await page.goto(BASE + pathname, { waitUntil: "load" });
      await page.waitForTimeout(2500);
      await page.mouse.move(mouse.x, mouse.y);
      await cdp.send("Page.startScreencast", { format: "jpeg", quality: 88, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
      await sleep(400);
      t0 = Date.now() / 1000;
      s.mark("start");
    },
    mark(label) { const t = Date.now() / 1000 - t0; markers.push({ label, t: +t.toFixed(3) }); console.log(`  [${t.toFixed(1)}] ${label}`); },
    async wait(ms) { await sleep(ms); },
    async moveTo(x, y, ms) {
      const dist = Math.hypot(x - mouse.x, y - mouse.y);
      const dur = ms ?? Math.min(1100, Math.max(350, dist * 0.75));
      const steps = Math.max(8, Math.round(dur / 16));
      const sx = mouse.x, sy = mouse.y;
      // slight arc so the path looks hand-made
      const bend = Math.min(60, dist * 0.08) * (Math.random() > 0.5 ? 1 : -1);
      for (let i = 1; i <= steps; i++) {
        const k = ease(i / steps);
        const px = sx + (x - sx) * k + (-(y - sy) / (dist || 1)) * bend * Math.sin(Math.PI * k);
        const py = sy + (y - sy) * k + ((x - sx) / (dist || 1)) * bend * Math.sin(Math.PI * k);
        await page.mouse.move(px, py);
        await sleep(dur / steps);
      }
      mouse = { x, y };
    },
    async box(target, timeout = 20000) {
      const loc = typeof target === "string" ? page.locator(target).first() : target.first();
      await loc.waitFor({ state: "visible", timeout });
      await loc.scrollIntoViewIfNeeded().catch(() => {});
      const b = await loc.boundingBox();
      if (!b) throw new Error("no box for " + target);
      return b;
    },
    async hover(target, { dx = 0.5, dy = 0.5, pause = 500, strict = false } = {}) {
      let b;
      try { b = await s.box(target, strict ? 20000 : 6000); } catch (e) { if (strict) throw e; console.log("  WARN hover miss:", String(target).slice(0, 120)); return null; }
      await s.moveTo(b.x + b.width * dx, b.y + b.height * dy);
      await sleep(pause);
      return b;
    },
    async click(target, opts = {}) {
      await s.hover(target, { pause: opts.pause ?? 450, dx: opts.dx, dy: opts.dy, strict: true });
      await page.mouse.down(); await sleep(70); await page.mouse.up();
      await sleep(opts.after ?? 900);
    },
    async type(text, { delay = 55 } = {}) {
      for (const ch of text) { await page.keyboard.type(ch); await sleep(delay * (0.6 + Math.random() * 0.8)); }
    },
    async scroll(dy, { at, steps } = {}) {
      if (at) await s.moveTo(at[0], at[1]);
      const n = steps ?? Math.max(6, Math.round(Math.abs(dy) / 40));
      for (let i = 0; i < n; i++) { await page.mouse.wheel(0, dy / n); await sleep(28); }
      await sleep(500);
    },
    async nav(label) { // click a sidebar link by its text
      const esc = label.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const link = page.locator(`a[data-sidebar=menu-button]`).filter({ hasText: new RegExp(`^\\s*${esc}\\s*(\\d+)?\\s*$`) }).first();
      await s.click(link, { after: 300 });
      await page.waitForLoadState("load").catch(() => {});
      await sleep(1800);
    },
    async run(fn) {
      try { await fn(); } catch (e) { console.log("  ERROR", e.message.split(String.fromCharCode(10))[0]); s.mark("error"); }
      await s.end();
    },
    async end() {
      s.mark("end");
      await sleep(600);
      await cdp.send("Page.stopScreencast").catch(() => {});
      await sleep(300);
      await browser.close();
      // assemble: each frame lasts until the next one
      const list = [];
      for (let i = 0; i < frames.length; i++) {
        const next = i + 1 < frames.length ? frames[i + 1].t : frames[i].t + 0.5;
        list.push(`file '${frames[i].file.replace(/\\/g, "/")}'`, `duration ${Math.max(0.001, next - frames[i].t).toFixed(4)}`);
      }
      list.push(`file '${frames.at(-1).file.replace(/\\/g, "/")}'`);
      fs.writeFileSync(path.join(dir, "list.txt"), list.join("\n"));
      const offset = t0 - frames[0].t; // markers are relative to t0; video starts at frames[0]
      const out = path.resolve(outDir, `${name}.mp4`);
      execFileSync("ffmpeg", ["-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", path.join(dir, "list.txt"), "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "16", "-preset", "medium", out]);
      fs.writeFileSync(path.resolve(outDir, `${name}.markers.json`), JSON.stringify(markers.map((m) => ({ ...m, t: +(m.t + offset).toFixed(3) })), null, 2));
      fs.rmSync(path.join(dir, "frames"), { recursive: true, force: true });
      console.log("saved", out, "frames", frames.length);
    },
  };
  return s;
}
