# Xử lý lỗi khi setup Hermes trên VPS

| Dấu hiệu | Nguyên nhân | Cách sửa |
|---|---|---|
| `TramAgent key sai, da xoa hoac dang tat (401)` | Key chép thiếu, đã đổi/xoá hoặc đang tạm tắt trên tramagent.com | Lấy lại key ở tramagent.com/ai/keys, sửa `TRAMAGENT_API_KEY` |
| `key chua them model deepseek-v4.1-flash` hoặc bot báo `MODEL_NOT_FOUND` | Chưa thêm model vào key TramAgent | Trang model `deepseek-v4.1-flash` trên tramagent.com → Thêm vào key → chọn đúng key |
| Bot TramAgent báo lỗi `402` / `BALANCE_EXHAUSTED` | Hết số dư TramAgent | Nạp tiền ở tramagent.com/nap-tien, bot chạy lại ngay, không cần restart |
| Bot báo nguồn đổi giá / model tạm dừng | Nguồn TramAgent đổi giá, model trên key bị tạm dừng | Trang API Keys → **Đồng ý giá mới** |
| `HTTP 400: The '<model>' model is not supported when using Codex with a ChatGPT account` | ChatGPT bỏ model đó khỏi gói của khách, bot vẫn đặt cứng model cũ | `bash scripts/model-chatgpt.sh <env>` để xem model còn dùng được, rồi chạy lại kèm tên model mới |
| `Encountered invalidated oauth token` hoặc `No Codex credentials stored` | Đăng nhập ChatGPT trên VPS hết hiệu lực | Khách đăng nhập lại: `hermes auth add openai-codex --type oauth`, hoặc chuyển sang TramAgent |
| `OpenRouter key sai hoac het han` | Key gõ sai / bị thu hồi / hết hạn mức | Nhờ người dùng tạo key mới ở openrouter.ai/keys |
| `Telegram bot token sai` | Token sai hoặc đã `/revoke` | Lấy token mới từ @BotFather |
| `model ... khong ton tai` | OpenRouter đổi tên model | Xem `curl -s https://openrouter.ai/api/v1/models`, chọn id mới, sửa `CHAT_MODEL`/`IMAGE_MODEL` |
| `ssh-copy-id that bai` | Sai mật khẩu, VPS tắt đăng nhập mật khẩu, sai port | Kiểm tra lại với nhà cung cấp VPS; thử `VPS_PORT` |
| Gateway `activating (auto-restart)`, mã thoát `75` | Một gateway tạm (`gateway run --quiet --idle-exit`, do `hermes chat` sinh ra) đang giữ lock | `pkill -f "gateway run --quiet --idle-exit"; systemctl --user restart hermes-gateway`. Script đã tự làm việc này |
| Log có `Conflict` / bot lúc trả lời lúc không | Cùng token bot đang chạy ở máy khác | Mỗi VPS một bot. Dừng gateway ở máy kia hoặc dùng bot khác |
| `Blocked unauthorized user <id>` | ID chưa có trong `TELEGRAM_ALLOWED_USERS` | Thêm vào `CUSTOMER_TELEGRAM_IDS`, chạy lại setup, nhờ họ nhắn lại |
| Zernio `check` lỗi 401 | Key Zernio sai | Key mới ở Zernio |
| Zernio thấy 0 tài khoản quảng cáo | Khách chưa kết nối Meta Ads trong Zernio hoặc chưa chọn tài khoản | Hướng dẫn khách kết nối trong Zernio, chạy lại setup |
| Cảnh báo `cua-driver was not installed: libXi.so.6` khi cài | Công cụ điều khiển desktop, VPS không có màn hình | Bỏ qua, không ảnh hưởng bot Telegram |
| Ảnh tạo xong nhưng không gửi được | Model ảnh lỗi/hết hạn mức | `grep image_generate ~/.hermes/logs/agent.log | tail`; đổi `IMAGE_MODEL` |
| `bash: line N: set: pipefail: invalid option name` | File `.sh` bị đổi sang CRLF khi clone trên Windows | Clone lại với `git -c core.autocrlf=false` (repo đã có `.gitattributes`); setup.sh cũng tự bỏ `
` |
| `ssh-copy-id that bai` nhưng mật khẩu đúng (Git Bash/Windows) | `sshpass` trên Windows không ổn định | Cài paramiko (`py -m pip install paramiko`), chạy lại: setup.sh tự dùng paramiko. Hoặc `py scripts/install-key.py <khach.env>` |
| `can paramiko ... hoac sshpass` | Máy vận hành thiếu cả hai | `py -m pip install paramiko` (Windows) hoặc `pip install paramiko` / `apt install sshpass` |
| Khách chê bot nhắn nhiều tin quá | Mặc định của skill là vừa làm vừa nhắn | Đặt `TELEGRAM_QUIET=1` trong file env, chạy lại setup |
| Bot (DeepSeek) im lặng nhiều phút rồi gửi một cục dù `TELEGRAM_QUIET=0` | `SOUL.md` thiếu khối `<!-- NHAN-GIUA-CHUNG -->` (cài trước 0.5.1), còn câu "no narrating tool calls" của Hermes | Chạy lại setup. Kiểm: `grep -c NHAN-GIUA-CHUNG ~/.hermes/SOUL.md` ra 1 |
| Bot im lặng rồi gửi một cục | VPS đang ở chế độ im lặng (`TELEGRAM_QUIET=1`, mặc định của bản trước 0.4.0) | Đặt `TELEGRAM_QUIET=0` trong file env, chạy lại setup, gửi `/new` cho bot |
| `LOI: HTTPS chua len` | Cổng 80/443 chưa mở ở firewall nhà cung cấp VPS, hoặc DNS sslip.io chưa phân giải | Mở 80/443; `docker logs caddy`; thử lại sau 1–2 phút |
| `LOI: khong dang nhap duoc admin Open WebUI` | Volume `open-webui` có sẵn admin khác (cài lần trước) | `docker rm -f open-webui; docker volume rm open-webui` rồi chạy lại (mất lịch sử chat) |
| Open WebUI không thấy model `hermes-agent` | Khoá API server lệch | Chạy lại setup (script đồng bộ `API_SERVER_KEY` vào cả hai) |
| `git is required` / `LOI: cai Hermes that bai` trên AlmaLinux, Rocky, CentOS | VPS tối giản chưa có `git` | Từ bản 0.2.1 `remote.sh` tự cài `git`, `curl`, `python3` bằng `apt`/`dnf`/`yum`. Bản cũ: `ssh <vps> 'dnf install -y git curl tar xz'` rồi chạy lại |
| `LOI: cai goi can thiet that bai` | Mạng VPS không tới kho gói, hoặc `dnf`/`apt` đang bị khoá | `cat /tmp/prereq-install.log` trên VPS; đợi tiến trình cập nhật tự động xong rồi chạy lại |
| `Unauthorized user: <uid> on zalo` trong gateway.log | uid chưa có trong `ZALO_ALLOWED_USERS` (Hermes mặc định chặn người lạ) | Thêm uid vào `CUSTOMER_ZALO_IDS`, chạy lại; người đó nhắn lại |
| Zalo `health` có `sessionDead:true`, `code=1006` rồi `cookie login failed` | Zalo huỷ phiên: nick phụ mở Zalo Web/PC ở nơi khác, hoặc đăng nhập 2 lần liên tiếp | Đăng xuất Zalo Web/PC của nick phụ, chạy lại setup (`ZALO=1`) để lấy QR mới |
| Người dùng nói đã quét nhưng không vào, log toàn `QR expired; regenerating` | Quét trúng QR cũ, hoặc 2 tiến trình cùng ghi `qr.png` (`login.mjs` chạy chồng service) | `pkill -f "hermes-zalo-plugin/(install\|login).mjs"; systemctl --user restart com.hermes.zaloplugin`, gửi QR mới. Script từ 0.3.0 đã tự làm |
| `Zalo plugin is running but not logged in` khi gateway khởi động | Bridge chưa đăng nhập / đang chờ quét | Quét QR; gateway tự thử lại mỗi phút, hoặc `systemctl --user restart hermes-gateway` |
| Bot Zalo không trả lời, log chỉ có `Zalo inbound: uid=...`, không có `Unauthorized` | uid người nhắn chưa có trong `ZALO_ALLOWED_USERS`: plugin bỏ qua im lặng. Hay gặp nhất khi chép uid từ VPS khác (uid tương đối theo từng nick phụ) | `bash scripts/zalo-allow.sh <env>` để xem uid thật, rồi `bash scripts/zalo-allow.sh <env> <uid>`; người đó nhắn lại |
| Người lạ nhắn vào nick phụ bị bot trả lời bằng mã ghép nối (pairing code) | `ZALO_ALLOWED_USERS` trống (cài trước 0.10.1 mà chưa có số được nhắn): plugin cho mọi tin đi qua | `bash scripts/zalo-allow.sh <env> <uid>` để thêm người thật, và `hermes config set unauthorized_dm_behavior ignore` rồi restart gateway |
| Bot im trong nhóm Zalo | `ZALO_GROUP_MODE=mention` mà không @tag/reply, hoặc người tag chưa có trong danh sách | @tag đúng nick phụ; thêm uid người đó |
| (máy vận hành, Git Bash) tải file từ VPS báo không có file dù có | Git Bash đổi `/root/...` thành `C:/Program Files/Git/root/...` | Thêm `MSYS_NO_PATHCONV=1` trước lệnh, hoặc dùng đường dẫn tương đối (`.hermes-zalo/qr.png`) như setup.sh |
| `CANH BAO: khong tra duoc uid cho so ...` | Sai SĐT, người đó tắt tìm kiếm qua SĐT, hoặc Zalo giới hạn tra cứu | Nhờ họ nhắn nick phụ, lấy uid bằng `zalo-allow.sh` |
| Bot Zalo có trả lời nhưng nói "không có quyền / chưa kết nối", không đọc skill, hoặc gọi tool `zalo_*` cho việc Facebook, trong khi Zernio vẫn kết nối tốt | Kênh Zalo chưa bật `skills`, `terminal` (cài trước 0.6.2) | Kiểm: `hermes tools list --platform zalo`. Chạy lại setup, hoặc `hermes tools enable --platform zalo skills terminal file web memory todo clarify` rồi restart gateway. Sau đó gõ `/new` trong Zalo để bỏ câu trả lời sai cũ |
| Công cụ Zalo đã bật đủ mà bot vẫn gọi tool `zalo_marketing_settings`, `zalo_campaign_sync`... | Plugin cũ `zalo-personal-platform` (không do skill này cài) còn trong `plugins.enabled` | Khách không dùng plugin đó nữa thì gỡ nó khỏi `plugins.enabled` trong `config.yaml`, restart gateway |
| Đã đặt `session_reset` mà bot không tự làm mới cuộc trò chuyện; log có `session_reset.mode: idle is no longer applied` | Hermes từ v2026.9.11 bỏ tính năng này khỏi lõi, thiếu plugin | `hermes plugins install hermes-session-reset-policy --enable` rồi restart gateway |
| Khách nói bot "quên" việc đang bàn | Hơn `SESSION_IDLE_MINUTES` phút không nhắn nên bot đã mở cuộc trò chuyện mới | Tăng `SESSION_IDLE_MINUTES` rồi chạy lại setup, hoặc bật `carry_over` (mục "Tự làm mới cuộc trò chuyện" trong `SKILL.md`) |
