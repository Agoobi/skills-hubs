---
name: crawl-meta-ads
description: Crawl quảng cáo đối thủ từ Thư viện quảng cáo Meta.
version: 0.1.2
author: Agoobi
license: MIT
required_environment_variables:
  - name: TRAM_CRAWL_KEY
    prompt: Key Crawl API TramAgent (tc_...)
    help: Tạo ở https://tramagent.com/crawl/keys. Người vận hành ghi vào ~/.hermes/.env, không dán vào chat.
metadata:
  hermes:
    category: coquifly
    tags: [meta-ads, facebook-ads, ads-library, crawl, doi-thu, tramagent, vietnamese]
---

# crawl-meta-ads

Lấy quảng cáo từ **Thư viện quảng cáo Meta** (Facebook, Instagram, Messenger) qua Crawl API của TramAgent: nội dung,
tiêu đề, ảnh, video, link đích, nút kêu gọi, ngày bắt đầu, nền tảng, số bản (`copies`). Dữ liệu công khai, không cần
đăng nhập Facebook, không cần tài khoản quảng cáo.

Dùng khi người dùng muốn: "xem đối thủ đang chạy quảng cáo gì", "crawl ads ngành spa", "lấy quảng cáo của trang X",
"tìm mẫu quảng cáo / ý tưởng content", "quảng cáo nào chạy lâu nhất", "lời thoại video quảng cáo này", "xuất CSV quảng
cáo". Muốn **chạy** quảng cáo của chính mình thì dùng skill `chay-quang-cao-facebook`.
Muốn thông tin Trang, bài viết, bình luận, nhóm, video Facebook hoặc kết quả Google thì dùng `du-lieu-facebook-google`.

## Quy tắc sắt

1. **Key không ra chat.** Key `TRAM_CRAWL_KEY` (`tc_...`) nằm trong `~/.hermes/.env`, script tự đọc. Không in, không
   hỏi người dùng dán key vào chat. Thiếu key thì báo người vận hành thêm (mục "Cài key" bên dưới).
2. **Mỗi lượt có tính phí 150 ₫** (1 trang ≈ 30 quảng cáo ≈ 5 ₫/quảng cáo). Lỗi, xem trạng thái, đọc lại kết quả: 0 ₫.
   Mặc định chỉ lấy **1 trang**. Trước khi lấy nhiều (nhiều trang, job vài trăm quảng cáo trở lên) thì nói số tiền tối
   đa, chờ người dùng đồng ý. Script tự chặn khi vượt `CRAWL_CONFIRM_VND` (mặc định 5.100 ₫) nếu thiếu `--yes`;
   chỉ thêm `--yes` sau khi người dùng đồng ý trong cuộc trò chuyện này.
3. **Không gửi lại khi chưa chắc.** Script tự thử lại 429 / 5xx (không tính tiền). Mất kết nối hay hết giờ thì
   request có thể đã chạy và đã trừ tiền: chạy `history` xem trước, có kết quả thì đọc lại bằng `request <id>` (miễn phí).
4. **402 thì dừng.** `insufficient_balance`: báo người dùng nạp ở tramagent.com/nap-tien. `key_limit`: nâng mức chi của
   key ở tramagent.com/crawl/keys. Không thử lại.
5. **Không bịa số.** Thư viện **không có** tiền chi tiêu hay lượt hiển thị của quảng cáo thương mại ở Việt Nam (Meta chỉ
   công khai với quảng cáo chính trị / xã hội và quảng cáo chạy ở EU). Không suy đoán ngân sách đối thủ. Nhận định
   "đang được đẩy" chỉ dựa trên số bản (`copies`) và số ngày chạy, nói rõ là suy luận.
6. Chỉ đọc. Không xoá job (`DELETE`), không tạo key, không đổi mức chi.

## Lệnh

Chạy từ thư mục skill: `python3 -I scripts/meta_crawl.py <lệnh>` (chỉ cần Python 3). Mỗi lệnh lấy dữ liệu đều lưu
`.json` + `.csv` vào `~/.hermes/crawl-meta-ads/` và in bảng tóm tắt (trang, ngày chạy, số ngày, số bản, dạng, nút, nội
dung, link Thư viện).

| Lệnh | Làm gì | Giá |
|---|---|---|
| `balance` | Số dư ví và đơn giá. Chạy đầu tiên khi nghi hết tiền | 0 ₫ |
| `search "<từ khoá>" [--pages N]` | Tìm quảng cáo theo từ khoá. Mặc định `--country VN`, đang chạy, 1 trang | 150 ₫/trang |
| `pages "<tên trang>"` | Tìm trang theo tên, lấy `page_id` | 150 ₫ |
| `company --page-id <id>` (hoặc `--name "<tên>"`) | Quảng cáo của một trang | 150 ₫/trang |
| `ad <mã hoặc link> [--transcript]` | Chi tiết một quảng cáo | 150 ₫ |
| `transcript <mã hoặc link>` | Lời thoại video (phụ đề có sẵn hoặc AI ≤ 2 phút) | 150 ₫, không có lời thoại 0 ₫ |
| `job-create search --query "<từ khoá>" --max 500` | Chạy nền lấy nhiều (10–5.000), tự thử lại | ~150 ₫ mỗi 30 quảng cáo |
| `job-create company --page-id <id> --max 500` | Như trên, cho một trang | như trên |
| `job-wait <id>` | Chờ job tối đa ~170 giây, in tiến độ. In "chưa xong" thì chạy lại | 0 ₫ |
| `job-items <id> [--query "..."]` | Tải kết quả job về file, lọc theo nội dung / tên trang | 0 ₫ |
| `job <id>`, `jobs`, `job-cancel <id>` | Xem, liệt kê, dừng job (giữ phần đã lấy) | 0 ₫ |
| `history [--limit 10]`, `request <id>` | Nhật ký request; đọc lại kết quả đã trả tiền | 0 ₫ |
| `top <file.json> [--active]` | Xếp hạng quảng cáo trong file theo số bản rồi số ngày chạy | 0 ₫ |
| `download <file.json> [--limit 10]` | Tải ảnh / video về (link Facebook hết hạn sau vài ngày) | 0 ₫ |

Bộ lọc dùng chung cho `search`, `company`, `job-create`: `--country VN|US|ALL`, `--status ACTIVE|INACTIVE|ALL`,
`--media ALL|IMAGE|VIDEO|MEME|IMAGE_AND_MEME|NONE`, `--language VI`, `--sort impressions`, `--from YYYY-MM-DD`,
`--to YYYY-MM-DD`, `--exact` (đúng nguyên cụm từ).

## Cách làm

1. **Hỏi đủ một lượt** nếu thiếu: từ khoá hoặc tên trang đối thủ, quốc gia (mặc định VN), cần bao nhiêu quảng cáo,
   chỉ đang chạy hay cả đã dừng, chỉ video hay tất cả.
2. **Ít (≤ ~300 quảng cáo):** `search` hoặc `company` với `--pages` (tối đa 10). Muốn xem trước thì 1 trang.
3. **Nhiều:** `job-create` → báo số tiền tối đa script in ra → `job-wait <id>` (lặp tới khi xong) → `job-items <id>`.
   Một tài khoản tối đa 5 job chạy cùng lúc. Job giữ kết quả 60 ngày.
4. **Theo trang đối thủ:** `pages "<tên>"` lấy `page_id` rồi `company --page-id <id>` (chính xác hơn `--name`).
5. **Phân tích:** `top <file.json> --active`. Trả lời bằng bảng ngắn: trang, mẫu quảng cáo nổi bật, đã chạy bao lâu,
   bao nhiêu bản, nút kêu gọi, link Thư viện để người dùng tự mở. Gợi ý nhận xét: chạy lâu + nhiều bản thường là mẫu
   đang hiệu quả (suy luận); góc thông điệp, offer, CTA lặp lại giữa các trang. Video cần xem lời thoại thì
   `transcript <mã>` cho vài quảng cáo đứng đầu, không chạy cho cả danh sách khi chưa hỏi.
6. **Gửi file:** đường dẫn `.csv` trong output; người dùng cần ảnh / video thì `download` rồi gửi file.
7. **Từ khoá ngắn trước.** Từ khoá nhiều chữ hay ra 0 quảng cáo mà **vẫn tính 150 ₫** (đã gặp: "spa trị mụn" ra 0,
   "spa" ra khoảng 36.000). Bắt đầu bằng 1–2 chữ chính (tên ngành, tên sản phẩm), rồi lọc nội dung trong file kết quả
   hoặc bằng `job-items <id> --query "trị mụn"` (miễn phí). Muốn đúng nguyên cụm từ thì thêm `--exact`. Ra 0 thì đừng
   thử lại cùng từ khoá: rút ngắn hoặc đổi sang từ đồng nghĩa.
8. Kết quả ít hơn mong đợi: thư viện chỉ có bấy nhiêu cho bộ lọc đó. Thử `--status ALL`, `--country ALL`, từ khoá rộng
   hơn. Chỉ trả tiền cho trang đã lấy.

## Lỗi

| HTTP | code | Làm gì |
|---|---|---|
| 400 | `bad_request` | Sửa tham số theo message, không gửi lại y nguyên |
| 401 | `invalid_key` | Key sai / tắt / xoá: người vận hành tạo key mới |
| 402 | `insufficient_balance` / `key_limit` | Dừng, báo nạp tiền / nâng mức chi |
| 404 | `not_found` | Không có quảng cáo / job này |
| 429 | `too_many` | Quá 8 request cùng lúc hoặc 5 job: chờ rồi thử lại (script tự thử) |
| 502/504/503 | `upstream`, `timeout`, `disabled` | Nguồn lỗi: script tự thử 2/4/8 giây; vẫn lỗi thì báo thử lại sau vài phút |

Một request mất 3–30 giây (có lúc tới ~105 giây). Lệnh Hermes bị cắt ở 180 giây nên script tự dừng trước ~170 giây.

## Cài key (người vận hành, không làm trong chat)

Key `tc_...` tạo ở https://tramagent.com/crawl/keys (đặt mức chi tối đa cho key). Ví dùng chung với key model TramAgent.
Trên VPS, ghi vào `~/.hermes/.env` dòng `TRAM_CRAWL_KEY=tc_...` (`chmod 600`) rồi `systemctl --user restart
hermes-gateway`. Skill `setup-hermes-vps` làm việc này tự động khi file env của khách có `TRAM_CRAWL_KEY`
(`bash scripts/them-skill.sh <khach.env> crawl-meta-ads`). Kiểm tra: `python3 -I scripts/meta_crawl.py balance`.

Tài liệu API đầy đủ: https://tramagent.com/crawl-api
