#!/usr/bin/env node
// Deterministic 1080x1920@30fps BORDERLESS motion-graphics renderer & FFmpeg compositor.
// Zero npm dependencies: drives local Chrome/Chromium directly via DevTools Protocol (Node 22+ WebSocket).
//
// Usage:
//   node scripts/render_overlay.mjs preview <project.json> [out_dir]
//   node scripts/render_overlay.mjs render  <project.json> [out.mp4]
//
// Optional env vars:
//   CHROME_PATH   Path to Chrome/Chromium executable (auto-detected if omitted)
//   FONTS_DIR     Directory containing BeVietnamPro-ExtraBold.ttf (uses bundled fonts/ by default)
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));

function resolveFontsDir(baseDir) {
  const candidates = [
    process.env.FONTS_DIR,
    path.join(HERE, "../fonts"),
    path.join(HERE, "../assets/fonts"),
    path.join(baseDir, "fonts"),
  ].filter(Boolean);
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  return HERE;
}

function resolveTemplateHtml() {
  const candidates = [
    path.join(HERE, "../templates/overlay_borderless.html"),
    path.join(HERE, "overlay_borderless.html"),
  ];
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  throw new Error("overlay_borderless.html template not found.");
}

function resolveChrome() {
  const candidates = [
    process.env.CHROME_PATH,
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ].filter(Boolean);
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  throw new Error("Chrome/Chromium not found. Set CHROME_PATH environment variable.");
}

async function launchChromeCdp(url, width = 1080, height = 1920) {
  const chromeBin = resolveChrome();
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), "omnireel-cdp-"));
  const proc = spawn(chromeBin, [
    "--headless=new",
    "--remote-debugging-port=0",
    `--user-data-dir=${userDataDir}`,
    `--window-size=${width},${height}`,
    "--hide-scrollbars",
    "--mute-audio",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--ignore-gpu-blocklist",
    "about:blank",
  ], { stdio: ["ignore", "pipe", "pipe"] });

  const wsBrowserUrl = await new Promise((resolve, reject) => {
    let buf = "";
    const timer = setTimeout(() => reject(new Error("Timed out waiting for Chrome DevTools endpoint")), 20000);
    const onData = (chunk) => {
      buf += chunk.toString("utf8");
      const m = buf.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) {
        clearTimeout(timer);
        resolve(m[1]);
      }
    };
    proc.stderr.on("data", onData);
    proc.stdout.on("data", onData);
    proc.once("exit", (code) => {
      clearTimeout(timer);
      reject(new Error(`Chrome exited early (${code}): ${buf.slice(-400)}`));
    });
  });

  const debugOrigin = wsBrowserUrl.replace(/^ws:/, "http:").replace(/\/devtools\/.*$/, "");
  const targets = await (await fetch(`${debugOrigin}/json/list`)).json();
  const pageTarget = targets.find((t) => t.type === "page") || targets[0];
  if (!pageTarget?.webSocketDebuggerUrl) throw new Error("No CDP page target found");

  const ws = new WebSocket(pageTarget.webSocketDebuggerUrl);
  await new Promise((res, rej) => {
    ws.addEventListener("open", res, { once: true });
    ws.addEventListener("error", rej, { once: true });
  });

  let nextId = 1;
  const pending = new Map();
  const listeners = new Map();
  ws.addEventListener("message", (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { res, rej } = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) rej(new Error(`CDP ${msg.error.code}: ${msg.error.message}`));
      else res(msg.result);
    } else if (msg.method && listeners.has(msg.method)) {
      for (const fn of listeners.get(msg.method)) fn(msg.params);
    }
  });

  const send = (method, params = {}) => new Promise((res, rej) => {
    const id = nextId++;
    pending.set(id, { res, rej });
    ws.send(JSON.stringify({ id, method, params }));
  });

  const onceEvent = (method) => new Promise((res) => {
    const arr = listeners.get(method) || [];
    const wrap = (p) => {
      listeners.set(method, (listeners.get(method) || []).filter((f) => f !== wrap));
      res(p);
    };
    arr.push(wrap);
    listeners.set(method, arr);
  });

  await send("Page.enable");
  await send("Runtime.enable");
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
  await send("Emulation.setDefaultBackgroundColorOverride", { color: { r: 0, g: 0, b: 0, a: 0 } });

  const loaded = onceEvent("Page.loadEventFired");
  await send("Page.navigate", { url });
  await loaded;

  const evalJs = async (expression) => {
    const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) {
      throw new Error(`Page JS error: ${r.exceptionDetails.exception?.description || r.exceptionDetails.text}`);
    }
    return r.result?.value;
  };

  const screenshotPng = async () => {
    const { data } = await send("Page.captureScreenshot", { format: "png", fromSurface: true });
    return Buffer.from(data, "base64");
  };

  const close = async () => {
    try { ws.close(); } catch {}
    try { proc.kill(); } catch {}
    await new Promise((r) => setTimeout(r, 150));
    try { fs.rmSync(userDataDir, { recursive: true, force: true }); } catch {}
  };

  return { evalJs, screenshotPng, close };
}

function buildOverlaySpec(proj, timings) {
  const sc = timings.scenes;
  const splitCaps = (sceneObj, parts, opts = {}) => {
    const s0 = sceneObj.speech_start;
    const s1 = sceneObj.speech_end;
    const span = Math.max(0.4, s1 - s0);
    const totalW = parts.reduce((acc, p) => acc + (p.w || 1), 0);
    let cur = s0;
    return parts.map((p, idx) => {
      const dur = ((p.w || 1) / totalW) * span;
      const start = idx === 0 ? Math.max(sceneObj.start + 0.06, cur - 0.04) : cur;
      const end = idx === parts.length - 1 ? Math.min(sceneObj.end - 0.06, cur + dur + 0.16) : cur + dur;
      cur += dur;
      return { start: Number(start.toFixed(3)), end: Number(end.toFixed(3)), segs: p.segs, ...opts };
    });
  };

  const midSteps = proj.overlay.mid_steps.map((st) => {
    const s = sc[st.scene - 1];
    const f0 = st.frac_start ?? 0;
    const f1 = st.frac_end ?? 1;
    return {
      ...st,
      start: Number((s.start + s.duration * f0).toFixed(3)),
      end: Number((s.start + s.duration * f1).toFixed(3)),
    };
  });

  const captions = [];
  for (let i = 0; i < proj.beats.length; i++) {
    const beat = proj.beats[i];
    const opts = {};
    if (i === proj.beats.length - 2) opts.onOffer = true;
    if (i === proj.beats.length - 1) opts.aboveCta = true;
    captions.push(...splitCaps(sc[i], beat.captions, opts));
  }

  return {
    videoId: proj.id,
    totalDuration: timings.total_duration,
    totalFrames: timings.total_frames,
    scenes: sc,
    layout: proj.overlay.layout || {},
    theme: proj.overlay.theme,
    hookTitle: proj.overlay.hook_title,
    progressPrefix: proj.overlay.progress_prefix || "Bước",
    progressTotal: proj.overlay.progress_total || 3,
    midSteps,
    offer: proj.overlay.offer,
    cta: proj.overlay.cta,
    captions,
  };
}

const [, , mode = "render", projArg, outArg] = process.argv;
if (!projArg) {
  console.error("Usage: node render_overlay.mjs <preview|render> <project.json> [out_path]");
  process.exit(1);
}

const projPath = path.resolve(projArg);
const baseDir = path.dirname(projPath);
const proj = JSON.parse(fs.readFileSync(projPath, "utf8"));
const timings = JSON.parse(fs.readFileSync(path.join(baseDir, "timings.json"), "utf8"));
const spec = buildOverlaySpec(proj, timings);
const fontsDir = resolveFontsDir(baseDir);

const templateHtmlPath = resolveTemplateHtml();
const server = http.createServer((req, res) => {
  const urlPath = decodeURIComponent(req.url.split("?")[0]);
  if (urlPath === "/" || urlPath === "/overlay_borderless.html") {
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    return fs.createReadStream(templateHtmlPath).pipe(res);
  }
  if (urlPath.startsWith("/fonts/")) {
    const f = path.join(fontsDir, path.basename(urlPath));
    if (fs.existsSync(f)) {
      res.writeHead(200, { "Content-Type": "font/ttf" });
      return fs.createReadStream(f).pipe(res);
    }
  }
  res.writeHead(404);
  res.end();
}).listen(0, "127.0.0.1");
await new Promise((r) => server.once("listening", r));
const port = server.address().port;

const cdp = await launchChromeCdp(`http://127.0.0.1:${port}/overlay_borderless.html`, 1080, 1920);
try {
  await cdp.evalJs("document.fonts.ready");
  await cdp.evalJs(`window.initOverlay(${JSON.stringify(spec)})`);

  if (mode === "preview") {
    const outDir = path.resolve(outArg || path.join(baseDir, "_preview"));
    fs.mkdirSync(outDir, { recursive: true });
    const sc = timings.scenes;
    const rawDir = path.join(baseDir, "raw-clips");
    const picks = [
      ["01_hook", sc[0].start + sc[0].duration * 0.45, proj.shots.find((s) => s.scene === 1)],
      ["02_proof", sc[1].start + sc[1].duration * 0.45, proj.shots.find((s) => s.scene === 2)],
      ["06_offer", sc[5].start + sc[5].duration * 0.45, proj.shots.find((s) => s.scene === 6)],
      ["07_cta", sc[6].start + sc[6].duration * 0.55, proj.shots.find((s) => s.scene === 7)],
    ];
    for (const [lbl, t, shot] of picks) {
      await cdp.evalJs(`window.renderAt(${t})`);
      const ovPng = path.join(outDir, `_${lbl}_ov.png`);
      const compJpg = path.join(outDir, `${proj.id}_${lbl}.jpg`);
      fs.writeFileSync(ovPng, await cdp.screenshotPng());
      const bgFile = shot.preview_bg ? path.join(baseDir, shot.preview_bg) : path.join(rawDir, `kf_${shot.id}.png`);
      await new Promise((resolve, reject) => {
        const p = spawn("ffmpeg", [
          "-y", "-loglevel", "error", "-i", bgFile, "-i", ovPng,
          "-filter_complex", "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[bg];[bg][1:v]overlay=0:0[out]",
          "-map", "[out]", "-frames:v", "1", compJpg,
        ]);
        p.on("close", (code) => (code === 0 ? resolve() : reject(new Error(`ffmpeg ${code}`))));
      });
      fs.unlinkSync(ovPng);
      console.log("Preview OK:", compJpg);
    }
  } else {
    const t0 = Date.now();
    const baseMp4 = path.join(baseDir, "_work", "base_seamless.mp4");
    const mixAudio = path.join(baseDir, "audio", "mix_final.m4a");
    const finalMp4 = path.resolve(outArg || path.join(baseDir, "..", `${proj.id}.mp4`));

    console.log(`=== Rendering borderless overlay: ${proj.id} (${spec.totalFrames} frames) ===`);
    const ff = spawn("ffmpeg", [
      "-nostdin", "-y", "-loglevel", "error",
      "-i", baseMp4,
      "-f", "image2pipe", "-vcodec", "png", "-framerate", "30", "-i", "-",
      "-i", mixAudio,
      "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[vout]",
      "-map", "[vout]", "-map", "2:a",
      "-c:v", "libx264", "-profile:v", "high", "-level", "4.2", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", "30",
      "-c:a", "copy", "-movflags", "+faststart", "-shortest",
      finalMp4,
    ], { stdio: ["pipe", "inherit", "inherit"] });

    for (let f = 0; f < spec.totalFrames; f++) {
      await cdp.evalJs(`window.renderAt(${f / 30.0})`);
      const buf = await cdp.screenshotPng();
      if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once("drain", r));
      if ((f + 1) % 120 === 0 || f === spec.totalFrames - 1) {
        console.log(`  [${proj.id}] frame ${f + 1}/${spec.totalFrames} (${((Date.now() - t0) / 1000).toFixed(1)}s)`);
      }
    }
    ff.stdin.end();
    const code = await new Promise((r) => ff.on("close", r));
    if (code !== 0) throw new Error(`ffmpeg composite exited ${code}`);
    console.log(`[FINAL OK] ${finalMp4} (${(fs.statSync(finalMp4).size / 1048576).toFixed(2)} MB)`);
  }
} finally {
  await cdp.close();
  server.close();
}
