# Công thức 5 nhịp & 3 mẫu kịch bản OmniReel (20–24s)

## Công thức chung 5 nhịp (7 cảnh)

| Nhịp | Thời gian | Cảnh | Mục tiêu |
|---|---|---|---|
| 1. Hook nỗi đau | `0–3s` | Cảnh 1 | Câu hỏi hoặc tình huống quen thuộc khách nhận ra mình trong 1 giây đầu; ánh sáng hơi dịu/lạnh hơn các cảnh sau |
| 2. Lật giải pháp | `3–6s` | Cảnh 2 | Thương hiệu xuất hiện, ánh sáng bật sáng ấm/sạch, nhân vật bước vào trải nghiệm giải pháp |
| 3. Bằng chứng | `6–15s` | Cảnh 3–5 | Chuỗi 3 bước / 5 bộ đồ / con số đếm chạy lên (`00 → 45 phút`, `+3 Tông`, `Ngày 1/5 → 5/5`) — duy trì thanh tiến độ liên tục ở trên |
| 4. Ưu đãi | `15–18s` | Cảnh 6 | Điểm nhấn ưu đãi ngắn gọn kèm giá trị tặng thêm, thể hiện bằng cụm chữ borderless giữa 2 đường kẻ mảnh |
| 5. CTA | `18–22s` | Cảnh 7 | Chân dung nhân vật mỉm cười đẩy zoom nhẹ, logo thương hiệu + lời kêu gọi nhắn tin, giữ hình sạch tối thiểu `1.7–2.0 s` sau khi hết lời |

**Mẹo độ dài lời đọc:** Tổng 7 câu khoảng `65–88 âm tiết` tiếng Việt (từ in đậm là từ khóa tô màu `--accent-bright` trong phụ đề). Mỗi câu 1 dòng, cách nhau `\n` khi đưa vào VieNeu.

---

## Mẫu 1 — Thời trang: Mây Studio (*"5 ngày đi làm, 5 bộ đồ"*)

- **Giọng VieNeu:** `Duyên Hà My` (`speed: 1.05`, nữ miền Nam tươi tự nhiên)
- **Nhạc nền Mixkit:** `#767` (*Lo-Fi 05*)
- **Tông màu:** Be kem + chữ trắng + điểm nhấn vàng đồng `#F4CD7E` + scrim nâu espresso `rgba(28,18,12,...)`
- **Chuyển cảnh:** `smoothleft` (`0.22 s`), riêng Cảnh 4 tách 2 bộ đầm bằng `dissolve` (`0.16 s`)
- **Lời đọc 7 cảnh:**
  1. Sáng nào cũng đứng trước tủ, **mặc gì đây**?
  2. Thứ Hai, **sơ mi lụa**, gọn mà vẫn mềm.
  3. Thứ Ba họp khách, **blazer** là đủ.
  4. Thứ Tư, Năm, **đầm suông**, thoải mái cả ngày.
  5. Thứ Sáu tan làm đi chơi, **khỏi về thay đồ**.
  6. Đủ size từ **S tới XXL**, **đổi size miễn phí** bảy ngày.
  7. Nhắn tin, **Mây** tư vấn size theo số đo của bạn.
- **Anchor prompt:** `Vietnamese woman, 27, long straight black hair, natural makeup, slim, standing in a bright minimalist apartment with a white wardrobe and arched window, soft morning light, full body, 9:16, photorealistic fashion catalog photo, wearing a simple light cream cotton t-shirt and light jeans, centered static full-length framing, no text`

---

## Mẫu 2 — Nha khoa: Nha khoa An Tâm (*"Tẩy trắng 45 phút, bật 3 tông"*)

- **Giọng VieNeu:** `Ngọc Tuấn` (`speed: 1.08`, nam miền Bắc rõ ràng, uy tín)
- **Nhạc nền Mixkit:** `#1167` (*Close Up* — corporate hiện đại)
- **Tông màu:** Trắng sáng + điểm nhấn xanh ngọc `#5EEAD4` + scrim xanh navy `rgba(10,32,54,...)`
- **Chuyển cảnh:** `fadewhite` (`0.26 s`) ở cú lật vào phòng khám & cú soi gương bật 3 tông; `dissolve` (`0.22 s`) các bước còn lại
- **Lời đọc 7 cảnh:**
  1. Uống cà phê mỗi sáng, **cười lên lại ngại** vì răng xỉn màu?
  2. Tại **Nha khoa An Tâm**, trắng sáng chỉ sau **một buổi**.
  3. Bước một, bác sĩ **đo tông răng** và bảo vệ nướu kỹ lưỡng.
  4. Bước hai, chiếu **ánh sáng lạnh** bốn mươi lăm phút, **không ê buốt**.
  5. Bước ba, soi gương là thấy **bật ngay ba tông** trắng tự nhiên.
  6. Ưu đãi tháng này giảm **ba mươi phần trăm**, tặng kèm **lấy cao răng**.
  7. Nhắn tin ngay, **An Tâm** giữ suất khám miễn phí cho bạn.
- **Anchor prompt:** `Vietnamese woman, 28, sleek shoulder-length dark brown hair, fresh natural makeup, friendly refined features, wearing a crisp sky-blue cotton collared shirt, sitting in a bright modern minimalist sunlit dental studio with clean white architectural walls, warm light oak wood accents and soft teal glass detail, medium three-quarter portrait, crisp bright natural daylight, 9:16 vertical, photorealistic commercial lifestyle photography, no text`
- **Lưu ý bố cục:** Khung cận mặt → dùng preset `layout` hạ thấp (`offerTop: 1085`, `ctaTop: 1150`) để không che nụ cười trắng sáng.

---

## Mẫu 3 — Spa: Mộc An Spa (*"60 phút thải độc da, sáng mịn ngay lần đầu"*)

- **Giọng VieNeu:** `Nhã Uyên` (`speed: 1.05`, nữ miền Bắc ấm áp, êm dịu)
- **Nhạc nền Mixkit:** `#746` (*Relaxation 02* — thư giãn nhẹ)
- **Tông màu:** Kem linen + điểm nhấn vàng hổ phách `#F3CA85` + scrim xanh rêu trầm `rgba(24,38,30,...)`
- **Chuyển cảnh:** `dissolve` chậm (`0.34 s`) xuyên suốt 7 cảnh
- **Lời đọc 7 cảnh:**
  1. Ngồi máy tính cả tuần, **da xỉn màu** và nặng mặt?
  2. Ghé **Mộc An Spa**, để làn da được **thở lại**.
  3. Bước một, **xông thảo mộc** mở lỗ chân lông, làm sạch sâu dịu nhẹ.
  4. Bước hai, **bấm huyệt nâng cơ** cùng tinh chất thiên nhiên.
  5. Chỉ một liệu trình, **da căng bóng** và **sáng mịn** thấy rõ.
  6. Buổi đầu chỉ **ba trăm chín chín nghìn**, tặng **gội đầu dưỡng sinh**.
  7. Nhắn tin **Mộc An**, đặt lịch thư giãn cuối tuần này nhé.
- **Anchor prompt:** `Vietnamese woman, 29, soft refined features, hair neatly gathered in a loose low bun with soft face-framing strands, natural minimal makeup, wearing a soft cream linen wrap spa robe, standing in a tranquil luxury Vietnamese botanical spa sanctuary with warm beige travertine plaster walls, natural bamboo and fresh eucalyptus stems, soft linen drapes, warm golden amber candlelight and diffused morning sunlight, medium three-quarter portrait, 9:16 vertical, photorealistic editorial skincare photography, no text`

---

## Thay dữ liệu thật khi làm cho khách

Trước khi đăng chính thức, xin khách 4 món rồi thay vào `project.json`:
1. Ảnh sản phẩm / không gian thật (đưa làm `reference_image` bổ sung hoặc chèn cảnh thật).
2. Tên thương hiệu, màu điểm nhấn (`--accent-bright`), khẩu hiệu ngắn.
3. Con số thật (giá, % giảm, thời gian làm, chính sách đổi trả/bảo hành).
4. CTA đúng kênh chuyển đổi (`Nhắn tin tư vấn`, `Đặt lịch qua Zalo`, `Bấm link giỏ hàng`).
