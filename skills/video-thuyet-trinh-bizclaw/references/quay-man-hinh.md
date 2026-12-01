# Quay màn hình

Quay bằng Playwright qua `scripts/rec/lib.mjs`: 1920×1080, con trỏ giả có vòng sáng khi bấm, di chuột cong như tay người, gõ có nhịp. Không quay tay, không dựng giả màn hình.

## Trước khi quay

1. `python -I scripts/bizclaw.py reset` — dữ liệu về đúng bản seed (lần quay trước đã đổi dữ liệu).
2. `python -I scripts/bizclaw.py login` — lưu phiên đăng nhập vào `tmp/state.json`.
3. Dò từng trang bằng `node scripts/rec/probe.mjs <đường dẫn> [hành động…]` (Git Bash: thêm `MSYS_NO_PATHCONV=1`). Ghi lại đúng chữ trên nút, tab, ô nhập để script chọn theo chữ.
4. Bấm thử đủ luồng một lần bằng probe. Xong thì `reset` lại trước khi quay thật.

## Viết script quay

Copy `references/vi-du/workflow-cong-no.quay.mjs` vào `tmp/<ten-video>/quay.mjs`, sửa phần thân. Các lệnh của `s`:

| Lệnh | Làm gì |
|---|---|
| `s.begin("/dashboard")` | Mở trang, bắt đầu ghi |
| `s.nav("Kế toán")` | Bấm mục trên thanh bên theo chữ |
| `s.click(locator, { after })` | Rê chuột tới rồi bấm, chờ `after` ms |
| `s.hover(locator, { pause })` | Rê chuột tới, dừng cho người xem đọc |
| `s.type("…")` | Gõ từng chữ |
| `s.scroll(dy, { at: [x, y] })` | Cuộn tại điểm (cuộn trong khung bên phải: `at: [1580, 640]`) |
| `s.mark("ten")` | Ghi mốc thời gian vào `raw.markers.json` |

Mỗi đoạn sẽ thành một nhịp trong video thì đặt `s.mark` ở đầu đoạn. Hover dừng 1,2–2,2 giây ở chỗ lời sẽ nói tới; đoạn thừa sẽ cắt hoặc tua khi dựng.

Chạy: `node tmp/<ten-video>/quay.mjs` (6 phút quay ≈ 6 phút chạy). Ra `tmp/<ten-video>/rec/raw.mp4` và `raw.markers.json`. Dòng `WARN hover miss` nghĩa là không thấy chữ đó: xem khung ở mốc gần nhất, sửa rồi quay lại cả bài (sau `reset`).

## Bẫy đã gặp

- **Số liệu trên khung bên phải không tự làm mới.** Duyệt 3 lượt liền trong một khung mở, thanh "Thử nghiệm" vẫn ghi 1/3 dù server đã đếm đủ. Đóng khung, `page.reload()`, mở lại rồi mới quay phần kết quả.
- **Trang vừa chuyển còn đang tải** (khung xám). Sau `s.nav` chờ một chữ chắc chắn có của trang mới: `await page.getByText(/…/).first().waitFor()`.
- **Đăng nhập báo "Có lỗi xảy ra"**: DB chưa migrate theo source mới. `bizclaw.py reset` migrate lại.
- **Không nhập key, mật khẩu, số tài khoản thật** vào web khi quay. Chỉ dùng dữ liệu seed.

## Xem lại bản quay

Sau `video.py analyze`, mở từng `analysis/sheet-*.jpg`. Lấy khung nét bằng `video.py frame <ten> <giây>` để đọc chữ và đo vùng `rect` (phần trăm khung 1920×1080). Ghép nhiều khung thu nhỏ vào một ảnh bằng ffmpeg `hstack/vstack` để đỡ tốn lượt xem.
