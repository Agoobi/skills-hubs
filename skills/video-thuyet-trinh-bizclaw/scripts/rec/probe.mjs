// Dò một trang trước khi viết script quay: liệt kê nút / ô / tab đang hiện kèm toạ độ, in chữ trong trang, chụp ảnh.
//   node probe.mjs /workflows "role:button=Giao việc mới" "click:AI bóc tách" "wait:2000" "shot:wf"
// Hành động: click:<chữ> | role:<role>=<tên> | clicksel:<css> | type:<css>=<chữ> | wait:<ms> | shot:<tên>
// Trên Git Bash (Windows) đặt MSYS_NO_PATHCONV=1 để "/workflows" không bị đổi thành đường dẫn ổ đĩa.
import { chromium } from "playwright";
import fs from "node:fs";
import { BASE } from "./lib.mjs";
import { fileURLToPath } from "node:url";

const STATE = process.env.REC_STATE ?? fileURLToPath(new URL("../../tmp/state.json", import.meta.url));
const OUT = fileURLToPath(new URL("../../tmp/probe/", import.meta.url));
fs.mkdirSync(OUT, { recursive: true });
const [pathname, ...actions] = process.argv.slice(2);
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, storageState: STATE, locale: "vi-VN" });
const page = await ctx.newPage();
page.on("response", async (r) => {
  if (r.request().method() === "POST") {
    const t = await r.text().catch(() => "");
    if (/"ok":false|error/.test(t)) console.log("POST lỗi:", t.slice(0, 300).replace(/\n/g, " "));
  }
});
await page.goto(BASE + pathname, { waitUntil: "load" });
await page.waitForTimeout(2500);
for (const a of actions) {
  const [k, ...rest] = a.split(":"); const v = rest.join(":");
  try {
    if (k === "click") await page.getByText(v, { exact: false }).first().click({ timeout: 8000 });
    else if (k === "role") { const [role, name] = v.split("="); await page.getByRole(role, { name }).first().click({ timeout: 8000 }); }
    else if (k === "clicksel") await page.locator(v).first().click({ timeout: 8000 });
    else if (k === "type") { const [sel, txt] = v.split("="); await page.locator(sel).first().fill(txt); }
    else if (k === "wait") await page.waitForTimeout(+v);
    else if (k === "shot") await page.screenshot({ path: `${OUT}${v}.jpg`, quality: 75 });
    await page.waitForTimeout(1200);
  } catch (e) { console.log("KHÔNG LÀM ĐƯỢC", a, e.message.split("\n")[0]); }
}
const items = await page.evaluate(() => {
  const vis = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight && getComputedStyle(el).visibility !== "hidden"; };
  return [...document.querySelectorAll("button, a[href], input, textarea, select, [role=tab], [role=switch], [role=combobox]")].filter(vis).map((el) => {
    const r = el.getBoundingClientRect();
    const name = (el.innerText || el.getAttribute("aria-label") || el.getAttribute("placeholder") || el.getAttribute("href") || "").trim().replace(/\s+/g, " ").slice(0, 60);
    return `${el.tagName.toLowerCase()}${el.getAttribute("role") ? "[" + el.getAttribute("role") + "]" : ""} "${name}" @${Math.round(r.x)},${Math.round(r.y)} ${Math.round(r.width)}x${Math.round(r.height)}`;
  });
});
console.log(items.join("\n"));
const scope = (await page.locator("[role=dialog]").count()) ? "[role=dialog]" : "main";
console.log("\n--- chữ trong", scope, "---\n" + (await page.innerText(scope).catch(() => "")).replace(/\n+/g, " | ").slice(0, 3000));
await page.screenshot({ path: `${OUT}probe.jpg`, quality: 75 });
console.log("\nảnh:", `${OUT}probe.jpg`);
await browser.close();
