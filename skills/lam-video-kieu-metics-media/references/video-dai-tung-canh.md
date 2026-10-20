# Video dài: dựng từng cảnh một

Rút ra từ video "Ứng dụng AI Agent cho doanh nghiệp: từ cài đặt đến chạy thật" (kênh aiagentvn, 10/2026, 26 cảnh, 7:13). Đọc file này trước Cổng 7 của mọi video dài.

Khang nói rõ: **làm từng cảnh một, không làm một lèo hết; tập trung vào chất lượng, thời gian không là gì cả.** Bản dựng một lèo đầu tiên của video đó bị chê "chán", "kiểu PowerPoint", "icon trôi lung tung", và phải làm lại gần như toàn bộ.

## Vòng làm một cảnh (bắt buộc)

Với **mỗi** cảnh, theo đúng thứ tự, xong cảnh này mới sang cảnh sau:

1. **Phân tích**: đọc lại lời của cảnh (các câu trong `story.py`). Cảnh này phải làm người xem hiểu đúng một điều gì?
2. **Nêu concept bằng chữ trước khi code**, gửi người dùng 3–5 dòng: ẩn dụ hình ảnh duy nhất của cảnh, mỗi câu hiện cái gì, nối với cảnh trước/sau ra sao. Có thì nói luôn điểm yếu của bản cũ.
3. **Dựng**: chỉ viết `scenes/<id>.py` + `scenes/<id>.css` của cảnh đó.
4. **Tự review**: `build` → `npx hyperframes check` → `snapshot` 4–8 khung trải theo các câu của cảnh → **mở contact sheet ra xem thật**. Soi: chữ tràn sang cửa sổ, chữ dính nhau, hai nhóm chồng nhau, thứ hiện quá muộn so với lời, khoảng trống chết.
5. **Sửa nếu còn yếu**, chụp lại, rồi mới sang cảnh kế. Nói với người dùng một câu: đạt chỗ nào, đã sửa gì.

Không sửa nhiều cảnh trong một lần build rồi mới chụp. Mỗi lỗi ở video mẫu đều chỉ lộ ra khi chụp đúng cảnh đó.

## Chuẩn chất lượng

- **Một cảnh, một ẩn dụ.** Ví dụ: hành trình khách hàng = một con đường; "1 câu lệnh = 4 việc" = một thanh lệnh rẽ bốn đường xuống bốn chặng; "trực 24/7" = lưới 24 ô giờ.
- **Ít phần tử, to hơn, có nghĩa.** Mỗi câu chỉ hiện **một ý lớn**. Câu sau thì thay ý, không chồng thêm. Phần tử không mang thông tin thì bỏ.
- **Có sợi chỉ nối các cảnh**: chấm vàng `.tdot` là khách hàng hoặc nhiệm vụ đang đi. Nó xuất hiện lại ở các cảnh liên quan (con đường, các chặng, phần tổng kết).
- **Màu có nghĩa và giữ nguyên cả video**: xanh `#4C94FF` là đối tượng/đang chọn, vàng `#FFB547` là "đang diễn ra"/sợi chỉ, xanh lá `#34D399` là xong/duyệt, đỏ `#F0506E` là chướng ngại.
- **Icon chỉ dùng Lucide** (ISC, có sẵn trong `templates/video-dai/assets/icons`, cùng một nét). Không icon trôi nổi trang trí, không mũi tên lẫn kiểu.
- **Không dịch lời đọc thành chữ trên hình.** Phụ đề đã là lời; hình phải cho thấy điều lời không nói được (con số, cấu trúc, so sánh, trang thật).
- **Không tự khẳng định "thật"**: không có con dấu "THẬT · KHÔNG DỰNG", nhãn "Quay màn hình thật", câu "không tự bịa", "cách làm là thật". Người xem tự hiểu. Ghi chú "ví dụ minh họa / số liệu giả định" thì vẫn giữ khi dữ liệu là giả định.
- **Phụ đề**: chữ trắng đứng yên trên nền tối, **không có vệt sáng chạy theo chữ** (Khang không thích).

## Bố cục đã chạy tốt

**Cảnh có trang thật** (tài liệu, dashboard, trang dịch vụ, demo):

- Cửa sổ phải: `.pframe` 1310×737 tại (560, 110), bên trong là các đoạn quay theo câu (`clip_el`). Zoom vào đúng hộp phần tử theo `captures/<tên>.log.json` (`log_boxes`), kèm vòng vàng `.ring2` **nằm bên trong lớp zoom** để zoom theo.
- Cột trái x 70–550 (rộng **480px**): phần đầu cố định (nhãn nhỏ, mini-road, tiêu đề lớn), phần dưới là **một nhóm cho mỗi câu**, thay nhau theo lời.
- Demo chạy thật: cột trái là đồng hồ "Thời gian" cực lớn + checklist các bước (vàng = đang chạy, ✓ xanh = xong). Đừng đặt nhãn rời đè lên footage.

**Cảnh khái niệm**: tiêu đề lớn trên cùng (`jhead` 140px) + một hình chính ở giữa dưới (con đường y≈610, bốn nút ở tâm bốn cột 352/757/1162/1567).

**Cảnh kết quả**: vòng tròn hoàn thành (số giây) bên trái, danh sách kết quả bên phải. Dùng cùng một kiểu cho mọi cảnh kết quả.

## Bẫy đã gặp (kiểm trước khi coi là xong)

| Bẫy | Cách tránh |
|---|---|
| Class CSS của cảnh này rò sang cảnh khác (`.bub` của cảnh 3 có `position:absolute` làm bong bóng cảnh 11 chồng lên nhau) | Mọi class/id trong `scenes/<id>.css` có **tiền tố cảnh** (`s3-…`, `.s3-bub`) |
| Chữ cột trái tràn sang cửa sổ | Cột 480px: dòng icon + chữ tối đa ~40px; giá tiền ≤ 90px (10 ký tự thì 78px); tiêu đề tính cỡ theo độ dài |
| Chỉ khai báo 2/3 file font, chữ Latin rơi về font hệ thống mà nhìn snapshot không nhận ra | `@font-face` đủ 3 file (vietnamese, latin-ext, **latin**); `grep inter-tight-latin.woff2 index.html` |
| Letter-spacing âm canh trên font dự phòng làm Inter Tight dính chữ | Inter Tight đã khít: tracking âm tối đa khoảng −0.02em |
| Nhóm theo câu bị đánh số lệch (nhóm 0–4 cho câu 1–5) nên một nhóm không tồn tại | Nhóm `i` = câu `i`; lint báo `GSAP target … not found` là dấu hiệu |
| Từ khoá nằm cuối câu, hình hiện sát lúc chuyển cảnh | `A(..., lead=-0.35)` hoặc gắn vào từ khoá sớm hơn |
| Có giọng thật thì câu ngắn lại, nhóm sau hiện trước khi nhóm trước ẩn | `gshow` không bao giờ sớm hơn đầu câu của nó (`max(t, B(sid,i)[0] + 0.05)`) |
| Hai `fromTo` cùng một phần tử → cảnh báo `gsap_repeated_fromto_without_baseline` | Tween thứ hai dùng `to` |
| Ẩn dụ đúng nhưng nửa dưới khung trống chết | Thêm thứ mang nghĩa (lưới 30 ngày, thanh câu lệnh thật), không thêm trang trí |

## Lời đọc, phụ đề và giọng

- `story.py` là nguồn duy nhất: mỗi cảnh là danh sách câu. Dòng thời gian, phụ đề và chuyển động đều suy ra từ đó; `A(sid, câu, "từ khoá")` là lúc từ khoá được nói.
- Làm **bản không giọng có phụ đề trước** để duyệt hình. Câu chưa có giọng được cấp thời gian theo 2.9 từ/giây.
- Khi duyệt xong hình: `VIENEU_API_KEY=… python vo.py --channel <kênh>` thu giọng **từng câu** (cache theo nội dung câu). Độ dài câu = max(độ dài cũ, giọng + 0.3 giây), nên đoạn quay đã cắt không bị lệch. Giọng clone thực tế nhanh hơn ước tính ~13%.
- Giọng clone chỉ chạy với **đúng key của tài khoản đã clone** (key kênh aiagentvn lưu tên `VIENEU_AIAGENTVN`). Key khác báo `Cloned voice … was not found`; khi đó hỏi người dùng, không thử lần lượt các key khác.
- Sau khi có giọng: `python gen_script.py` để `kich-ban-loi-doc.md` khớp mốc mới, rồi lint và chụp lại vài cảnh.

## Xem trước, render, kiểm

- Preview cục bộ (`hyperframes preview`) làm máy Khang lag. Chỉ mở khi cần cho người dùng xem, xong thì tắt. Không để chạy nền.
- **Render trên VPS** (`root@103.78.1.33`), từ thư mục dự án: `bash render_vps.sh`. Script gói đúng các file `index.html` dùng (`pack.py`) và chạy trong **tmux**. Nếu chỉ dùng `nohup`, render bị huỷ khi phiên SSH đóng. Script đặt `HF_CAPTURE_PARALLEL_STREAM=true`, vì nếu ghi từng khung ra đĩa thì 7 phút video cần ~27 GB. Thời gian: ~28 phút cho 7 phút video, 3 worker.
- `bash qc_vps.sh`: khung đen (`blackdetect`), độ dài, âm lượng, đoạn lặng dài (thẻ chương và đoạn kết lặng là bình thường), rồi tải về `output/`.
- Trước khi render: chụp toàn bộ cảnh (mỗi cảnh 2 khung) **sau khi đổi font hay CSS chung**, vì độ rộng chữ đổi ở mọi nơi.

## Bộ khung

`templates/video-dai/`: copy vào thư mục dự án rồi sửa.

| File | Việc |
|---|---|
| `story.py` | lời đọc theo câu, dòng thời gian, `at()` |
| `build.py` | helper (`fromto`, `rise`, `count`, `zoom_to`, `log_boxes`, `clip_el`…), phụ đề tĩnh, `<audio>` từng câu, nền, thẻ chương + tiến độ, nạp `scenes/<id>.py` |
| `style.css` | font (đủ 3 file), màu, phụ đề, thẻ chương, `.pframe`, `.ring2`, `.tdot` |
| `scenes/h.py`, `h.css` | ví dụ một cảnh, class có tiền tố |
| `vo.py` | thu giọng từng câu, cache |
| `gen_script.py` | xuất `kich-ban-loi-doc.md` từ `story.py` |
| `pack.py`, `render_vps.sh`, `qc_vps.sh` | đưa lên VPS, render trong tmux, kiểm và tải về |
| `assets/fonts`, `assets/icons` | Inter Tight (OFL), Lucide (ISC) |

Logo kênh đặt ở `assets/logos/logo.jpg` (tải từ nguồn chính thức, ví dụ ảnh đại diện kênh YouTube với `=s800`).
