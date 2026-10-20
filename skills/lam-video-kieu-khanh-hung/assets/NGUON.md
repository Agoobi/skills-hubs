# Nguồn tài sản đi kèm skill

| Thư mục | Là gì | Nguồn | Giấy phép |
|---|---|---|---|
| `fonts/` | Lexend (biến thiên 100–900), bộ tiếng Việt, latin-ext, latin | Google Fonts (`fonts.gstatic.com/s/lexend/v26`), tải 17/10/2026 | SIL OFL 1.1 (`fonts/OFL.txt`) |
| `icons/` | 63 icon Lucide | `lucide-static@0.460.0` qua unpkg, tải 17/10/2026 | ISC (`icons/LICENSE`) |
| `sfx/` | 11 tiếng giao diện đã chọn theo vai trò | Kenney: Interface Sounds, UI Audio, Impact Sounds (bản chọn sẵn trên VPS `/root/video/sfx/`) | CC0 (`sfx/LICENSE-kenney.txt`) |
| `brand/aiagentvn/` | Logo AI Agent VN (apple-touch-icon 180×180, favicon 32×32) | https://aiagentvn.com/wp-content/themes/aiagentvn-theme/assets/root-static/ | Thương hiệu của AI Agent VN, chỉ dùng cho kênh của chính chủ |
| `platforms/` | Logo Facebook, Messenger, Zalo, TikTok, YouTube, Instagram, Gmail, Google Sheets, n8n, Claude, OpenAI, Shopee | Thư mục `assets/brands/` của aiagentvn.com | Thương hiệu của từng hãng; chỉ dùng để chỉ đúng nền tảng đó, không sửa màu hay hình |

`blocks.css` là mã của skill (MIT). GSAP không đi kèm: `compose.py` tải `gsap@3.14.2` từ jsDelivr vào `.cache/` lần đầu rồi chép vào từng dự án.
