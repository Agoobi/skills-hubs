// VÍ DỤ ĐÃ CHẠY THẬT (01/12/2026): giao việc nhắc công nợ cho AI bằng Workflow (mẫu WF6), chạy thử, duyệt 3 lượt, bật tự động.
// Copy vào tmp/<ten-video>/quay.mjs rồi sửa. Chạy: node tmp/<ten-video>/quay.mjs  → tmp/<ten-video>/rec/raw.mp4 + raw.markers.json
// Mỗi s.mark("...") là một mốc để chọn đoạn khi viết plan.json. Chọn chữ/nút theo đúng chữ trên màn hình (dò bằng probe.mjs).
import { fileURLToPath } from "node:url";
import { startSession } from "../../scripts/rec/lib.mjs";
const OUT = fileURLToPath(new URL("./rec", import.meta.url));
const s = await startSession("raw", { outDir: OUT });
const { page } = s;
const sheet = () => page.locator("[role=dialog]").last();
const sheetText = () => sheet().innerText().catch(() => "");
const waitText = async (re, ms = 60000) => { const end = Date.now() + ms; while (Date.now() < end) { if (re.test(await sheetText())) return true; await s.wait(400); } console.log("  WARN timeout", re); return false; };
const wheel = async (dy) => s.scroll(dy, { at: [1580, 640] });
const openWF6 = async () => { await s.click(page.getByText("WF6 · Tài chính").first(), { after: 1600 }); };
const runAndApprove = async (n, slow) => {
  s.mark(`run${n}`);
  await s.click(page.getByRole("button", { name: /Chạy thử ngay/ }), { after: 600 });
  await waitText(/Chờ chủ duyệt/);
  s.mark(`run${n}-pending`);
  await s.wait(slow ? 1500 : 600);
  if (slow) {
    await s.hover(sheet().getByText("Chờ chủ duyệt").first(), { pause: 1400 });
    await s.hover(sheet().getByText("Nhắc công nợ").first(), { pause: 900 });
    await s.hover(sheet().getByText(/Đã nhắc|Không có hoá đơn/).first(), { pause: 1800 });
    await s.hover(sheet().getByText("Rà hợp đồng").nth(0), { pause: 900 });
    await s.hover(sheet().getByText(/Báo cáo sẽ gửi/).first(), { pause: 1200 });
    await s.hover(sheet().getByRole("button", { name: "Từ chối" }).first(), { pause: 1200 });
  }
  await s.click(sheet().getByRole("button", { name: /Duyệt & gửi/ }).first(), { after: 1800 });
  s.mark(`run${n}-approved`);
};
await s.run(async () => {
  await s.begin("/dashboard");
  await s.wait(800);
  // 1. Vấn đề: tiền khách nợ quá hạn
  s.mark("finance");
  await s.nav("Kế toán");
  await s.hover(page.getByText("Khách còn nợ").first(), { pause: 1500 });
  await s.hover(page.getByText(/Quá hạn 28/).first(), { pause: 1800 });
  s.mark("finance-tab");
  await s.click(page.getByRole("tab", { name: /Hoá đơn/ }), { after: 1800 });
  await s.hover(page.getByText(/Quá hạn 31–60 ngày/).first(), { pause: 1800 });
  s.mark("riverside");
  await s.hover(page.getByText("INV-2610-0002 · Khách sạn Riverside").first(), { pause: 1500 });
  await s.hover(page.getByText(/trễ 34 ngày/).first(), { pause: 2200 });
  // 2. Workflow trống, giao việc mới
  s.mark("workflow");
  await s.nav("Workflow");
  await s.hover(page.getByText(/Mỗi việc lặp lại là một workflow/).first(), { pause: 2200, dx: 0.3 });
  await s.hover(page.getByText("Đang thử nghiệm").first(), { pause: 1200 });
  await s.hover(page.getByText("Tự động").first(), { pause: 1200 });
  s.mark("new");
  await s.click(page.getByRole("button", { name: "Giao việc mới" }), { after: 1400 });
  await s.hover(page.getByText("AI bóc tách từ mô tả").first(), { pause: 1400 });
  for (const n of ["WF1", "WF3", "WF5"]) await s.hover(page.getByRole("button", { name: new RegExp(n) }), { pause: 350 });
  s.mark("pick-wf6");
  await s.hover(page.getByRole("button", { name: /WF6/ }), { pause: 1600 });
  await s.click(page.getByRole("button", { name: /WF6/ }), { after: 2200 });
  // 3. Thiết kế PDCA
  s.mark("pdca");
  await s.click(sheet().getByText("Thiết kế PDCA").first(), { after: 1500 });
  await s.hover(sheet().getByText("Mục tiêu").first(), { pause: 1600 });
  s.mark("plan");
  await s.hover(sheet().getByText("Đầu vào").first(), { pause: 1200 });
  await s.hover(sheet().getByText("Tiêu chí đạt").first(), { pause: 1200 });
  await s.hover(sheet().getByText("Người duyệt").first(), { pause: 1200 });
  await s.hover(sheet().getByText(/Phạm vi được tự động/).first(), { pause: 1400 });
  s.mark("do");
  await wheel(430);
  await s.wait(600);
  await s.hover(sheet().locator("select").nth(0), { pause: 1500 });
  await s.hover(sheet().locator("select").nth(1), { pause: 1500 });
  await wheel(330);
  await s.hover(sheet().locator("select").nth(2), { pause: 900 });
  await s.hover(sheet().locator("select").nth(4), { pause: 900 });
  s.mark("check");
  await wheel(600);
  await s.hover(sheet().getByText(/Check — kiểm chứng/).first(), { pause: 1200 });
  await s.hover(sheet().getByText(/Không hoá đơn quá hạn nào/).first(), { pause: 2000, dx: 0.3 });
  s.mark("act");
  await s.hover(sheet().getByText("Khi lỗi").first(), { pause: 1200 });
  await s.hover(sheet().getByText(/Điều kiện dừng/).first(), { pause: 1500 });
  s.mark("schedule");
  await s.hover(sheet().getByText(/Lịch chạy \(cron\)/).first(), { pause: 1500 });
  s.mark("approve-toggle");
  await s.hover(sheet().getByText("Kết quả cần chủ duyệt").first(), { pause: 1400 });
  await s.click(sheet().getByRole("switch").last(), { after: 1000 });
  await s.click(sheet().getByRole("button", { name: "Lưu thiết kế" }), { after: 2000 });
  s.mark("saved");
  // 4. Thử nghiệm
  await wheel(-3000);
  s.mark("trial");
  await s.click(sheet().getByText("Lịch sử chạy").first(), { after: 900 });
  await s.click(sheet().getByRole("button", { name: "Bắt đầu thử nghiệm" }), { after: 2000 });
  await s.hover(sheet().getByText(/Thử nghiệm: \d\/3/).first(), { pause: 2000 });
  await runAndApprove(1, true);
  // 5. Thông báo cho chủ
  await page.keyboard.press("Escape"); await s.wait(800);
  s.mark("notif");
  await s.nav("Thông báo");
  await page.getByText(/hoá đơn quá hạn —/).first().waitFor({ timeout: 20000 }).catch(() => {});
  await s.wait(800);
  await s.hover(page.getByText(/hoá đơn quá hạn —/).first(), { pause: 2200 });
  await s.hover(page.getByText(/INV-2610-0002/).first(), { pause: 1800 });
  // 6. Duyệt đủ 3 lượt
  s.mark("back");
  await s.nav("Workflow");
  await openWF6();
  await runAndApprove(2, false);
  await runAndApprove(3, false);
  await page.keyboard.press("Escape"); await s.wait(600);
  await page.reload({ waitUntil: "load" }); await s.wait(2500);
  s.mark("reopen");
  await openWF6();
  await s.hover(sheet().getByText(/đủ điều kiện bật tự động/).first(), { pause: 2200 });
  s.mark("auto");
  await s.click(sheet().getByRole("button", { name: "Bật tự động" }), { after: 2200 });
  await s.hover(sheet().getByText("Tự động theo lịch").first(), { pause: 2200 });
  await s.hover(sheet().getByRole("button", { name: "Tạm dừng" }), { pause: 1400 });
  await page.keyboard.press("Escape"); await s.wait(1500);
  s.mark("list");
  await s.hover(page.getByText("Chạy theo lịch cron").first(), { pause: 1600 });
  await s.hover(page.getByText("WF6 · Tài chính").first(), { pause: 1500 });
  await s.hover(page.getByText("Tự động theo lịch").first(), { pause: 2000 });
  await s.wait(1000);
});
