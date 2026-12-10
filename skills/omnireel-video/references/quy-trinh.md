# Quy trình kỹ thuật chi tiết — OmniReel 9:16 liền mạch

## 1. Kết nối Muse AI Gateway

Đọc cấu hình từ biến môi trường (`MUSE_API_BASE`, `MUSE_API_KEY`), kiểm tra trước khi chạy batch:

```bash
python3 scripts/muse_client.py
```

Các endpoint chính của Muse AI Gateway (`/openapi.json`):
- `GET /health/ready`: kiểm tra `available_slots` (`image`, `video`) để chọn đúng `--workers` (thường `4` cho ảnh, `2` cho video).
- `GET /v1/usage`: kiểm tra `scopes` (`images`, `videos`, `files`) và `max_concurrent_jobs`.
- `POST /v1/images/generations`: đồng bộ mặc định (`200`), tự chuyển sang poll `GET /v1/jobs/{id}` nếu trả `202`. Hỗ trợ `reference_image` bằng `file_id`, URL hoặc data URI. Ảnh trả về thường là `image/webp` — `muse_client.py` tự chuyển sang `.png` chuẩn qua `ffmpeg`.
- `POST /v1/videos/generations`: bất đồng bộ (`202`), nhận `aspect_ratio: "9:16"`, `duration: 3..10`, `reference_image: "file_..."`.
- `GET /v1/files/{id}/content`: tải ảnh/video về đĩa.

### Chiến lược khóa nhân vật & bối cảnh 2 bước

1. **Master Anchor (`00_anchor.png`):** Mô tả rõ tuổi, kiểu tóc, dáng người, bối cảnh kiến trúc cụ thể (tủ trắng bên trái, cửa sổ vòm bên phải, hướng nắng, sàn gỗ…), khung máy cố định (`centered static full-length framing, no text`).
2. **Keyframe từng cảnh (`kf_<id>.png`):** Truyền `reference_image = anchor.file_id` cùng `lock_prefix` lặp lại y nguyên mô tả người + phòng + ánh sáng, **chỉ thay đổi bộ đồ / đạo cụ / tư thế**.
3. **Duyệt bảng ảnh trước khi gen video:** Ghép các `kf_*.png` thành lưới `4x2` để kiểm tra. Nếu có khung sai tay/mặt, xóa đúng file đó + khóa tương ứng trong `raw-clips/manifest.json` rồi chạy lại `--stage keyframes`.
4. **Video từng cảnh (`clip_<id>.mp4`):** Truyền `reference_image = kf_<id>.file_id`. Prompt video bắt đầu bằng `"Animate this exact photo smoothly: ..."` và luôn kèm `"static locked tripod camera, no text"` (hoặc `"slow subtle camera push-in, no text"` cho cảnh spa/nha khoa).
   - Cảnh dưới 3.5 s → gen `duration: 5` (hoặc `4` cho đoạn tách đôi 1.5 s).
   - Cảnh từ 4.0 s trở lên → gen `duration: 6` để đủ dư đầu đuôi cho `xfade` mà không phải kéo giãn tốc độ.

## 2. Giọng đọc một mạch & trộn âm thanh (`scripts/prep_audio.py`)

1. Viết toàn bộ 7 câu lời đọc vào 1 file text, mỗi cảnh cách nhau 1 dấu xuống dòng `\n` (VieNeu V4 sẽ tạo khoảng nghỉ đều khoảng `0.55–0.60 s` giữa các câu).
2. Thu 1 lần duy nhất bằng VieNeu:
   - Thời trang: giọng nữ tươi tự nhiên (vd. `Duyên Hà My`, `speed: 1.05`).
   - Nha khoa / Y tế: giọng nam hoặc nữ rõ ràng, uy tín (vd. `Ngọc Tuấn`, `speed: 1.05–1.08`).
   - Spa / Làm đẹp: giọng nữ ấm dịu (vd. `Nhã Uyên` hoặc `Lan Phương`, `speed: 1.03–1.05`).
3. Chạy `prep_audio.py`:
   - Dò tự động các khoảng lặng lớn (`>= 0.44 s`) để tách đúng 7 đoạn nói.
   - Chỉnh tốc độ nhẹ (`atempo`, giữ nguyên cao độ) và rút khoảng nghỉ giữa cảnh về `0.20–0.24 s`, thêm `cta_hold: 1.75 s` ở cuối.
   - Sinh `timings.json` chứa mốc `start`, `end`, `speech_start`, `speech_end` từng cảnh.
   - Trộn nhạc nền lặp mượt, vào từ ô nhịp đã lên nhạc (`bgm_start: 6..12 s`, bỏ intro tĩnh), nén tự động dưới giọng (`sidechaincompress=threshold=0.04:ratio=3.5`), chèn SFX nhẹ sau điểm cắt 1 khung (`+0.03 s`), chuẩn hóa `loudnorm=I=-15:TP=-1.0:LRA=8`.

## 3. Nối nền đồng màu & chuyển cảnh (`scripts/build_base.py`)

- Chuẩn hóa mọi clip về đúng `1080×1920`, `30 fps`, `yuv420p`, `setsar=1`.
- Cắt bỏ `0.15 s` đầu clip (khi đủ handle) để cảnh mở ra ngay giữa chuyển động (**cut-on-action**).
- Cân màu chung giữa các cảnh (`grades.hook` hơi dịu/lạnh nhẹ ở Hook, `grades.main` ấm sáng ở Giải pháp → CTA để người xem cảm nhận rõ bước ngoặt).
- Cảnh 7 (CTA): dùng keyframe chân dung phóng 2x (`2160×3840`) rồi đẩy zoom mượt (`zoompan`, `1.05 → 1.12`, tâm `focus_y: 0.34–0.38`) — sắc nét tuyệt đối, không bị AI nháy mặt khi giữ logo 2 giây.
- Mở rộng độ dài mỗi clip thêm nửa thời lượng chuyển cảnh ở 2 đầu rồi nối chuỗi `xfade`:
  - Thời trang: `smoothleft` (`0.20–0.22 s`), `dissolve` (`0.16 s`) cho cặp đổi váy nhanh.
  - Nha khoa: `fadewhite` (`0.24–0.26 s`) ở cú lật sáng vào phòng khám và cú bật 3 tông, `dissolve` (`0.22 s`) giữa các bước.
  - Spa: `dissolve` chậm (`0.32–0.34 s`) xuyên suốt tạo cảm giác thư thái liền mạch.

## 4. Phủ đồ họa Borderless & kiểm định chất lượng

1. Luôn chạy `node scripts/render_overlay.mjs preview <project.json>` trước để kiểm tra 4 mốc đại diện (Hook, Proof, Offer, CTA) — mất ~5 giây.
2. Duyệt xong mới chạy `node scripts/render_overlay.mjs render <project.json> <out.mp4>` (xuất trực tiếp PNG trong suốt qua Chrome CDP pipe vào FFmpeg, H.264 High CRF 17 + `-movflags +faststart`).
3. Chạy `python3 scripts/qa_sheet.py <out.mp4> <timings.json>` rồi **mở ảnh bảng 8 khung tự xem**:
   - Đủ dấu tiếng Việt, không lỗi khoảng trắng glyph.
   - Không có khung/viền card che chủ thể, không che mặt hay nụ cười.
   - Âm lượng `I` trong khoảng `-16` đến `-14 LUFS`, `TruePeak <= -1.0 dBTP`.

## 5. Đóng gói giao khách

Dọn toàn bộ thư mục `_work/` và file tạm trước khi nén. Cấu trúc folder giao gọn gàng:

```text
omnireel-package/
├── 01-<ten-video>.mp4          # Video thành phẩm nằm ngay thư mục gốc
├── 02-<ten-video>.mp4
├── 03-<ten-video>.mp4
├── KICH-BAN-CHI-TIET.md        # Kịch bản + prompt + nguồn giọng/nhạc
├── 01-<ten-video>/
│   ├── project.json
│   ├── timings.json
│   ├── raw-clips/              # 00_anchor.png, kf_*.png, clip_*.mp4
│   └── audio/                  # voice_raw.mp3, voice_clean.wav, bgm, mix_final.m4a
└── ...
```

Nén thêm `omnireel-package.zip` chế độ `ZIP_STORED` (vì MP4/PNG/MP3 đã nén sẵn nên đóng gói tức thì vài giây).
