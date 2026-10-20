# Kiểm tra trước khi giao (Cổng 7)

Chạy hết, báo từng mục đạt/chưa đạt kèm số đo. Mục nào chưa đạt thì sửa rồi kiểm lại; tối đa 3 vòng, còn lỗi thì nêu rõ cho người dùng.

## Sau `cut`

- [ ] `cut` không in cảnh báo lệch độ dài; `cut_map.json` có đủ đoạn như EDL.
- [ ] `sheet --cut --n 12`: không có khung đen ngoài đoạn VieNeu, không lộ dữ liệu riêng tư.
- [ ] Đọc `words_cut.json` từ đầu tới cuối như đọc kịch bản: câu nào cụt, mất chữ đầu/cuối thì nới `pad_in`/`pad_out` của đoạn đó.

## Sau `compose`

- [ ] Tỷ lệ view gần mục tiêu (thẻ 50–60%, b-roll 25–35%, mặt người 10–20%); không cảnh nào trên 9s.
- [ ] `lint` 0 lỗi; `check` trên VPS: runtime 0, bố cục 0, tương phản đạt hết.
- [ ] Ảnh chụp giữa mỗi cảnh đã xem: dấu tiếng Việt đủ, không chữ tràn, phụ đề không che đồ hoạ, khối nào cũng hiện, logo không méo.

## Sau render

```bash
python -I scripts/footage.py vps run --project <dự án> -- "npx hyperframes render --output output/<tên>.mp4"
python -I scripts/footage.py vps pull --project <dự án> output/<tên>.mp4
python -I scripts/footage.py loudness <dự án>/output/<tên>.mp4 --out <dự án>/output/<tên>-final.mp4 --target -14
python -I scripts/footage.py verify --project <dự án> --video output/<tên>-final.mp4
```

Render trên VPS (3 nhân, không GPU) chạy khoảng 12 lần thời lượng video: đo ngày 17/10/2026, 36 giây video mất 7,5 phút, nên video 60 giây mất khoảng 12–15 phút. HyperFrames lùi về chế độ chụp màn hình vì bố cục nhiều quầng sáng và làm mờ trên GPU giả lập; đó là bình thường. Lệnh ssh phải sống suốt lúc render (thoát ssh là render bị huỷ), nên chạy nó ở chế độ nền của công cụ shell trên máy này rồi chờ báo xong.

- [ ] `ffprobe`: 1080×1920, 30 hình/giây, độ dài bằng `data-duration` (in trong `compose`).
- [ ] Độ to −14 LUFS (±1), đỉnh ≤ −1 dBTP.
- [ ] `verify`: `word_match` ≥ 0,85 (whisper nghe lại bản cuối so với lời bản cắt). Thấp hơn thì xem `diff_sample`: chữ mất ở mối nối nào, nhạc/SFX có đè lời không.
- [ ] Mở các tấm `work/verify/cut_*.png` (4 khung quanh mỗi mối nối): không giật hình lạ, không khung đen, phụ đề không nhảy.
- [ ] Xem khung đầu (khung bìa trên Reels), khung giữa mỗi cảnh, khung cuối.

## Giao

- `output/<tên>-final.mp4`, thời lượng, kênh.
- `output/metadata.json` (`metadata init`, điền theo `metadata.md`, `metadata check` sạch).
- Bảng: đoạn đã bỏ khỏi footage, chữ đã sửa, câu VieNeu (nếu có, ghi rõ là giọng máy), nhạc và giấy phép.
- Nhắc người dùng xem lại và tự đăng. Skill không đăng video.
