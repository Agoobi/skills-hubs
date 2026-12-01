# Kịch bản và bản dựng

`plan.json` là nguồn duy nhất của video (cú pháp đầy đủ trong `references/ke-hoach.md` của skill dựng). Ví dụ hoàn chỉnh đã render: `references/vi-du/workflow-cong-no.plan.json` (3:37, 29 nhịp).

## Khung video (3–5 phút)

| Nhịp | Loại | Nội dung |
|---|---|---|
| `hook` | cutaway | Con số đau thấy trên màn hình. `shot` = giây có con số đó. |
| `cach-lam` | cutaway | "Trong video này": 4 ý đánh số, khớp các phần. `shot` = khung kết quả cuối. |
| `p1`…`p5` | chapter | `kicker: "PHẦN n"`, tiêu đề ngắn. |
| đoạn demo | play | 5–25 giây hình thô mỗi đoạn, lời 1–3 câu. Có `presenter: {"mode":"corner","side":"right"}` để nhân vật tròn dẫn suốt video. |
| dừng hình | pause | 3 lần mỗi video, cách nhau ≥ 30 giây: ngay sau con số đau, khi giải thích khái niệm khó, và ở điểm quyết định quan trọng nhất (ví dụ nút duyệt). |
| `tom-tat` | cutaway | `flow` 3–4 bước rút ra. |
| `cta` | cutaway | Câu hỏi để người xem bình luận. |

## Lời đọc

- Xưng "mình", gọi người xem "anh chị". Câu ngắn, giọng nghiêm túc, không đùa.
- Nói điều hình không tự nói lên; không đọc lại nguyên chữ trên nút.
- Số viết bằng chữ: "hai mươi tám triệu", "ba mươi tư ngày", "chín giờ sáng".
- Tên tiếng Anh để nguyên (BizClaw, Workflow, Plan, Do, Check, Act): giọng VieNeu đọc được. Nghe thử vài câu; đọc sai thì viết lại câu, đừng phiên âm vì phụ đề lấy đúng chữ trong `vo`.
- Mọi con số, tên nút, kết quả phải thấy trong bản quay. Nhãn "Dữ liệu ví dụ" luôn bật (`labels.sample`).
- Lời dài hơn hình thì hình đứng ở khung cuối; hình dài quá thì tự tua (tối đa x6, có nhãn "Tua nhanh"). Cảnh báo "đoạn hình dài hơn lời" → cắt ngắn `src` hoặc dời mốc dừng hình.

## Hiệu ứng

- `zoom` vào khung bên phải (sheet) khi cần đọc: `rect: [62, 0, 38, 52]`.
- `highlight` với `label` ≤ 4 chữ khi lời nói tới một chỗ; `on` = cụm từ trong lời.
- `point: true` chỉ dùng ở nhịp `pause`. Nhân vật đứng phía đối diện vùng được chỉ (`presenter.side`).
- Đo `rect` trên khung thật (phần trăm của 1920×1080). Khung chỉ phải bật sau khi trang đã tải xong: dời `src` bắt đầu tới lúc trang hiện đủ.

## Soát trước khi render

`node <skill dựng>/scripts/build.mjs` → `npm run check` (0 lỗi) → `npx --yes hyperframes@0.8.226 snapshot --at <giây,...> --no-end -o qc/snap .` ở các nhịp dừng, zoom, khung chỉ, cảnh riêng. Xem: nhân vật không che nội dung, khung tròn góc không đè nhãn "Dữ liệu ví dụ" (góc trái dưới, nên để nhân vật góc phải), khung chỉ đúng chỗ, trang đã tải xong.
