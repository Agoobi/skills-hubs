---
name: omnireel-video
description: Video dọc 9:16 kiểu OmniReel liền mạch, borderless.
---

# Video quảng cáo dọc 9:16 kiểu OmniReel liền mạch (Borderless)

Quy trình khép kín biến kịch bản 5 nhịp ~20–24 giây thành video 1080×1920@30fps liền mạch từ hình đến tiếng cho các ngành thời trang, nha khoa, spa, bán lẻ — sử dụng **Muse AI Gateway** (`/v1/images/generations`, `/v1/videos/generations`), **VieNeu TTS**, **FFmpeg** và renderer **Chrome CDP không phụ thuộc gói npm ngoài**.

Dùng khi người dùng gửi API gen video kiểu Muse (`Base URL` + `mk_live_...`) và kịch bản OmniReel 5 nhịp (hoặc nhờ tự nghĩ kịch bản tương tự) rồi đóng gói thành folder / `.zip`. Tham khảo thêm skill `safe-zone-chu-9x16` khi điều chỉnh cỡ chữ và lề an toàn.

## Luật bắt buộc (đúc rút từ sản xuất thực tế)

1. **Edit Borderless — Cấm dựng thẻ card / pill hộp (chống AI slop).** Không đặt chữ trong hộp trắng bo tròn, thẻ kính mờ (`backdrop-filter` card), viền dày hay khung pill đen sau phụ đề. Mọi chữ (tiêu đề hook, tiến trình `Ngày 1/5`, nhãn sản phẩm, ưu đãi, CTA, phụ đề) nổi **trực tiếp trên hình** nhờ nền chuyển sắc mượt không viền (`linear-gradient`) + bóng chữ đa lớp + đường kẻ mảnh `1.5–2.5 px`. Xem chi tiết trong `references/thiet-ke-borderless.md`.
2. **Khóa danh tính & bối cảnh 2 bước (không đưa ảnh sai đồ thẳng vào gen video).**
   - Bước A: Tạo **1 ảnh gốc (`00_anchor.png`, 9:16)** khóa chặt gương mặt, kiểu tóc, căn phòng, góc máy, hướng nắng.
   - Bước B: Dùng `POST /v1/images/generations` kèm `reference_image = anchor_file_id` sinh **keyframe riêng cho từng cảnh** (chỉ đổi bộ đồ / bước dịch vụ, giữ nguyên mặt & phòng).
   - Bước C: Dùng `POST /v1/videos/generations` kèm `reference_image = keyframe_file_id` (4–6 s). Nhờ khung đầu đã mặc đúng bộ đồ / ở đúng bối cảnh, clip không bị biến hình giật cục ở giây đầu.
3. **Kiểm contact sheet keyframe trước khi gen video.** Gen xong bộ keyframe thì ghép bảng lưới `4x2` tự mở xem trước. Khung nào lệch mặt, thừa ngón, sai đồ thì sửa ngay bước ảnh — rẻ và nhanh gấp 5 lần sửa video.
4. **Thu giọng VieNeu một mạch, lấy giọng làm đồng hồ chuẩn.** Không gọi TTS rời 7 lần (mỗi câu một cao độ, nghe ghép cục). Ghi cả bài cách nhau bằng xuống dòng `\n`, dùng `scripts/prep_audio.py` dò khoảng lặng, thu gọn khoảng nghỉ giữa câu về nhịp thở tự nhiên (`0.20–0.24 s`), sinh `timings.json` rồi cắt hình + phụ đề bám khít từng câu.
5. **Cắt trên chuyển động + cân màu đồng nhất + `xfade` có lý do.** Luôn gen clip 4–6 s (cảnh > 4 s thì gen 6 s) để cắt bỏ `0.15 s` đầu tĩnh, cân chung bộ lọc màu (`grades`) rồi nối `xfade` hợp ngành (`smoothleft` cho Thời trang, `fadewhite`/`dissolve` sáng sạch cho Nha khoa, `dissolve` chậm `0.34 s` cho Spa). Cảnh 7 (CTA) dùng ảnh chân dung keyframe + đẩy zoom Ken Burns mượt (`1.05 → 1.12`) để gương mặt sắc nét suốt ~2 giây giữ hình.
6. **An toàn font tiếng Việt & vùng hiển thị 9:16.**
   - Dùng font `fonts/BeVietnamPro-ExtraBold.ttf` (kèm sẵn giấy phép OFL) cho tiêu đề & phụ đề, và **`Cambria` / `Times New Roman`** cho chữ serif nghiêng. **Cấm dùng `Georgia` nghiêng trên Windows** vì thiếu glyph `ầ, ấ, ố` gây nhảy cách chữ.
   - Giữ toàn bộ chữ trong vùng an toàn 9:16 theo `safe-zone-chu-9x16` (chừa lề phải tránh cột nút tương tác, phụ đề rộng ≤ 800–840 px). Với cảnh cận mặt/nụ cười (Nha khoa, Beauty), hạ `offerTop` / `ctaTop` xuống vùng cổ-ngực và đẩy phụ đề cảnh CTA lên `y = 194 px` để không che miệng cười.
7. **Không cứng hóa API key trong code hay commit.** Đọc `MUSE_API_BASE` và `MUSE_API_KEY` từ biến môi trường; kiểm tra `GET /health/ready` và `GET /v1/usage` trước khi chạy batch để đặt đúng số worker theo `available_slots` (thường 4 luồng ảnh, 2 luồng video).

## Quy trình 7 bước

| Bước | Việc | File |
|---|---|---|
| 1 | Kiểm tra Muse API (`/health/ready`, `/v1/usage`) và số dư VieNeu TTS | `scripts/muse_client.py` |
| 2 | Viết kịch bản 5 nhịp (Hook → Giải pháp → Bằng chứng → Ưu đãi → CTA) & lập `project.json` từ mẫu | `references/mau-kich-ban.md`, `templates/project.example.json` |
| 3 | Chạy gen ảnh gốc → bộ keyframe I2I → ghép contact sheet tự xem duyệt đồng nhất mặt/phòng | `scripts/gen_assets.py --stage anchor`, `--stage keyframes` |
| 4 | Gen clip chuyển động I2V (9:16, 4–6 s) song song đúng số slot video của server | `scripts/gen_assets.py --stage videos` |
| 5 | Thu giọng VieNeu một mạch → cắt gọn khoảng lặng, xuất `timings.json`, trộn BGM (`sidechaincompress`) + SFX nhẹ, chuẩn hóa `-15 LUFS` / `-1.0 dBTP` | `scripts/prep_audio.py`, `references/quy-trinh.md` |
| 6 | Cân màu & nối clip nền mượt (`_work/base_seamless.mp4`), render preview 4 mốc borderless kiểm tra trước, rồi render hoàn chỉnh 1080×1920@30fps | `scripts/build_base.py`, `scripts/render_overlay.mjs`, `templates/overlay_borderless.html` |
| 7 | Chạy `qa_sheet.py` kiểm tra bảng 8 khung + `ffprobe`/`ebur128`, dọn `_work/`, đóng gói folder + `.zip` | `scripts/qa_sheet.py`, `references/quy-trinh.md` |

## Lệnh nhanh

```bash
export MUSE_API_BASE="http://localhost:8080/v1"
export MUSE_API_KEY="mk_live_..."

# 1. Kiểm kết nối và slot server
python3 scripts/muse_client.py

# 2. Sinh ảnh gốc + keyframe khóa nhân vật (mở xem duyệt rồi mới chạy videos)
python3 scripts/gen_assets.py path/to/project.json --stage anchor
python3 scripts/gen_assets.py path/to/project.json --stage keyframes --workers 4
python3 scripts/gen_assets.py path/to/project.json --stage videos --workers 2

# 3. Xử lý giọng đọc + trộn nhạc nền + tính mốc cảnh timings.json
python3 scripts/prep_audio.py path/to/project.json

# 4. Nối video nền liền mạch + xem trước 4 khung borderless + xuất MP4 cuối
python3 scripts/build_base.py path/to/project.json
node scripts/render_overlay.mjs preview path/to/project.json
node scripts/render_overlay.mjs render  path/to/project.json out/final.mp4

# 5. Kiểm khung 8 cảnh + đo âm lượng ebur128
python3 scripts/qa_sheet.py out/final.mp4 path/to/timings.json
```

## Tài sản & phụ thuộc

- `fonts/BeVietnamPro-ExtraBold.ttf` + `fonts/OFL-BeVietnamPro.txt`: font tiếng Việt có sẵn trong skill, chạy offline 100%.
- `templates/overlay_borderless.html` + `templates/project.example.json`: template đồ họa borderless và file cấu hình mẫu.
- Công cụ cần có trên máy: `ffmpeg` / `ffprobe`, `python3` (3.10+), `node` (22+ có `WebSocket` sẵn), và Google Chrome / Edge / Chromium (`scripts/render_overlay.mjs` gọi trực tiếp Chrome DevTools Protocol, **không cần cài `playwright`**).

## Không làm

- Không đóng khung card trắng / pill mờ bo tròn quanh chữ, phụ đề, ưu đãi hay CTA (trừ khi người dùng yêu cầu riêng dạng card).
- Không gửi ảnh mặc đồ cũ thẳng vào `/v1/videos/generations` kèm prompt đổi bộ đồ mới.
- Không commit `MUSE_API_KEY`, file `_work/` tạm hay video thành phẩm nặng vào repo.
- Không báo đã nghe thử âm thanh nếu mới chỉ đo bằng `ffprobe`/`ebur128` — luôn ghi rõ đã đo thông số kỹ thuật và nhắc người dùng xem/nghe qua một lượt trước khi đăng.
