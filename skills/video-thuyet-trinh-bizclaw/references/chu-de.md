# Chọn chủ đề

Một video = **một việc thật của chủ doanh nghiệp, đi sâu từ đầu tới cuối** trên web BizClaw. Không đi một vòng menu (đã có video tổng quan, 11/2026).

## Cách chọn

1. Bắt đầu từ một nỗi đau có con số thấy được trên dữ liệu demo tiệm hoa (Hoa Tươi Sài Gòn), ví dụ "hoá đơn 28 triệu trễ 34 ngày" ở Kế toán. Con số phải nhìn thấy trên màn hình, không bịa.
2. Chọn đúng một tính năng giải quyết nó, và đi đủ vòng: thấy vấn đề → thiết lập → chạy thử → kết quả hiện ở đâu → bật chạy thật.
3. Dò trước bằng `probe.mjs`, bấm thử từng bước. Bước nào không chạy trên bản demo thì đổi chủ đề hoặc bỏ bước đó, không dựng giả.
4. Hỏi chủ kênh một câu chốt: chủ đề, người xem, câu kêu gọi cuối. Autopilot thì tự chọn và ghi lý do vào `decisions.md`.

## Đã làm (đừng lặp lại nguyên xi)

| Video | Chủ đề |
|---|---|
| bizclaw-gioi-thieu (11/2026) | Một vòng toàn bộ BizClaw, 8 phút |
| bizclaw-khach-hang (11/2026) | Một vòng menu cho chủ cửa hàng |
| bizclaw-workflow-cong-no (12/2026) | Workflow: giao việc nhắc công nợ cho AI, chạy thử, duyệt 3 lượt, bật tự động. Ví dụ đầy đủ ở `references/vi-du/` |

## Gợi ý chủ đề sâu (kiểm lại trên bản demo trước khi chốt)

- Workflow WF5: báo cáo và cảnh báo cho CEO 21:00 mỗi ngày.
- Kanban: việc trong nhóm Zalo thành thẻ việc, nhắc hạn, quá hạn.
- Kho & mua hàng: hàng sắp hết, đặt nhà cung cấp, phải trả NCC.
- Hợp đồng sắp hết hạn: rà, gia hạn.
- Skills: bật/tắt, xem kỹ năng "Cần duyệt", vì sao gửi ra ngoài phải có người duyệt.
- Lịch & tự động: chuỗi follow-up D+1/D+3/D+7, báo cáo sáng/tối, "Gửi thử".

## Giới hạn của bản demo (đã gặp, 12/2026)

- **Tính năng gọi AI** (AI bóc tách workflow từ mô tả, AI trả lời khách, gợi ý bán thêm…) cần OpenRouter API key **của workspace** (Cài đặt → API key). Seed không có key. Agent không tự nhập key: chủ kênh tự nhập nếu muốn quay các tính năng này; không có thì chọn chủ đề không cần AI. Dò bằng `probe.mjs`: lỗi hiện ở dòng `POST lỗi: ... chưa có OpenRouter API key`.
- **Tin nhắn Zalo đến** không giả lập được (bản cũ có `_video-sim-gateway.ts`, bản mới đã bỏ). Đừng chọn chủ đề cần khách nhắn trực tiếp.
- Bước workflow không cần AI chạy được ngay: nhắc công nợ, rà hợp đồng, báo chủ, báo cáo, học tri thức.
- Ngày trong dữ liệu seed tính theo ngày chạy seed, nên số ngày trễ hạn đổi theo hôm quay. Đọc số trên khung hình thật rồi mới viết lời.
