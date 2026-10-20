# settings.json

Nằm cạnh `SKILL.md`, bị `.gitignore`. Copy từ `settings.example.json`. Không ghi key vào file này.

## `asr` (chép lời, faster-whisper)

| Khoá | Ý nghĩa |
|---|---|
| `python` | Đường dẫn python của venv có faster-whisper. Để trống thì dùng `.venv-asr/` trong thư mục skill (tạo bằng `setup-asr`). |
| `model` | `large-v3-turbo` (mặc định, tốt nhất cho tiếng Việt trong các model chạy nổi bằng CPU, ~1,6 GB, khoảng 1 phút cho 1 phút tiếng). `small` nếu máy yếu. |
| `device` / `compute_type` | `cpu` / `int8`. Có GPU NVIDIA và đã cài CUDA thì `cuda` / `float16`. |
| `language` | `vi`. Luôn khai báo ngôn ngữ, đừng để whisper tự đoán. |

`setup-asr` cần Python của python.org 3.10–3.13 (`--python C:/…/Python313/python.exe`). Python của MSYS/Ruby trong Git Bash không cài được faster-whisper.

## `vieneu` (giọng vá)

| Khoá | Ý nghĩa |
|---|---|
| `mcp_url` | `https://api.vieneu.io/mcp` |
| `keys_file` | File `.env` chứa key (`VIENEU=…`). Biến môi trường cùng tên được ưu tiên hơn. |
| `key_names` | Thứ tự key thử: `["VIENEU", "VIENEU2"]`. Script dùng key đầu tiên còn đủ token. |
| `voice` | Giọng mặc định (id đúng như `voice list` in ra, có dấu). Kênh có `voice` riêng thì dùng của kênh. |
| `speed` | 1.0 là tự nhiên. |

## `vps` (render)

| Khoá | Ý nghĩa |
|---|---|
| `host` | `root@103.78.1.33` (SSH key đã cài, `BatchMode`). |
| `dir` | Thư mục gốc chứa dự án trên VPS; mỗi dự án ở `<dir>/<kênh>/<slug>`. |
| `hyperframes` | Gói chạy bằng `npx -y`, ghim phiên bản để render giống nhau (`hyperframes@0.8.163`, bản VPS đã có sẵn trong cache). |
| `min_free_gb` | `vps push` dừng nếu ổ VPS trống ít hơn số này. |

Chỉ đẩy phần cần để render (`index.html`, `assets/`, `media/`, `audio/`), không đẩy footage gốc.

## `channels.<alias>`

| Khoá | Ý nghĩa |
|---|---|
| `label`, `handle` | Tên kênh. |
| `platforms` | `facebook-reels`, `tiktok`, `youtube-shorts`, `instagram-reels`: số khối trong `metadata.json`. |
| `speaker`, `persona`, `audience` | Ai nói, xưng hô ra sao, nói với ai. Dùng khi viết chữ trên hình, câu vá, caption. |
| `voice` | Giọng VieNeu riêng của kênh (ưu tiên giọng nhân bản của người nói). |
| `brand` | Màu, logo, avatar, watermark, tagline, chip. Xem `nhan-dien.md`. Đường dẫn file tính từ thư mục skill hoặc tuyệt đối. |
| `cta` | `kicker`, `title`, `offers: [{label, value}]` (`*chữ*` để tô cam), `button`, `url` cho thẻ kết. |
| `share_prompt` | `question`, `line` mặc định của thẻ mời chia sẻ. |
| `glossary` | Bảng sửa chữ whisper hay nghe sai cho mọi video của kênh, `{"cụm nghe sai": "cụm đúng"}`. |
| `avoid` | Từ không được dùng trên hình và trong caption. |
