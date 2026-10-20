# Âm thanh: giọng thật, VieNeu, nhạc, SFX, độ to

## Giọng: luôn là giọng thật trong footage

Video kiểu này sống nhờ giọng và cách nói của người quay. Giọng đi theo hình trong `media/cut.mp4` (đã cân về −16 LUFS từng clip, fade 30ms ở mỗi mối nối). Không thay giọng thật bằng giọng đọc máy, không lồng giọng đọc lên trên giọng thật.

## VieNeu: chỉ để vá, và phải hỏi trước

Giọng tạo bằng VieNeu (https://www.vieneu.io, gọi qua MCP `https://api.vieneu.io/mcp`) chỉ dùng khi:

- footage thiếu một câu nối mà ghép lời thật không ra (ví dụ thiếu câu dẫn vào phần CTA);
- một câu nói hỏng mà không có lần nói lại;
- người dùng muốn thêm câu mở hoặc câu kết.

Luôn hỏi người dùng câu chữ trước khi tạo (trừ autopilot, xem SKILL.md), vì mỗi lần gọi tốn token của họ (khoảng 3,9 token mỗi ký tự, tối thiểu 50 ký tự).

**Giọng:** nếu tài khoản có giọng nhân bản của chính người nói (`voice list --search "<tên người nói>"`) thì dùng giọng đó, và câu vá được đặt giữa lời thật. Không có thì giọng VieNeu khác hẳn giọng thật, nên câu vá **chỉ được đặt ở chỗ tách biệt** (đầu hoặc cuối video, trên thẻ đồ hoạ), không chen giữa hai câu của người thật. Đặt `voice` của kênh trong settings sau khi người dùng chọn.

Lệnh:

```bash
python -I scripts/footage.py voice balance                              # số token mỗi key còn dùng được hôm nay
python -I scripts/footage.py voice list --search "nam miền Nam"         # tìm giọng
python -I scripts/footage.py voice tts --project <dự án> --text "..." --out audio/p01.wav [--voice "<id>"] [--speed 1.0]
```

- Key đọc từ `vieneu.keys_file` (file `.env` có `VIENEU=…`, `VIENEU2=…`) hoặc biến môi trường. Script tự chọn key còn đủ token; cả hai đều thiếu thì dừng và báo. Không in key ra chat.
- File ra là wav 48 kHz mono, đã chuẩn về −16 LUFS để khớp giọng thật.
- `text_to_speech` trả trạng thái chưa xong thì gọi `get_speech_status`, **không gọi tạo lại** (tốn token hai lần).
- Mỗi câu chỉ tạo một lần. Chép lời lại file vừa tạo (`transcribe` qua một dự án nháp hoặc nghe thử) và chỉ tạo lại câu đọc sai.
- Đưa câu vá vào EDL bằng `{"tts": "audio/p01.wav", "beat": "..."}`. Cảnh phủ đoạn đó phải là `card`, `broll` hoặc `end`.

## Nhạc nền

Video mẫu có beat lo-fi suốt bài, nhỏ dưới giọng, lên to ở thẻ kết. Skill làm y vậy nhưng **chỉ dùng nhạc có giấy phép rõ ràng**:

- nhạc người dùng gửi (họ đã có quyền dùng), hoặc
- nhạc từ kho miễn phí bản quyền có ghi rõ giấy phép (CC0, Pixabay Content License, YouTube Audio Library…).

Ghi file, nguồn, giấy phép vào `assets/ledger.json`. Không có nhạc hợp lệ thì để `"music": null` và báo người dùng. Video vẫn chạy được nhờ SFX, chỉ hơi khô.

`storyboard.json > music`:

| Khoá | Mặc định | Ý nghĩa |
|---|---|---|
| `src` | | file trong dự án (`audio/…`) |
| `volume` | 0.5 | mức nhạc lúc không có lời và ở thẻ kết |
| `duck` | 0.13 | mức nhạc khi có lời: khoảng −16 dB so với `volume`, giọng luôn nổi hơn nhạc trên 12 dB |
| `offset` | 0 | bắt đầu từ giây nào của bài nhạc |
| `fade_out` | 1.5 | giây tắt dần ở cuối |

`compose.py` cắt và lặp nhạc vào `media/music.m4a` cho vừa video, rồi ghi đường hạ/nâng âm lượng (`data-automation`) theo các cụm lời trong `words_cut.json`: hạ 0,2s trước khi nói, nâng lại 0,15–0,5s sau khi dứt câu, chỉ nâng khi lặng trên 0,7s.

## SFX

Bộ tiếng Kenney (CC0) nằm sẵn trong `assets/sfx/`: click, click-btn, pop, tick, marker, confirm, error, thud, switch, whoosh-in, whoosh-out. `compose.py` tự gắn theo khối (bảng trong `storyboard.md`), mức 0,16–0,25, mỗi tiếng cách nhau ít nhất 0,28s và tự chia ra 3 track để không đè nhau. SFX là để nhấn nhịp, không phải để trang trí: thấy dày thì giảm `sfx_gain` hoặc đặt `"sfx": "off"` rồi tự liệt kê ít hơn trong cảnh.

## Độ to cuối cùng

Sau render: `python -I scripts/footage.py loudness output/<tên>.mp4 --out output/<tên>-final.mp4 --target -14`. Reels/TikTok/Shorts nhắm −14 LUFS, đỉnh không quá −1 dBTP. Lệnh chỉ chỉnh tiếng (`-c:v copy`), không render lại hình.
