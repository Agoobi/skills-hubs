# Nhận diện, chữ, bố cục

Bố cục và nhịp theo video mẫu; **màu, chữ, logo theo kênh**. Mặc định là nhận diện của https://aiagentvn.com, lấy từ file CSS của trang (`assets/ds/ds.css`) ngày 17/10/2026.

## Bảng màu mặc định (aiagentvn.com)

| Biến | Khoá `brand` | Giá trị | Nguồn trên trang | Dùng cho |
|---|---|---|---|---|
| `--accent` | `accent` | `#465fff` | `--brand-500`, `theme-color` | màu nhấn chính, viền, icon tròn, quầng sáng |
| `--accent-light` | `accent_light` | `#9cb9ff` | `--brand-300` | đầu chuyển màu của chữ lớn, viền ô đang sáng |
| `--accent-2` | `accent_2` | `#3641f5` | `--brand-600` | cuối chuyển màu bong bóng chat |
| `--accent-deep` | `accent_deep` | `#161950` | `--brand-950` | đỉnh nền tối |
| `--deep-2` | `deep_2` | `#0d1033` | (pha từ brand-950 và gray-950) | giữa nền |
| `--ink` | `ink` | `#070912` | gần `--gray-950` | đáy nền |
| `--warm` | `warm` | `#f79009` | `--warning-500` | quầng sáng cam, chữ nhấn cam |
| `--warm-strong` | `warm_strong` | `#dc6803` | warning-600 | **nền** có chữ trắng: nhãn, viên thuốc cam, nút CTA (tương phản ~3,5:1; cam sáng chỉ đạt 2,35:1) |
| `--good` | `good` | `#12b76a` | `--success-500` | tick xanh |
| `--bad` | `bad` | `#f04438` | `--error-500` | gạch chéo |

Kênh khác: đổi các khoá trong `channels.<kênh>.brand` của `settings.json`. Lấy màu từ CSS/`theme-color` của trang chính thức, không đoán. Sau khi đổi màu, `check` phải qua phần tương phản.

## Chữ

- Font **Lexend** (font của aiagentvn.com, giấy phép OFL), ba file woff2 trong `assets/fonts/` (tiếng Việt, latin-ext, latin), `compose.py` tự khai `@font-face`. Không gọi Google Fonts lúc render.
- Chữ lớn in hoa đậm 900, có chuyển màu và quầng sáng. Kiểu chữ chuyển màu (`background-clip: text`) chỉ tô trong khung phần tử, nên `.title` có đệm trên 0,28em cho dấu của chữ hoa (Ế, Ỗ, Ẫ) và đệm dưới 0,14em cho dấu nặng. Đừng bỏ phần đệm này: thiếu nó thì dấu bị cắt mất nửa.
- Cỡ chữ lớn tự co theo dòng dài nhất (`fit_size`, tối đa 132px trong thẻ, 170px dòng nhấn của hook). Tiêu đề nên dưới 14 ký tự mỗi dòng; dài hơn thì xuống dòng bằng `|`.
- Phụ đề: Lexend 600, 46px, nền viên thuốc tối 80%, tối đa 940px, chữ thường như lời nói (thêm `--sentence-case` ở lệnh `captions` nếu muốn viết hoa đầu cụm).

## Bố cục khung 1080×1920

| Vùng | y (px) | Nội dung |
|---|---|---|
| trên cùng | 0–130 | để trống (giao diện app che) |
| đầu thẻ | 136–~420 | dòng nhỏ + chữ lớn |
| viên thuốc / thẻ tên / thẻ chia sẻ | 150–420 | lớp phủ trên b-roll |
| thân thẻ | ~430–1260 | widget |
| phụ đề | 1300–1400 | mọi cảnh |
| dưới | 1420–1920 | để trống (tên kênh, caption, nút của app che); watermark góc dưới phải |
| phải | x > 960 | tránh đặt chữ quan trọng (cột nút thích/bình luận) |

## Logo và ảnh

- Logo kênh: `brand.logo` (mặc định `assets/brand/aiagentvn/apple-touch-icon.png`, tải từ aiagentvn.com). Trong khung tròn logo hiện trọn (không cắt), ảnh người (`brand.avatar`) thì phủ kín.
- Logo nền tảng trong khung chat: `assets/platforms/*.svg`, lấy từ thư mục `assets/brands/` của aiagentvn.com.
- Icon: Lucide (ISC) trong `assets/icons/`.
- Không tự vẽ logo của thương hiệu khác. Cần logo mới thì tải bản chính thức, mở ra xem, ghi nguồn vào `assets/ledger.json`.
