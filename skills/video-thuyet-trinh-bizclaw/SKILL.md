---
name: video-thuyet-trinh-bizclaw
description: Video ngang thuyết trình BizClaw có nhân vật dẫn.
---

# video-thuyet-trinh-bizclaw

Làm video YouTube ngang 16:9, 3–5 phút, đi sâu **một** việc thật trên web BizClaw: kéo source BizClaw bằng key GitHub, chạy bản demo tiệm hoa, quay màn hình bằng Playwright, rồi dựng có **nhân vật doanh nhân mặc vest dẫn chuyện** (dừng hình giải thích, chỉ tay, zoom, khung chỉ, phụ đề) và lồng giọng VieNeu.

Dùng khi chủ kênh nói "làm video BizClaw", "video thuyết trình / demo BizClaw", "quay màn hình web BizClaw rồi edit", "video có nhân vật dẫn về BizClaw".

Skill dựng là `dung-video-tho-nhan-vat-dan` (≥ 0.2.0, có thân vest). Skill này lo phần trước và sau nó: key, chạy demo, chọn chủ đề, quay, giọng, nhân vật, kiểm tra.

## Quy tắc không được phá

1. **Đủ key mới làm.** `check_env.py` phải `ok: true`: key GitHub đọc được repo source, key VieNeu đọc được giọng đã chọn. Thiếu thì dừng, nói rõ key nào, nhờ chủ kênh tự đặt vào biến môi trường hoặc `settings.json`. **Không in key ra chat, không nhập key nào vào web BizClaw.**
2. **Hình thật là chính.** Mọi cảnh demo quay từ web đang chạy. Bước nào không chạy được trên bản demo thì đổi chủ đề, không dựng giả.
3. **Không bịa.** Con số, tên nút, kết quả trong lời phải thấy trong bản quay. Luôn có nhãn "Dữ liệu ví dụ".
4. **Mỗi cổng chờ duyệt**, trừ khi chủ kênh nói "autopilot" (khi đó ghi lý do vào `decisions.md` của dự án dựng).
5. **Không tự đăng video.** Skill kết thúc ở file mp4 + tiêu đề, mô tả.

## Cài đặt (một lần)

1. Copy `settings.example.json` thành `settings.json` (đã `.gitignore`). Giọng mặc định là **Giọng Khang** (clone `vieneu:clone_a78c224a-…`, chỉ chạy với key VieNeu của tài khoản chủ kênh); đổi sang giọng có sẵn như `vieneu:Chí Khang` nếu dùng key khác. Chọn `run.mode`.
2. Đặt key (biến môi trường; không dán key vào chat):
   - **Key GitHub để kéo source**, một trong ba, ưu tiên theo thứ tự:
     - `BIZCLAW_DEPLOY_KEY`: deploy key **chỉ đọc** của repo `Agoobi/9bizclaw` — đường dẫn tới file khoá riêng, hoặc nội dung khoá. Để file ở `~/.ssh/bizclaw_video_deploy` thì không cần đặt biến.
     - `GITHUB_TOKEN`: token có quyền đọc repo (fine-grained: Contents read-only).
     - Đã đăng nhập `gh auth login` bằng tài khoản có quyền repo.
   - `VIENEU_API_KEY`: key tài khoản VieNeu **đang còn gói Developer** và sở hữu giọng đã chọn.
3. Cài Playwright để quay: `cd scripts/rec && npm i && npx playwright install chromium`.
4. `run.mode`:
   - `"local"`: chạy demo ngay trên máy, cần `docker`, `pnpm`, `bash` (Windows dùng Git Bash).
   - `"ssh"`: chạy trên VPS `run.ssh_host` (VPS cần git, node 22, docker), rồi `bizclaw.py tunnel` mở cổng về máy. Server demo có sẵn quy trình reset riêng thì điền `run.reset_cmd` (nhớ kèm migrate theo source mới).
5. `python -I scripts/check_env.py --probe-tts` → sửa hết `problems`. `--probe-tts` đọc thử một câu (tính phí rất ít) để bắt lỗi gói VieNeu hết hạn (`GRANT_INACTIVE`), lỗi này chỉ lộ khi đọc.

## Quy trình (các cổng)

**Cổng 1 — Key và bản demo.**
```bash
python -I scripts/check_env.py --probe-tts
python -I scripts/bizclaw.py up          # lần đầu: kéo source bằng key GitHub, Postgres/Redis riêng, seed tiệm hoa, build, chạy (10–15 phút)
python -I scripts/bizclaw.py tunnel      # chỉ khi mode ssh, chạy nền suốt lúc làm
python -I scripts/bizclaw.py login
```
Lần sau chỉ cần `bizclaw.py up` lại khi muốn cập nhật source mới nhất; trước mỗi lần quay dùng `reset`.

**Cổng 2 — Chủ đề.** Đọc `references/chu-de.md`. Dò web bằng `scripts/rec/probe.mjs`, bấm thử đủ luồng. Trình chủ kênh: chủ đề, nỗi đau có con số thấy trên màn hình, luồng demo 4–6 bước, câu kêu gọi cuối.

**Cổng 3 — Quay.** Đọc `references/quay-man-hinh.md`. `bizclaw.py reset` → `login` → viết `tmp/<ten-video>/quay.mjs` từ ví dụ → `node tmp/<ten-video>/quay.mjs`. Xem lại khung ở từng mốc; sai thì sửa script, `reset`, quay lại cả bài.

**Cổng 4 — Kịch bản.**
```bash
python -I scripts/video.py init <ten-video> --raw tmp/<ten-video>/rec/raw.mp4   # tự gắn nhân vật vest, màu, nhạc
python -I scripts/video.py analyze <ten-video>
python -I scripts/video.py frame <ten-video> <giây>
```
Đọc `references/kich-ban.md` và `references/ke-hoach.md` của skill dựng. Viết `plan.json` trong thư mục dự án dựng (`video.py dir <ten-video>`), lấy mốc từ `raw.markers.json`. Trình bảng: nhịp, loại, thời lượng, hình, lời nguyên văn. Lặp tới khi chủ kênh nói ổn.

**Cổng 5 — Giọng.**
```bash
python -I scripts/video.py tts <ten-video> --dry
python -I scripts/video.py tts <ten-video>
```
Chỉ đọc lại câu đã đổi. Cho chủ kênh nghe vài câu. VieNeu báo lỗi key/gói thì dừng và báo, không tự đổi sang giọng khác khi chưa hỏi.

**Cổng 6 — Dựng, soát, render.**
```bash
python -I scripts/video.py cut <ten-video>
cd "$(python -I scripts/video.py dir <ten-video>)"
node ../../scripts/build.mjs && npm run check
npx --yes hyperframes@0.8.226 snapshot --at <giây,...> --no-end -o qc/snap .
npx --yes hyperframes@0.8.226 render --quality delivery --output final.mp4
```
Sửa hết lỗi `check`. Xem ảnh soát theo `references/kich-ban.md`. Render chạy nền (khoảng gấp đôi thời lượng video). Kiểm `ffprobe` (độ dài, có tiếng), xem khung đầu, cuối. Gửi file kèm tiêu đề, mô tả có mốc thời gian, nguồn nhạc nếu có.

## Nhân vật

Mặc định doanh nhân: vest xanh than, sơ mi trắng, cà vạt đỏ đô, tóc vuốt gọn, râu quai nón, đứng thẳng (chủ kênh duyệt 02/12/2026: "chỉnh chu nghiêm túc, doanh nhân, men, râu, vest cà vạt"). Đổi trong `settings.json > presenter`; các trường xem `references/nhan-vat.md` của skill dựng. Giữ một nhân vật xuyên suốt kênh.

## Khi có lỗi

- `check_env` báo key GitHub 404: token chưa được cấp repo `Agoobi/9bizclaw`. Deploy key báo `Permission denied`: khoá chưa được thêm vào repo (Settings → Deploy keys) hoặc sai file khoá riêng.
- VieNeu `Invalid or revoked API key` / `GRANT_INACTIVE` / `Cloned voice … not found`: key bị thu hồi / gói hết hạn / giọng clone thuộc tài khoản khác. Chủ kênh phải sửa key; báo rõ, đừng đoán.
- `bizclaw.py up` lỗi ở build: xem log trong `<run.local_dir>/tmp/` (mode ssh: `run.remote_dir`). Windows báo `path length … exceeds max length`: để `run.local_dir` ở đường dẫn ngắn (mặc định `~/bizclaw-video`).
- Đăng nhập "Có lỗi xảy ra": DB chưa migrate theo source mới → `bizclaw.py reset`.
- Render báo Chrome không khởi động: `npx --yes hyperframes@0.8.226 browser ensure --force`.
