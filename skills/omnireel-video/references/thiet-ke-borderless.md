# Hệ thống thiết kế Borderless Editorial (Chống AI Card Slop)

## Nguyên tắc cốt lõi

Video quảng cáo dọc cao cấp (kiểu editorial thời trang, nha khoa thẩm mỹ, spa trị liệu) để **hình ảnh và con người thở trọn khung hình**. Lỗi phổ biến nhất làm video AI trông rẻ và "slop" là bọc mọi dòng chữ trong hộp trắng bo tròn, thẻ kính mờ (`backdrop-filter`), viền dày hoặc thanh pill đen đè lên phụ đề.

### Cấm làm (Card Slop)
- Không tạo hộp chữ nhật/pill có nền mờ đục quanh tiêu đề Hook, thanh tiến trình, nhãn sản phẩm hay phụ đề.
- Không bọc phần Ưu đãi (Scene 6) hay CTA (Scene 7) trong thẻ modal trắng bo góc lớn che kín giữa màn hình.
- Không dùng viền dày (`2–3 px solid`) đóng khung mọi thành phần.
- Không đặt dấu `?` hoặc số đếm trong hình tròn đặc kiểu template kéo thả.

### Cách làm chuẩn (Borderless Editorial — mặc định trong `templates/overlay_borderless.html`)
- **Nền chuyển sắc không viền (`linear-gradient`):** Dùng dải tối mềm mại tan dần vào ảnh ở mép trên (`0..440 px`) và mép dưới (`960..1920 px`), pha màu theo tông tối của thương hiệu (nâu espresso cho thời trang, xanh navy cho nha khoa, xanh rêu đậm cho spa). Trên Scene 6/7 dùng dải mây mờ chạy suốt chiều ngang (`left: 0; width: 1080px; bottom: 0` cho CTA — không bao giờ để lộ mép cắt ngang!).
- **Bóng chữ đa lớp để đọc rõ trên mọi nền sáng/tối:** Phụ đề và tiêu đề trắng tinh (`#FFFFFF`) kết hợp 3 lớp `text-shadow` mềm (lớp gần sắc nét `0 2px 4px rgba(0,0,0,0.92)` + lớp lan `0 4px 18px` + lớp tỏa `0 8px 34px`). Từ khóa nổi bật bằng màu điểm nhấn sáng (`--accent-bright`) + phồng nhẹ `scale(1.055)` + đệm ngang `margin: 0 4px` để không chạm chữ bên cạnh.
- **Đường kẻ mảnh (`1.5–2.5 px`) thay cho khung hộp:**
  - Tiến trình trên cùng: chữ nhỏ tracked `MÂY STUDIO · Ngày 1/5` + dãy đoạn kẻ mảnh `3 px` phía dưới.
  - Nhãn sản phẩm / bước: `Sơ mi lụa` (serif nghiêng) + gạch đứng `1.5 px` + `S – XXL` in hoa thưa chữ (`letter-spacing: 2.2px`).
  - Ưu đãi (Scene 6): hai đường kẻ mảnh `1.5 px` mờ dần hai đầu kẹp trên/dưới cụm chữ lớn (`56 px`).
  - CTA (Scene 7): tên thương hiệu serif lớn (`74 px`) + gạch ngang ngắn `92×2 px` + khẩu hiệu + dòng hành động `Nhắn tin tư vấn size →` với gạch chân chạy động và mũi tên nhún nhẹ.

## Vùng an toàn 9:16 (1080×1920 — TikTok / Reels / Shorts)

| Vùng | Tọa độ Y | Quy tắc |
|---|---|---|
| Thanh trạng thái & tìm kiếm app | `0 – 170 px` | Để trống hoàn toàn |
| Dải tiêu đề / tiến trình trên | `186 – 270 px` | Nằm trọn trong khoảng trống trên đỉnh đầu nhân vật |
| Vùng gương mặt & hành động chính | `280 – 980 px` | Giữ sạch tuyệt đối, không bao giờ đặt chữ đè mặt/nụ cười |
| Nhãn bước / sản phẩm | `1040 – 1120 px` | Nổi ngay phía trên phụ đề, 1 mắt nhìn gọn |
| Phụ đề động (Captions) | `1165 – 1295 px` | Chừa lề trái/phải ≥ `108 px` tránh cột nút tương tác bên phải |
| Thanh tiến độ mảnh | `1326 px` | Đường mảnh `2.5 px`, mờ đi khi sang CTA |
| Vùng mô tả & nút app | `1380 – 1920 px` | Chỉ để hình nền & chuyển sắc tối mềm (riêng cảnh cận mặt có thể hạ CTA xuống tối đa ~`1450 px`) |

### Điều chỉnh cho cảnh cận mặt / khoe nụ cười (Nha khoa, Beauty)
Trong `project.json` phần `overlay.layout`:
- Cảnh toàn thân (Thời trang): `stepTagTop: 1052`, `captionTop: 1165`, `offerTop: 880`, `ctaTop: 1045`, `railTop: 1326`.
- Cảnh cận mặt/nụ cười (Nha khoa): `stepTagTop: 1115`, `captionTop: 1225`, `offerTop: 1085`, `offerCaptionTop: 1355`, `ctaTop: 1150`, `railTop: 1465`.
- Phụ đề cảnh 7 (CTA) tự động đưa lên `top: 194 px` trên đỉnh đầu rồi tắt sạch trước 1.75 s giữ logo cuối → gương mặt và nụ cười luôn lộ trọn vẹn 100%.

## Quy định font tiếng Việt

- **Tiêu đề, số đếm lớn, phụ đề:** `BeVietnamPro-ExtraBold.ttf` (đã đóng gói sẵn tại `fonts/`).
- **Chữ serif thương hiệu & nhãn nghiêng:** Dùng `'Cambria', 'Times New Roman', serif` (đủ 100% tổ hợp dấu tiếng Việt trên Windows/macOS).
- **Tránh `Georgia` nghiêng:** Trên Windows, `Georgia Italic` thiếu một số ký tự dấu kép (`ầ, ấ, ố`), trình duyệt tự chuyển sang font dự phòng làm đứt nét và tạo khoảng trắng lạ giữa từ (ví dụ `Đầ m`, `Bấ m`).
- Với ngành hiện đại/y khoa không cần nét cổ điển (như Nha khoa), dùng luôn `'BeVietnamPro'` không nghiêng (`--tag-style: normal`).
