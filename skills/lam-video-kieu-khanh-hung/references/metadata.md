# Thông tin đăng (`output/metadata.json`)

`python -I scripts/footage.py metadata init --project <dự án>` tạo một khối cho mỗi nền tảng trong `platforms` của kênh. Điền xong chạy `metadata check` tới khi `problems` rỗng.

| Trường | Cách viết |
|---|---|
| `title` | Facebook Reels, YouTube Shorts. Nói kết quả hoặc nỗi khổ, có con số nếu footage có ("Chọn 11 video, bấm gửi là hết việc"). YouTube tối đa 100 ký tự. TikTok không có tiêu đề riêng. |
| `caption` | 3–5 câu ngắn, giọng của người nói (theo `persona`): câu 1 nhắc lại móc câu, giữa tóm 2–3 ý của video, cuối là kêu gọi theo `cta` của kênh. Ít nhất 120 ký tự. Có thể xuống dòng. Video mẫu dùng đúng kiểu này: mỗi dòng một ý, không hashtag lẫn trong câu. |
| `hashtags` | 3–8 cái, không dấu, sát chủ đề (`#aiagent #tudonghoa #chushop`), không hashtag chung chung kiểu `#viral`. |
| `first_comment` | Link hoặc lời mời nhắn tin, nếu kênh cần. |

Không dùng từ trong `avoid` của kênh. Không hứa điều footage không cho thấy.
