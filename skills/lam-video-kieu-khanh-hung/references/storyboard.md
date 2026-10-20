# Storyboard (Cổng 5) và dựng (Cổng 6)

`work/storyboard.json` mô tả **hình** chạy trên **lời của bản cắt**. Giọng của bản cắt (`media/cut.mp4`) chạy liền từ đầu tới cuối; mỗi cảnh chỉ quyết định người xem thấy gì trong lúc đó. `python -I scripts/compose.py --project <dự án>` biến file này thành `index.html` của HyperFrames.

## Khung file

```json
{
  "version": 1,
  "music": {"src": "audio/nhac.mp3", "volume": 0.45, "duck": 0.12},
  "sfx": "auto",
  "auto_punch": true,
  "captions": true,
  "scenes": [ ... ]
}
```

| Khoá | Ý nghĩa |
|---|---|
| `music` | Nhạc nền **có giấy phép**: file trong dự án, tự lặp cho đủ dài, tự hạ xuống `duck` khi có lời, lên `volume` ở chỗ lặng và thẻ kết, tắt dần 1,5s ở cuối. `null` = không nhạc. Xem `am-thanh.md`. |
| `sfx` | `"auto"` (mặc định): tự gắn tiếng theo khối (xem bảng dưới), cách nhau ít nhất 0,28s. `"off"`: tắt. `sfx_gain`: nhân âm lượng SFX (mặc định 1). |
| `auto_punch` | Trong cảnh `source`, mỗi mối nối của bản cắt đổi cỡ khung 1.0 ↔ 1.1 để che giật hình. Tắt cho từng cảnh bằng `"auto_punch": false`. |
| `captions` | Bật/tắt phụ đề cả bài. Tắt riêng cảnh: `"captions": false`. Thẻ `end` tự tắt phụ đề. |

## Mốc thời gian

Mọi trường `start`, `end`, `at`, `until`, `strike`, `check`, `active_at`, `badge_at`, `title_at`… nhận:

| Viết | Nghĩa |
|---|---|
| `12.4` | giây tuyệt đối trên bản cắt |
| `"+0.6"` | 0,6s sau đầu cảnh |
| `"~bấm gửi"` | lúc bắt đầu nói "bấm gửi" (tìm trong cảnh trước, rồi từ đầu cảnh trở đi) |
| `"~bấm gửi+0.3"` / `"~bấm gửi-0.2"` | lệch so với lúc nói |
| `"~không có@2"` | lần nói thứ hai |
| `"c02w85"` | đúng một từ theo id |
| `"end"` | lúc hết lời bản cắt (dùng cho `start` của thẻ kết đầu tiên) |

**Neo bằng cụm từ là cách mặc định.** Đồ hoạ trong video mẫu luôn bật lên đúng chữ đang nói; đoán giây sẽ lệch ngay khi bản cắt thay đổi. Cụm từ phải đúng như trong `words_cut.json` (sau bảng sửa chữ), không phân biệt hoa thường và dấu câu. Không tìm thấy thì `compose.py` dừng và in lời của cảnh đó để sửa.

## Cảnh

Các cảnh nối liền nhau: cảnh đầu bắt đầu ở 0, mỗi cảnh có `start`, `end` mặc định là `start` của cảnh sau. Cảnh cuối phải phủ hết bản cắt; thẻ kết đặt `"start": "end"` và kéo dài quá lời (chỉ còn nhạc) bằng `"dur"`. Không viết mốc bằng giây tuyệt đối: cắt lại một lần là lệch.

```json
{"id": "s03", "view": "source", "start": "~mà không cần", "punch": 1.08,
 "overlays": [{"type": "headline", "kicker": "Tất cả mọi thứ", "title": "KHỎI LÀM", "at": "~không cần"}]}
```

| `view` | Thấy gì | Khoá riêng |
|---|---|---|
| `source` | hình của bản cắt (mặt người nói, b-roll có tiếng) | `punch` (cỡ khung, 1.0–1.25), `push` (phóng chậm tới cỡ này suốt cảnh), `focus` `{x,y}` tâm phóng, `blur` (px, cho cảnh mở đầu), `dim` (0–1, phủ tối), `enter: "blur"` |
| `broll` | clip khác (câm) phủ lên, lời vẫn chạy | `clip` + `from` (giây trong clip gốc), `speed`, `crop`, `punch`, `push`; hoặc `still` (ảnh) |
| `card` | thẻ đồ hoạ full màn hình, nền thương hiệu | `kicker`, `title` (xuống dòng bằng `|`), `title_at`, `title_size`, `widget`, `body_top`, `body_align: "top"` |
| `end` | thẻ kết | `kind: "brand"` (logo, tên, tagline, chip) hoặc `"cta"` (lấy `cta` của kênh; ghi đè được `kicker`, `title`, `offers`, `button`, `url`) |

Mọi cảnh có thêm `overlays` (lớp phủ), `captions`, `cap_y` (dời phụ đề khi đồ hoạ chiếm chỗ đó).

## Lớp phủ (`overlays`)

| `type` | Dùng khi | Khoá |
|---|---|---|
| `hook` | 1–3 giây đầu: chồng 2–3 dòng chữ to lên hình mờ | `lines: [{text, at, accent}]`; dòng `accent` to nhất, màu nhấn |
| `headline` | chốt ý trên mặt người nói hoặc b-roll | `kicker`, `title`, `at`, `y`, `shade` (phủ tối nửa trên, mặc định bật) |
| `pill` | gợi ý thao tác trên b-roll ("Bấm Gửi", "Chạm chọn clip") | `text`, `icon`, `tone: "dark" | "warm"`, `at`, `until`, `y` |
| `share` | mời chia sẻ, 1–2 lần mỗi video, ở đoạn người xem thấy "đúng nỗi khổ của mình" | `question`, `line` (mặc định `share_prompt` của kênh), `at`, `until`, `y` |
| `sticker` | nhãn cam nghiêng nhấn một chữ ("TẤT CẢ!", "MAX") | `text`, `x`, `y`, `rotate`, `size`, `tone: "brand"` |
| `nametag` | giới thiệu người nói ở cảnh mặt người | `name`, `sticker`, `sticker_at`, `avatar`, `y` |
| `tap` | vòng chạm ở chỗ ngón tay bấm trên b-roll | `x`, `y`, `at` (toạ độ trên khung 1080×1920) |
| `custom` | motion graphics tự vẽ phủ cả khung, dùng được trên cảnh quay lẫn thẻ (cảnh thẻ có thể bỏ `widget`, chỉ giữ `kicker`/`title`) | `html`, `js`, `anchors` như widget `custom`; `sfx: [{at, sfx}]` với `at` là tên mốc trong `anchors` hoặc mốc bình thường |

Khách thấy thẻ tĩnh là chán: mỗi cảnh nên có đồ hoạ chạy liên tục (số lăn, comment trôi, tia quét, pháo giấy, đồng hồ quay). Icon 3D: Fluent Emoji của Microsoft (MIT), tải `https://cdn.jsdelivr.net/gh/microsoft/fluentui-emoji@main/assets/<Tên>/3D/<ten>_3d.png` vào `assets/fluent/` của dự án và ghi vào `ledger.json`. Hiệu ứng mẫu: `npx hyperframes catalog --query "<mô tả bằng tiếng Anh>"`.

`until` làm lớp phủ mờ đi trước khi hết cảnh.

## Đồ hoạ trong thẻ (`widget`)

| `type` | Hình | Khoá chính |
|---|---|---|
| `list` | bảng (trắng hoặc tối) các dòng icon + chữ; gạch từng dòng hoặc tick xanh theo lời; đóng dấu cuối | `panel: "light" | "dark"`, `label`, `items: [{icon, text, at, strike, check}]`, `stamp: {text, at}` |
| `steps` | chuỗi 2–5 ô việc nối nhau (việc máy làm thay, các bước quy trình) | `label`, `label_icon`, `items: [{icon, text, at}]` |
| `bars` | thanh chạy lên giá trị, nhãn MAX bật | `items: [{label, value 0–1, at, dur, tag, tag_at}]` |
| `chat` | hội thoại: người dùng bên phải, máy bên trái (logo nền tảng đi kèm), nút mic | `header {title, sub}`, `items: [{from: "user" | "bot", text, at, platforms}]`, `mic`, `mic_label` |
| `counter` | con số lớn đếm lên | `value`, `from`, `prefix`, `suffix`, `at`, `dur`, `label`, `sub` |
| `hub` | sơ đồ 3 tính năng quanh logo/avatar; sáng một ô | `items` (đúng 3: trái, dưới (to), phải) `[{icon, title, sub, badge, badge_at}]`, `active` (0–2), `active_at`, `center` |
| `cross` | gạch chéo cách cũ, hiện cách mới ("không cần gõ phím" → mic) | `icon`, `label`, `cross_at`, `then: {icon, label, at}` |
| `menu` | bảng số liệu, số đếm từ 0 | `title`, `action`, `items: [{icon, label, value, at, dur}]` |
| `grid` | lưới thumbnail, chọn từng ô có số thứ tự, thanh đếm + nút Gửi | `cols`, `thumbs` hoặc `thumbs_from: {clip, from, to}` + `count`, `picks: [{cell, at}]`, `footer: {label: "{n} video", sub, button, button_at}` |
| `image` | ảnh chụp thật trong khung bo góc | `src`, `at` |
| `quote` | một câu trích lớn | `text`, `who`, `at` |
| `custom` | đồ hoạ riêng cho cảnh này | `html` (đoạn HTML trong dự án), `js` (thân hàm nhận `tl`, `T0`, `A` = các mốc trong `anchors`, `ROOT`), `anchors: {"ten": "~cụm từ"}` |

Icon là tên file trong `assets/icons/` (Lucide): video, scissors, captions, calendar, send, mic, lightbulb, check, share-2, x, keyboard, chart-column, bell, sparkles, user, play, upload, clock, zap, message-circle, bot, workflow, file-text, image, settings, smartphone, trending-up, shopping-cart, phone, mail, list-checks, layout-dashboard, rocket, wand-sparkles, monitor, hand, thumbs-up, heart, eye, dollar-sign, credit-card, gift, star, target, users, globe, lock, link, search, refresh-cw, arrow-right, circle-check, triangle-alert, circle-x, hourglass, coffee, moon, brain, store, package, truck, receipt, calculator. Logo nền tảng trong `chat.platforms`: facebook, messenger, zalo, tiktok, youtube, instagram, gmail, googlesheets, n8n, claude, openai, shopee.

`custom` dùng khi không khối nào kể được ý đó. Viết bằng biến màu `var(--accent)`, `var(--warm-strong)`… và font Lexend; mọi tween đặt trên `tl` ở giây tuyệt đối (`T0 + …` hoặc `A.ten`), không dùng `Date.now()`, `Math.random()` hay mạng. Đọc `/hyperframes-core` trước khi viết.

## SFX tự gắn

| Khi | Tiếng |
|---|---|
| vào thẻ đồ hoạ từ hình quay | whoosh-in |
| dòng hook thường / dòng hook nhấn | pop / thud |
| viên thuốc | click |
| thẻ chia sẻ, nhãn cam, bong bóng người dùng | pop |
| dòng danh sách, ô bước, số đếm menu, chọn ô lưới, máy trả lời | tick |
| gạch dòng / tick xanh / gạch chéo | marker / confirm / error |
| sáng ô hub | switch |
| con số đếm xong, đóng dấu | thud |
| vòng chạm, nút CTA | click-btn |
| thẻ thương hiệu | whoosh-out |

## Quy tắc chọn hình (rút từ video mẫu)

1. **Tỷ lệ**: khoảng 50–60% thời lượng là thẻ đồ hoạ, 25–35% b-roll, 10–20% mặt người nói. `compose.py` in tỷ lệ sau mỗi lần dựng.
2. **Mỗi ý giải thích → một thẻ; mỗi câu chốt hoặc cảm xúc → mặt người nói** (kèm `headline` hoặc `sticker`).
3. **B-roll thao tác thì luôn có `pill`** nói đang bấm gì; thao tác đó khó nhìn trên điện thoại thì cảnh sau là thẻ vẽ lại nó (`grid`, `chat`, `menu`…), dùng đúng chữ và số thấy trong footage.
4. **Không có hình đứng yên quá 2 giây**: trong thẻ dài, cứ 1–2 giây phải có một thứ mới (dòng mới, gạch, số đếm, nhãn). Không cảnh nào quá 9 giây (`compose.py` cảnh báo).
5. **Video trên 60 giây** có `hub` làm mục lục, quay lại ít nhất 2 lần với `active` khác nhau.
6. **Mở đầu**: cảnh `source` có `blur` 10–14 + lớp `hook` 2–3 dòng, dòng cuối `accent`. Không quá 3 giây.
7. **Kết**: `end` brand 2–3 giây rồi `end` cta 3–4 giây. Câu CTA lấy từ `cta` của kênh.
8. **`share`** 1–2 lần, đặt ở lúc người xem thấy việc tay nhàm chán (thường ngay sau thẻ "gạch hết").
9. **Không vẽ lại logo thương hiệu, không bịa màn hình sản phẩm.** Vẽ sơ đồ giao diện được, miễn chỉ gồm chữ, số, nút có thật trong footage. Logo thật lấy từ `assets/platforms` hoặc từ trang chính thức.

## Trình bày storyboard cho người dùng (Cổng 5)

Bảng: id, giây đầu–cuối, view, lời trong cảnh (cột `words` của `work/compose_report.json`), hình gì, lớp phủ gì neo vào chữ nào. Cuối bảng ghi tỷ lệ view và cảnh dài nhất. Chạy `compose.py` một lần trước khi trình bày để bắt mốc sai.

## Dựng và xem (Cổng 6)

1. `python -I scripts/compose.py --project <dự án>` → in tổng thời lượng, tỷ lệ view, số phụ đề, số SFX.
2. Kiểm hợp đồng: `cd <dự án> && npx -y hyperframes@0.8.163 lint`. Hai loại cảnh báo luôn có và bỏ qua được: `nested_structure_needs_subcomposition`, `timeline_track_too_dense` (chỉ ảnh hưởng cách Studio hiện timeline). Mọi **lỗi** phải sửa.
3. Đẩy lên VPS: `python -I scripts/footage.py vps push --project <dự án>`, rồi `vps run --project <dự án> -- npx hyperframes check`. `check` phải qua: runtime 0, bố cục 0, tương phản đạt hết.
4. Chụp khung: `vps run ... -- npx hyperframes snapshot --at <giữa mỗi cảnh, phẩy ngăn cách>`; `vps pull` tấm `contact-sheet*.jpg` về và **tự xem**: dấu tiếng Việt trên chữ hoa, chữ tràn, phụ đề che đồ hoạ, logo méo, khối nào chưa hiện. Chỗ nghi ngờ thì cắt phóng to (`ffmpeg -vf crop=…`).
5. Gửi người dùng tấm khung hình (và link `npx hyperframes preview` nếu họ muốn xem chạy). Sửa theo góp ý, lặp lại từ bước 1.
