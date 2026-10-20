# Đọc footage và cắt (Cổng 2–3)

Agent không xem video mà **đọc** nó: lời từng từ trong `work/takes.md`, và tấm khung hình (`sheet`) ở chỗ cần biết hình (mặt người hay điện thoại, có lộ thông tin riêng không, góc máy nào đẹp hơn).

## Đọc `work/takes.md`

```
## c02 · source/IMG_0412.mov · 40.0s · 1080x1920 doc
[c02 14.50–23.28] (c02w45…c02w84) Thế là định rồi đó Đây là những tính năng ...
[c02 23.76–38.32] (c02w85…c02w137) Mình sẽ nói chuyện trực tiếp ... ⟲ ‖1.4s
```

- `[clip giây-đầu–giây-cuối]`: vị trí trong file gốc. `(từ-đầu…từ-cuối)`: id để viết EDL. Id từng từ nằm trong `work/asr/<clip>.json` (`"id": "c02w85"`).
- `{ờ}`: tiếng ngập ngừng, gần như luôn bỏ. `«tôi sẽ»`: cụm nói lặp liền nhau, bỏ lần đầu. `~từ`: whisper nghe không chắc. Xem sheet hoặc sửa bằng bảng sửa chữ.
- `⟲`: câu này giống câu ngay sau, khả năng là nói lại. **Giữ lần nói cuối**, trừ khi lần trước rõ hơn.
- `‖1.4s`: khoảng lặng dài sau câu, chỗ cắt sạch nhất.
- Dòng đầu mỗi clip ghi `KHÔNG CÓ TIẾNG` thì đó là b-roll câm: dùng cho cảnh `broll`, không đưa vào EDL.

## Sửa chữ nghe sai

Whisper hay nghe sai tên riêng và từ tiếng Anh ("e -learning" → e-learning, "làm biến" → làm biếng, "định rồi" → đẹp rồi). Sửa ở **bảng sửa chữ**, không sửa tay file asr:

- Lỗi riêng video này: `work/corrections.json`, dạng `{"cụm nghe sai": "cụm đúng"}` (viết thường, 1–4 từ).
- Lỗi lặp lại ở mọi video của kênh (tên sản phẩm, tên người): `glossary` của kênh trong `settings.json`. Bảng này còn được đưa vào whisper làm gợi ý khi chép lời.

Bảng được áp khi chạy `takes`, `cut` (lời bản cắt) và vì vậy cả phụ đề. Sửa bảng xong thì chạy lại `takes`, rồi `cut`, rồi `captions`.

Câu nào không đoán được người nói gì (từ `~` liền nhau, nghĩa không thông) thì **hỏi người dùng**, không tự bịa phụ đề.

## Chọn đoạn: viết `work/edl.json`

```json
{
  "version": 1,
  "pad": {"in": 0.06, "out": 0.10},
  "crop": "fill",
  "ranges": [
    {"clip": "c01", "from": "c01w43", "to": "c01w46", "say": "Bây giờ bấm gửi", "beat": "hook"},
    {"clip": "c02", "from": "c02w85", "to": "c02w95", "say": "Mình sẽ nói chuyện trực tiếp và điều hành trực tiếp", "beat": "tính năng chính"},
    {"clip": "c03", "start": 4.2, "end": 7.9, "beat": "b-roll tay bấm", "crop": {"x": 0.6}},
    {"tts": "audio/p01.wav", "beat": "câu nối (VieNeu)"}
  ]
}
```

- Ưu tiên `from`/`to` bằng **id từ**: script tự đệm 0,06s trước và 0,10s sau, và không bao giờ đệm lấn sang từ bên cạnh (cắt giữa từ là lỗi nặng nhất). Chỉ dùng `start`/`end` bằng giây cho đoạn không có lời.
- `say`: chép lại lời của đoạn (từ `takes.md`). **Bắt buộc với đoạn dùng id từ.** Chép lời lại (`transcribe --force`, đổi bảng sửa chữ) làm đổi id; `cut` so `say` với lời thật ở các id đó và dừng nếu lệch, thay vì lặng lẽ cắt nhầm đoạn.
- `beat`: ghi đoạn này làm gì trong câu chuyện. Dùng khi trình bày và khi viết storyboard.
- `crop`: `"fill"` (mặc định, cắt đầy khung dọc), `{"x": 0..1, "y": 0..1}` dời tâm cắt (quay ngang mà người đứng lệch), `{"zoom": 1.2}` phóng thêm, `"fit"` giữ nguyên khung ngang với nền mờ phía sau (quay màn hình máy tính).
- `gain_db`: chỉnh to nhỏ riêng đoạn. Bỏ trống thì script tự cân mọi clip về −16 LUFS theo số đo lúc `probe`.
- `mute: true`: lấy hình, bỏ tiếng của đoạn.
- `{"tts": ...}`: chèn câu VieNeu (xem `am-thanh.md`). Đoạn này chỉ có khung đen, nên storyboard phải phủ bằng thẻ hoặc b-roll; `compose.py` sẽ báo lỗi nếu quên.

## Quy tắc cắt theo kiểu video mẫu

1. **Mở bằng kết quả hoặc câu gây tò mò, không mở bằng chào hỏi.** Tìm trong footage câu nói ra kết quả ("bấm gửi là hết việc") và đưa lên đầu, kể cả khi người quay nói nó ở cuối.
2. **Bỏ**: chào hỏi, "à để mình mở cái này", lần nói hỏng, nói lặp, câu dở dang, đoạn chờ máy chạy, câu lạc đề.
3. **Giữ giọng người thật**: "nè", "nha", "á", "kiểu", "anh em" là chất của người quay. Chỉ bỏ khi chúng đứng một mình ở chỗ chết hoặc lặp quá dày.
4. **Không để khoảng lặng quá 0,3 giây** trong một đoạn. Có thì tách đoạn ra hai.
5. **Nhịp**: video mẫu nói khoảng 3,9 âm tiết/giây và gần như không có chỗ thở. Bản cắt mà dưới 3 âm tiết/giây là còn thừa chỗ chết.
6. **Độ dài**: reel 30–90 giây là dễ xem hết; trên 2 phút chỉ khi có mục lục lặp lại (widget `hub`) để người xem bám theo.
7. **Không đổi nghĩa lời người nói** khi ghép câu. Ghép hai nửa câu từ hai chỗ khác nhau chỉ được khi nghĩa giữ nguyên; kể lại cho người dùng mọi chỗ ghép như vậy.
8. **Dữ liệu riêng tư**: tên khách, số điện thoại, số tài khoản lộ trên màn hình trong b-roll thì không dùng đoạn đó, hoặc phủ thẻ lên.

## Trình bày bản cắt cho người dùng (Cổng 3)

Gửi bảng: số thứ tự, `beat`, lời giữ lại (đã sửa chữ), giây nguồn, độ dài. Cuối bảng ghi tổng thời lượng dự kiến, tốc độ âm tiết/giây, và danh sách đã bỏ (lần nói lại nào, câu nào lạc đề). Người dùng duyệt xong mới chạy `cut`.

Sau `cut`, đọc `work/cut_map.json` (đoạn nào nằm ở đâu trên bản cắt) và `work/words_cut.json` (lời bản cắt kèm mốc mới). Mở `sheet --cut --n 12` xem nhanh bản cắt. Lời bản cắt chính là thứ storyboard neo vào.
