// Đăng nhập bản demo, lưu phiên vào REC_STATE để script quay mở thẳng trang trong. Gọi qua `bizclaw.py login`.
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";

const { REC_BASE, REC_EMAIL, REC_PASSWORD, REC_STATE } = process.env;
if (!REC_BASE || !REC_EMAIL || !REC_PASSWORD || !REC_STATE) throw new Error("Thiếu REC_BASE / REC_EMAIL / REC_PASSWORD / REC_STATE");
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, locale: "vi-VN" });
const page = await ctx.newPage();
await page.goto(`${REC_BASE}/sign-in`, { waitUntil: "load" });
await page.fill("input[type=email], input[name=email]", REC_EMAIL);
await page.fill("input[type=password]", REC_PASSWORD);
try {
  await Promise.all([page.waitForURL((u) => !u.pathname.includes("sign-in"), { timeout: 30000 }), page.keyboard.press("Enter")]);
} catch {
  const err = await page.locator("[role=alert], .text-destructive").first().innerText().catch(() => "");
  console.error(`Đăng nhập không được. ${err} Nếu là "Có lỗi xảy ra": xem log web, thường do DB chưa migrate theo source mới.`);
  process.exit(1);
}
fs.mkdirSync(path.dirname(REC_STATE), { recursive: true });
await ctx.storageState({ path: REC_STATE });
console.log("đã đăng nhập, lưu phiên", REC_STATE);
await browser.close();
