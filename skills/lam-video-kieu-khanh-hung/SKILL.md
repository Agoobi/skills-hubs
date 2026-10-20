---
name: lam-video-kieu-khanh-hung
description: Dựng footage thô thành reel kiểu Khánh Hùng Academy.
version: 0.1.0
author: Agoobi
license: MIT
metadata:
  hermes:
    category: coquifly
    tags: [video, reels, tiktok, footage, hyperframes, vietnamese]
---

# lam-video-kieu-khanh-hung

Biến **footage thô** (clip quay điện thoại, người nói trước camera, b-roll tay bấm app, quay màn hình) thành reel dọc 1080×1920 theo kiểu dựng của Khánh Hùng Academy:

- giữ giọng thật của người quay, cắt sát không còn khoảng chết;
- khoảng nửa thời lượng là thẻ đồ hoạ bật lên đúng chữ đang nói;
- b-roll có viên thuốc gợi ý; mặt người nói xuất hiện ở các câu chốt;
- phụ đề viên thuốc, thẻ mời chia sẻ, mục lục lặp lại;
- kết bằng thẻ thương hiệu và thẻ kêu gọi.

Màu, chữ và logo theo kênh, mặc định là nhận diện của aiagentvn.com. Dựng bằng HyperFrames, render trên VPS.

Dùng skill này khi người dùng gửi clip quay sẵn (file, thư mục hoặc link) và muốn "edit lại như video mẫu", "dựng reel từ mấy clip này", "làm video kiểu Khánh Hùng", hoặc gửi link một reel và nói "làm video như vầy từ footage của tôi". Nếu không có footage mà phải làm video từ đầu bằng giọng đọc máy thì dùng skill `lam-video-kieu-metics-media`.

## Nguồn phong cách

Phỏng theo cách dựng của reel https://www.facebook.com/reel/1873953566973330 (trang Khánh Hùng Academy, 14/10/2026), được tải về và mổ từng giây ngày 17/10/2026. Số đo và lý do kiểu này giữ người xem nằm trong `references/phan-tich-phong-cach.md`. Skill chỉ học cách dựng. Nó không dùng lại hình, avatar, giọng, nhạc hay lời của trang đó, và không có liên kết nào với Khánh Hùng Academy.

## Quy tắc không được phá

1. **Mỗi cổng dừng lại chờ người dùng duyệt**, trừ khi người dùng nói rõ "autopilot" (xem mục Chế độ autopilot). Các quy tắc 2–6 giữ nguyên ở mọi chế độ.
2. **Giọng là giọng thật trong footage.** Không thay bằng giọng máy, không lồng giọng đọc lên lời thật. VieNeu chỉ để vá câu thiếu, phải hỏi trước và báo rõ câu nào là giọng máy (`references/am-thanh.md`).
3. **Không đổi nghĩa lời người nói.** Cắt ghép chỉ để gọn. Câu ghép từ hai chỗ phải giữ nguyên ý và được kể lại cho người dùng. Không bịa phụ đề cho đoạn nghe không ra; hỏi người dùng.
4. **Không tự vẽ logo, không bịa màn hình sản phẩm.** Được vẽ lại giao diện thành sơ đồ, nhưng chỉ bằng chữ, số, nút có thật trong footage. Logo là file chính thức. Nhạc phải có giấy phép rõ ràng, không có thì không chèn.
5. **Không in key ra chat.** Không đẩy footage gốc lên VPS (chỉ đẩy phần cần để render). Không xoá gì trên VPS ngoài thư mục dự án của skill này.
6. **Không đăng video.** Skill kết thúc ở file mp4 và `metadata.json`. Người dùng tự đăng.

## Cài đặt (một lần)

Chạy từ thư mục skill: `python -I scripts/footage.py <lệnh>` (Python 3.10+, chỉ thư viện chuẩn).

1. Copy `settings.example.json` thành `settings.json`. Điền `vieneu.keys_file`, kiểm `vps.host`, khai báo kênh (`references/settings-schema.md`).
2. Máy cần `ffmpeg`, `ffprobe`, `node` ≥ 22, `yt-dlp` (`pip install yt-dlp`), `ssh` vào VPS.
3. Chép lời: `python -I scripts/footage.py setup-asr --python <python.exe 3.10–3.13 của python.org>` tạo `.venv-asr/` có faster-whisper. Lần chép đầu sẽ tải model `large-v3-turbo` (~1,6 GB).
4. `python -I scripts/footage.py check --online`. Sửa hết mục trong `problems` trước khi làm video.

## Quy trình (các cổng)

Đầu mỗi video: `channels` và `check --online`.

**Cổng 1: kênh, mục tiêu, nguồn.**
Hỏi gọn trong một lượt: kênh nào; video nói về gì, người xem cần nhớ điều gì; footage ở đâu (thư mục, file, link); có video mẫu khác không; có nhạc có giấy phép không. Rồi:
- `init "<tên video>" --channel <alias>` tạo `tmp/<kênh>/<slug>/` và in đường dẫn.
- Footage: `add <thư mục hoặc file…> --project <dự án>`, hoặc `fetch <link> --project <dự án>` (yt-dlp, tải được Facebook, TikTok, YouTube, Drive công khai).
- Video mẫu mới (nếu có): `fetch <link> --project <dự án> --ref`, rồi `study --project <dự án>` (tấm khung hình mỗi giây, điểm cắt, lời, tốc độ nói). Xem tấm khung hình, ghi điểm khác với `phan-tich-phong-cach.md` vào `project.md`.

**Cổng 2: đọc footage.**
Đọc `references/cat-footage.md`.
1. `probe`: đo từng clip (dài, khung, có tiếng không, độ to), đặt id `c01`, `c02`…
2. `transcribe`: chép lời từng từ, có cache.
3. `takes`: gói lời thành `work/takes.md`.
4. `sheet --clip cXX --n 8` cho mỗi clip, để biết clip nào là mặt người nói, b-roll điện thoại, quay màn hình hay câm.
5. Ghi bảng sửa chữ (`work/corrections.json`) cho chỗ whisper nghe sai, rồi chạy lại `takes`.

Trình bày: bảng clip (id, dài, loại hình, nội dung một dòng), các ý chính nói được trong footage, chỗ nghe không ra. Người dùng xác nhận đúng nội dung và chọn ý giữ.

**Cổng 3: bản cắt.**
Viết `work/edl.json` theo `references/cat-footage.md`: mở bằng kết quả, bỏ lần nói lại, nói lặp và chỗ chết. Trình bày bảng đoạn và lời giữ lại, tổng thời lượng, tốc độ âm tiết/giây, những gì đã bỏ. Duyệt xong thì chạy `cut`: ra `media/cut.mp4`, `work/cut_map.json`, `work/words_cut.json`. Xem `sheet --cut --n 12`. Cần câu vá VieNeu thì hỏi câu chữ, tạo bằng `voice tts` (`references/am-thanh.md`), thêm vào EDL, rồi `cut` lại.

**Cổng 4: phụ đề.**
`captions` chia lời bản cắt thành cụm 2–6 chữ (`work/captions.json`). Đọc lại toàn bộ; sửa chính tả bằng bảng sửa chữ rồi `cut` + `captions` lại, hoặc sửa thẳng trường `text` (giữ `start`/`end`). Gửi danh sách phụ đề cho người dùng.

**Cổng 5: storyboard.**
Đọc `references/storyboard.md` và `references/nhan-dien.md`. Viết `work/storyboard.json`: chia lời thành cảnh `source`/`broll`/`card`/`end`, chọn lớp phủ và widget, neo mọi mốc vào cụm từ (`"~bấm gửi"`). Chạy `python -I scripts/compose.py --project <dự án>` một lần để bắt mốc sai. Trình bày bảng cảnh (giây, view, lời, hình, neo vào chữ nào), tỷ lệ view, nhạc dùng bài nào. Người dùng duyệt trước khi dựng thật.

**Cổng 6: dựng và xem.**
Làm theo mục "Dựng và xem" của `references/storyboard.md`:
1. `compose.py` rồi `lint`.
2. `vps push`, rồi `vps run -- npx hyperframes check` tới khi sạch.
3. `snapshot` giữa mỗi cảnh, kéo tấm khung hình về, **tự xem** từng khung: dấu tiếng Việt, chữ tràn, phụ đề che đồ hoạ.
4. Gửi người dùng tấm khung hình. Sửa theo góp ý.

**Cổng 7: render và kiểm cuối.**
Người dùng đồng ý thì render trên VPS, kéo về, chuẩn độ to −14 LUFS, `verify`. Chạy hết danh sách trong `references/kiem-tra.md` và báo từng mục. Rồi `metadata init`, điền theo `references/metadata.md`, `metadata check` tới khi sạch.

**Bàn giao.** Gửi:
- đường dẫn `output/<tên>-final.mp4`, thời lượng, kênh;
- `output/metadata.json` và tóm tắt tiêu đề, caption từng nền tảng;
- bảng: đoạn đã bỏ khỏi footage, chữ đã sửa, câu VieNeu (nếu có), nhạc và giấy phép.

Nhắc người dùng tự xem lại và tự đăng. Ghi tóm tắt phiên vào `project.md` (đã làm gì, quyết định gì, còn gì dở).

## Chế độ autopilot

Bật khi người dùng nhắc tới **"autopilot"** (hoặc nói rõ "chạy một mạch", "không cần hỏi", "tự làm hết"). Chỉ câu "tiếp đi" thì không bật: đó là duyệt cổng hiện tại. Chỉ áp dụng cho video đang làm.

Khi bật, chạy liền từ Cổng 1 tới Bàn giao. Mỗi cổng vẫn làm đủ việc và ghi đủ file; chỉ bỏ bước chờ. Chỗ cần người dùng chọn thì tự quyết theo bảng dưới và **ghi quyết định kèm lý do** vào `project.md`:

| Cổng | Bình thường hỏi | Autopilot tự quyết |
|---|---|---|
| 1 | kênh, mục tiêu, nhạc | Lấy từ yêu cầu; thiếu thì `default_channel`; không có nhạc có giấy phép thì `"music": null` |
| 2 | xác nhận nội dung | Giữ mọi ý nói rõ; chỗ nghe không ra thì cắt bỏ, không đoán |
| 3 | duyệt bản cắt | Cắt theo quy tắc trong `cat-footage.md`, nhắm 45–90 giây; **không tạo câu VieNeu** |
| 4 | duyệt phụ đề | Tự đọc soát, sửa bằng bảng sửa chữ |
| 5–6 | duyệt storyboard, khung hình | Tự xem tấm khung hình, sửa tới khi `check` sạch và không còn lỗi nhìn thấy |
| 7 | đồng ý render | Render, chạy hết danh sách kiểm, điền metadata |

Autopilot **vẫn dừng** khi:
- `check` báo lỗi công cụ, VPS không vào được và máy này không render nổi;
- footage gần như không có lời dùng được;
- lộ dữ liệu riêng tư không che được;
- `verify` dưới 0,85 sau 3 vòng sửa.

Khi dừng, nói rõ đang ở cổng nào và cần gì.

## Thư mục video

```
<thư mục skill>/tmp/<kênh>/<slug>/
├── project.json         kênh, khung, đường dẫn xuất
├── project.md           nhật ký quyết định từng phiên
├── source/              footage gốc (không đẩy lên VPS)
├── ref/                 video mẫu (nếu có)
├── work/
│   ├── inventory.json   probe: từng clip
│   ├── asr/             lời từng clip (cache)
│   ├── takes.md         lời gói để đọc
│   ├── corrections.json bảng sửa chữ của video
│   ├── edl.json         bản cắt
│   ├── cut_map.json     đoạn nào nằm đâu trên bản cắt
│   ├── words_cut.json   lời bản cắt kèm mốc
│   ├── captions.json    phụ đề
│   ├── storyboard.json  cảnh, lớp phủ, widget
│   └── compose_report.json, sheets/, verify/
├── media/               cut.mp4, b-roll đã cắt, nhạc đã khớp
├── audio/               nhạc gốc, câu VieNeu
├── assets/              font, css, gsap, icon, sfx, logo, ledger.json
├── index.html           bản dựng HyperFrames (compose.py sinh ra)
└── output/              mp4, metadata.json
```

`tmp/` bị `.gitignore`. Người dùng chỉ cần thư mục `output/`.

## Sửa video đã làm

- Đổi đoạn cắt: sửa `edl.json`, rồi chạy lại `cut`, `captions`, `compose.py`. Mốc neo bằng cụm từ tự đi theo; mốc bằng giây phải sửa tay.
- Đổi hình: sửa `storyboard.json`, rồi `compose.py`.
- Đổi màu kênh: sửa `brand` trong `settings.json`, rồi `compose.py`.

Mọi thay đổi vẫn qua `check` và tấm khung hình trước khi render lại.

## Tài liệu

| File | Đọc khi |
|---|---|
| `references/phan-tich-phong-cach.md` | Lần đầu dùng skill; khi cần giải thích vì sao dựng như vậy |
| `references/cat-footage.md` | Cổng 2–3 |
| `references/storyboard.md` | Cổng 5–6 |
| `references/nhan-dien.md` | Cổng 5–6, khi thêm kênh hoặc đổi màu |
| `references/am-thanh.md` | Cổng 3 (câu vá), 5 (nhạc), 7 (độ to) |
| `references/kiem-tra.md` | Cổng 7 |
| `references/metadata.md` | Cổng 7 |
| `references/settings-schema.md` | Cài đặt, thêm kênh |
