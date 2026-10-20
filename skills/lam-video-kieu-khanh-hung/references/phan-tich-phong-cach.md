# Phân tích video mẫu

Nguồn: reel Facebook https://www.facebook.com/reel/1873953566973330 của trang **Khánh Hùng Academy**, đăng 14/10/2026, giới thiệu app "Hùng nhỏ AI". Tải bằng `yt-dlp` ngày 17/10/2026 và mổ từng giây: tấm khung hình 1 hình/giây, dò điểm cắt cảnh bằng ffmpeg, chép lời bằng faster-whisper `large-v3-turbo`, đo độ to EBU R128, xem phổ âm.

Skill chỉ học **cách dựng**. Không dùng lại hình, logo, avatar, giọng, nhạc hay lời của Khánh Hùng Academy, và không có liên kết nào với trang đó. Màu và chữ của skill theo nhận diện của từng kênh (mặc định aiagentvn.com, xem `nhan-dien.md`).

## Số đo

| Mục | Giá trị |
|---|---|
| Khung | 1080×1920, 30 hình/giây, 139,5 giây |
| Độ to | −14,1 LUFS cả bài; đoạn có lời khoảng −16 LUFS, đoạn kết chỉ có nhạc khoảng −21 LUFS |
| Tốc độ nói | 3,9 âm tiết/giây (khoảng 230 âm tiết/phút) |
| Khoảng lặng | không có chỗ lặng nào dài quá 0,25 giây; 19 chỗ nghỉ trên 0,3 giây trong 140 giây, gần như đều là chỗ đổi ý |
| Cảnh | đổi hình trung bình 3–6 giây; một thẻ đồ hoạ dài nhất khoảng 12 giây nhưng bên trong luôn có thứ đang thay đổi |
| Tỷ lệ hình (đếm tay theo giây) | ~55–60% thẻ đồ hoạ full màn hình; ~30% b-roll tay cầm điện thoại; ~10% mặt người nói |
| Âm thanh | giọng thật của người quay xuyên suốt; nhạc beat lo-fi nhỏ dưới giọng, lên to ở thẻ kết |

## Cấu trúc 140 giây

1. **Mở (0–2s)**: b-roll tay bấm điện thoại, làm mờ, chồng ba dòng chữ to hiện theo lời: "CHỌN 11 VIDEO / BẤM GỬI / HẾT VIỆC" (dòng cuối màu nhấn, to nhất).
2. **Chứng minh từng bước (2–30s)**: xen kẽ b-roll điện thoại (có viên thuốc gợi ý ở trên: "Chạm chọn clip vừa quay", "Bấm Gửi") và thẻ đồ hoạ vẽ lại đúng thao tác đó (lưới video đếm 3 → 6 → 9 → 11 theo lời; ô nhập "Nói 1 câu" gõ dần).
3. **Kết quả (26–44s)**: thẻ "HẾT VIỆC CỦA NGƯỜI." + chuỗi 4 ô việc máy làm thay; mặt người nói chồng chữ "TẤT CẢ MỌI THỨ / KHỎI LÀM"; thẻ danh sách trắng gạch từng việc đúng lúc nói "không có viết caption… không có edit video…", cuối cùng đóng dấu "HÙNG NHỎ AI LÀM HẾT".
4. **Mục lục lặp lại**: sơ đồ "Bộ 3 tính năng" (ô 1 trái, ô 2 to ở dưới, ô 3 phải, avatar giữa) quay lại 4 lần, mỗi lần sáng một ô. Người xem luôn biết đang ở phần nào.
5. **Tính năng chính (53–96s)**: b-roll điện thoại + tiêu đề trên hình; thẻ hội thoại (bong bóng người dùng bên phải, máy trả lời bên trái kèm logo nền tảng) hiện từng câu theo lời; thẻ "KHÔNG CẦN GÕ PHÍM" gạch chéo bàn phím; thẻ "TÔI RẤT LÀM BIẾNG" hai thanh chạy lên MAX.
6. **Phụ (96–125s)**: b-roll menu, thẻ menu số đếm từ 0 lên; quay lại sơ đồ 3 tính năng.
7. **Kết (126–140s)**: mặt người nói + thẻ tên + nhãn cam; thẻ thương hiệu (avatar, tên, chip tính năng); thẻ CTA (ưu đãi, nút cam, URL). Hai thẻ cuối gần như chỉ có nhạc.

## Thành phần lặp lại (đã có trong `assets/blocks.css` và `scripts/compose.py`)

| Thành phần | Mô tả | Tên trong storyboard |
|---|---|---|
| Nền | tối, quầng sáng màu nhấn ở trên, lưới mờ mờ dần xuống dưới | mọi `card`, `end` |
| Tiêu đề | dòng nhỏ chữ trắng + chữ lớn in hoa phát sáng, bóng đổ tối | `kicker` + `title`, lớp phủ `headline` |
| Mở đầu | ba dòng chữ to hiện theo lời trên hình mờ | lớp phủ `hook` + `blur` |
| Phụ đề | 3–6 chữ, trắng đậm, nền viên thuốc tối, ở khoảng 68–72% chiều cao, có mặt ở mọi cảnh trừ thẻ kết | `captions.json` |
| Viên thuốc gợi ý | trên b-roll, tối có icon tròn màu nhấn, hoặc cam đặc | lớp phủ `pill` (`tone: dark/warm`) |
| Thẻ mời chia sẻ | "Đồng nghiệp còn … ? Gửi video này cho họ" + nút chia sẻ cam, xuất hiện 3 lần | lớp phủ `share` |
| Nhãn cam nghiêng | "TẤT CẢ!", "SIÊNG", "NÊN TIỆN NHẤT CÓ THỂ" bật lên | lớp phủ `sticker` |
| Thẻ tên | avatar tròn + tên + nhãn cam | lớp phủ `nametag` |
| Vòng chạm | vòng cam loé ra ở chỗ ngón tay bấm | lớp phủ `tap` |
| Watermark | tên miền góc dưới phải, viền mảnh | `brand.watermark` |
| Đồ hoạ trong thẻ | lưới chọn, chuỗi bước, danh sách gạch, thanh tiến độ, hội thoại, gạch chéo, menu số, sơ đồ trung tâm | widget `grid`, `steps`, `list`, `bars`, `chat`, `cross`, `menu`, `hub` |

## Vì sao kiểu này giữ người xem

- **Mỗi câu nói đều có thứ chuyển động đúng lúc.** Số đếm, gạch ngang, bong bóng chat đều bám mốc chữ. Đây là điểm khác biệt lớn nhất so với "quay màn hình + zoom", và là lý do skill neo mọi khối vào cụm từ (`"~bấm gửi"`), không đặt giây đoán mò.
- **Mặt người xuất hiện ít nhưng đúng chỗ**: lúc chốt ý ("khỏi làm", "hết rồi đó") và lúc kết. Phần giải thích giao cho đồ hoạ.
- **Vẽ lại giao diện thành sơ đồ đơn giản** để người xem đọc được trên điện thoại (b-roll quay màn hình điện thoại thì mờ và nhoè). Chỉ vẽ lại thứ có thật trong footage, đúng chữ và số.
- **Mục lục lặp lại** giúp video 2 phút vẫn dễ theo.
- **Thẻ chia sẻ giữa video** nhắm vào người xem có đồng nghiệp cùng nỗi khổ: kéo chia sẻ, không chỉ thả tim.
- **Không có khoảng chết**: lời được cắt sát, nhạc lấp chỗ trống.
