---
name: setup-hermes-vps
description: Cài Hermes lên VPS khách: model qua TramAgent ("setup tramagent", DeepSeek V4.1 Flash) hoặc OpenRouter, Telegram (vừa làm vừa nhắn) và/hoặc Zalo cá nhân (nick phụ, quét QR), Zernio, crawl quảng cáo Meta, Open WebUI.
version: 0.10.1
author: Agoobi
license: MIT
metadata:
  hermes:
    category: coquifly
    tags: [hermes, vps, setup, telegram, zalo, tramagent, openrouter, zernio, crawl-meta-ads, onboarding, vietnamese]
---

# setup-hermes-vps

Bàn giao một con bot Hermes cho khách trên VPS riêng của khách, chỉ bằng một lệnh: cài SSH key → cài Hermes Agent → model qua **TramAgent** (`deepseek-v4.1-flash`) hoặc OpenRouter (chat + tạo ảnh) → bot Telegram chạy nền 24/7 chỉ cho đúng người dùng → bot **vừa làm vừa nhắn** (có tin giữa chừng), có thể đổi sang chỉ gửi một tin kết quả → cài skill từ hub (mặc định `chay-quang-cao-facebook` qua Zernio; có key Crawl API thì thêm `crawl-meta-ads`) → (tuỳ chọn `ZALO=1`) gắn **Zalo cá nhân** của khách (nick phụ) qua `hermes-zalo-plugin`, gửi QR cho người dùng quét → cài **Open WebUI** có HTTPS tại `https://<ip-gạch-ngang>.sslip.io` → kiểm tra thật rồi báo kết quả.

Dùng khi người dùng nói "setup hermes cho khách", "cài bot lên VPS", "bàn giao bot", đưa IP VPS + key, "setup zalo cá nhân", "khách có nick phụ Zalo", hoặc muốn thêm/bớt Telegram ID / uid Zalo, đổi model, cập nhật skill trên một VPS đã cài, hay "cài skill crawl quảng cáo Meta / crawl ads đối thủ" cho bot.

**"setup tramagent"** nghĩa là: cài (hoặc chuyển) bot dùng model qua TramAgent, model `deepseek-v4.1-flash`, không dùng OpenRouter. Người dùng đưa key TramAgent `sk-...` thì điền vào `TRAMAGENT_API_KEY`, để trống `OPENROUTER_API_KEY` và `CHAT_MODEL`. Không đổi sang Claude Sonnet hay model khác trừ khi người dùng nói rõ. Xem mục "TramAgent" bên dưới.

## Quy tắc

1. **Bí mật không ra chat, không vào git.** Không in lại mật khẩu, key, token. Ghi vào file env của khách (`chmod 600`), script tự chuyển qua stdin của ssh.
2. **Telegram ID mặc định luôn có:** `6005640491`, `9227652557`. Script tự thêm, không bao giờ bỏ, kể cả khi người dùng chỉ đưa ID khách.
3. **Mỗi VPS một bot Telegram riêng.** Một token chạy ở hai nơi thì hai nơi giành tin nhắn của nhau. Nếu người dùng đưa token đã dùng cho khách khác thì cảnh báo trước.
4. **Chỉ báo "xong" khi script in `XONG`.** Lỗi thì báo nguyên văn dòng `LOI:` và cách sửa, không đoán.
5. Không đụng vào quảng cáo của khách: setup chỉ đọc (`check`, `accounts`), không tạo/bật camp.
6. **Zalo: không bao giờ chép uid giữa các VPS.** uid Zalo tương đối theo từng nick: cùng một người, nhìn từ hai nick phụ khác nhau là hai uid khác nhau (đã gặp: người vận hành là `407658771750743625` ở nick này, `1529073626665582316` ở nick khác, nên bot im lặng). Người được nhắn bot thì cho bằng **số điện thoại** (`CUSTOMER_ZALO_PHONES`, script tự tra uid qua chính nick phụ), hoặc lấy uid từ log của **chính VPS đó** bằng `zalo-allow.sh`.
7. **Zalo: chạy `setup.sh` ở chế độ nền** (Bash `run_in_background`) và đọc output khi có thông báo: mỗi dòng `ZALO_QR: <file>` mới là một QR mới, **gửi file ảnh đó cho người dùng ngay** (SendUserFile). QR ra trước khi cài Hermes, khoảng 1 phút sau khi chạy, và sống ~1–2 phút; bridge tự làm mới và script tự tải lại. Người dùng báo "đã quét" mà output chưa có `ZALO_SCANNED` thì chưa vào: không tin lời báo, xem `~/.hermes-zalo/bridge.log`.
8. **Không thử tốn tiền của khách.** Key là tiền của khách: mọi lượt gọi model, tạo ảnh, crawl đều trừ ví TramAgent / OpenRouter của khách. Setup chỉ dùng kiểm tra **miễn phí** (bảng dưới). Không tự chạy `hermes -z`, `hermes chat`, không nhờ bot tạo ảnh, không chạy `meta_crawl.py search|pages|company|ad|transcript|job-create` để "thử cho chắc". Người dùng nói rõ muốn thử thật thì báo giá trước, chạy **một** lượt rẻ nhất, rồi dừng.

### Kiểm tra miễn phí (đủ để báo "xong")

| Phần | Cách kiểm, không tốn tiền |
|---|---|
| Key TramAgent + model | `GET https://ai-gateway.tramagent.com/v1/models` có `deepseek-v4.1-flash` (và `gpt-image-2` nếu bật tạo ảnh) |
| Key Crawl API | `GET https://tramagent.com/api/crawl/v1/balance` trả 200, hoặc `meta_crawl.py balance` |
| Telegram | `getMe` |
| Cấu hình Hermes | `grep -A4 "^model:\|^image_gen:" ~/.hermes/config.yaml` đúng provider, model, `supports_vision` |
| Gateway, kênh | `systemctl is-active hermes-gateway`, log có `telegram connected` / `✓ zalo connected`, `curl -s 127.0.0.1:8787/health` có `loggedIn:true` |
| Model chạy thật | Đợi tin nhắn thật đầu tiên của khách rồi xem `grep "provider=custom" ~/.hermes/logs/agent.log \| tail -2`, không tự gửi tin thử |

Đã gặp (2026-12-19): agent tự thử chat, đọc ảnh, tạo ảnh `gpt-image-2` và crawl "cà phê" để "cho chắc", tốn gần 700 ₫ ví khách dù kiểm tra miễn phí ở trên đã đủ kết luận. Giá tham khảo để báo khi người dùng muốn thử: chat ~16 ₫/lượt, tạo ảnh `gpt-image-2` ~96–180 ₫/ảnh, crawl 150 ₫/trang.

## Đầu vào cần hỏi (gom một lượt)

| Biến | Bắt buộc | Ghi chú |
|---|---|---|
| `VPS_HOST` | có | IP VPS (Ubuntu 22.04/24.04 hoặc AlmaLinux/Rocky 9, ≥2 GB RAM; script tự cài git/curl/python3 nếu thiếu) |
| `VPS_USER` / `VPS_PORT` | không | mặc định `root` / `22` |
| `VPS_PASSWORD` | lần đầu | để cài SSH key; đã vào được bằng key thì bỏ trống |
| `TRAMAGENT_API_KEY` | một trong hai | key TramAgent `sk-...` (tramagent.com/ai/keys). Có key này thì dùng TramAgent, bỏ OpenRouter |
| `OPENROUTER_API_KEY` | một trong hai | `sk-or-v1-...`, chỉ khi không dùng TramAgent |
| `TELEGRAM_BOT_TOKEN` | có, trừ khi `ZALO=1` | bot riêng cho khách này (tạo qua @BotFather). Chỉ làm Zalo thì để trống |
| `CUSTOMER_TELEGRAM_IDS` | không | ID của khách, cách nhau dấu phẩy. Khách lấy ID qua @userinfobot |
| `ZERNIO_API_KEY` | có nếu cài skill quảng cáo | `sk_...`, khách đã kết nối Meta Ads trong Zernio |
| `ZERNIO_API_KEY_2` … `_9` | không | khách có nhiều tài khoản Zernio: mỗi tài khoản một key. Skill quảng cáo và skill viết bài tự đọc hết |
| `CHAT_MODEL` | không | mặc định `deepseek-v4.1-flash` (TramAgent) hoặc `deepseek/deepseek-v4.1-flash` (OpenRouter) |
| `IMAGE_MODEL` | không | mặc định `google/gemini-3.1-flash-lite-image` (model ảnh rẻ nhất). Chỉ dùng với OpenRouter |
| `TRAM_CRAWL_KEY` | không | key Crawl API TramAgent `tc_...` (tramagent.com/crawl/keys). Có thì tự cài skill `crawl-meta-ads` và `du-lieu-facebook-google`. Xem mục "Crawl quảng cáo Meta" |
| `SKILLS` | không | mặc định `chay-quang-cao-facebook`; id skill trong `manifest.json`, cách nhau dấu phẩy |
| `HUB_REF` | không | nhánh hub để lấy skill, mặc định `main`. Chỉ đổi khi thử skill ở nhánh PR chưa merge |
| `OPENWEBUI` | không | mặc định `1`: cài Open WebUI. `0` để bỏ qua |
| `OPENWEBUI_DOMAIN` | không | mặc định `<ip-gạch-ngang>.sslip.io` (vd `151-246-182-155.sslip.io`). Đặt tên miền riêng nếu đã trỏ DNS |
| `TELEGRAM_QUIET` | không | mặc định `0`: bot vừa làm vừa nhắn (có tin giữa chừng). `1`: im lặng, làm xong mới gửi 1 tin kết quả |
| `SESSION_IDLE_MINUTES` | không | mặc định `60`: 60 phút không ai nhắn thì tin kế tiếp tự mở cuộc trò chuyện mới, như gõ `/new`. `0` = tắt. Xem mục "Tự làm mới cuộc trò chuyện" |
| `ZALO` | không | `1` = gắn Zalo cá nhân (nick phụ của khách). Mặc định `0` |
| `CUSTOMER_ZALO_PHONES` | không | SĐT Zalo của người được nhắn bot (khách, người vận hành), cách nhau dấu phẩy. Script tra uid qua chính nick phụ sau khi đăng nhập. SĐT người vận hành nằm sẵn trong `DEFAULT_ZALO_PHONES` (`scripts/setup.sh`) |
| `CUSTOMER_ZALO_IDS` | không | uid Zalo, **chỉ** khi lấy từ log của chính VPS này (chạy lại setup). Không chép từ VPS khác |
| `ZALO_GROUP_MODE` | không | mặc định `mention`: trong nhóm chỉ trả lời khi được @tag / reply. `all` = mọi tin, `off` = chỉ chat riêng |
| `ZALO_TOOLS` | không | công cụ bật cho kênh Zalo. Trống = bộ mặc định, có `skills` và `terminal` (thiếu hai cái này bot không dùng được skill nào). `none` = không đổi |

## Cách chạy

Chạy từ thư mục skill này, trên máy của người vận hành (cần `ssh`, `curl`, `python3`; lần đầu với mật khẩu cần **paramiko** (`pip install paramiko`, khuyên dùng) hoặc `sshpass`).

**Cài SSH key bằng mật khẩu — dùng paramiko:** `setup.sh` tự dùng paramiko (`scripts/install-key.py`) nếu máy có, không thì mới tới `sshpass`. Trên **Windows/Git Bash** `sshpass` hay báo `ssh-copy-id that bai` dù mật khẩu đúng, nên cài paramiko trước: `py -m pip install paramiko`. Muốn tự cài key riêng (rồi chạy lại, script sẽ thấy "Da vao duoc bang key"):
```
py scripts/install-key.py ~/khach/<ten-khach>.env
```
Clone repo bằng `git -c core.autocrlf=false` (repo đã có `.gitattributes` ép LF cho `*.sh`; script ssh cũng tự bỏ `
`).
Mật khẩu có ký tự `#`, `!`: đặt trong dấu nháy đơn trong file env, đúng nguyên văn (`#` đầu chuỗi là một phần mật khẩu, không phải ghi chú).

1. Tạo file env cho khách ngoài thư mục skill, ví dụ `~/khach/<ten-khach>.env`, từ `templates/khach.env.example`, điền giá trị người dùng đưa, `chmod 600`.
2. Kiểm tra trước (không cài gì, chỉ thử key, bot, model, SSH):
   ```
   bash scripts/setup.sh ~/khach/<ten-khach>.env --check-only
   ```
   Có `LOI:` → dừng, báo người dùng. TramAgent: script đọc danh sách model trên key (không tốn tiền) và dừng nếu key chưa có `CHAT_MODEL`. OpenRouter có hạn mức thấp (ví dụ $1/ngày) → nhắc người dùng.
3. Cài thật (5–10 phút lần đầu, chạy lại an toàn):
   ```
   bash scripts/setup.sh ~/khach/<ten-khach>.env
   ```
4. Báo người dùng: tên bot `@...`, VPS, danh sách ID được dùng, tài khoản quảng cáo Zernio thấy được (tên, ID, trạng thái, có thẻ chưa), và việc khách phải làm: mở bot, bấm **Start**.
5. Báo link Open WebUI. Tài khoản admin do script tạo, lưu ở `~/.hermes/openwebui.env` trên VPS (`ssh <vps> 'cat ~/.hermes/openwebui.env'`), đăng ký mở cửa đã tắt. Không in mật khẩu admin ra chat, chỉ chỉ đường lấy.
6. Nhắc đổi mật khẩu root của VPS nếu mật khẩu đã gửi qua chat.

## Zalo cá nhân (`ZALO=1`)

Dùng [hermes-zalo-plugin](https://github.com/cuongdev/hermes-zalo-plugin) (zca-js, API Zalo **không chính thức**): bridge Node chạy service `com.hermes.zaloplugin` (systemd user) nghe `127.0.0.1:8787`, Hermes nối vào bằng adapter `zalo-platform`. Plugin chính thức `zalo-platform` trong catalog Hermes là Zalo **Bot** (bot.zaloplatforms.com), không chạy được trên nick cá nhân.

Luồng trong `setup.sh` khi `ZALO=1`:
1. Ngay sau bước SSH, chạy `zalo.sh prepare`: cài Node 22, plugin và service bridge, rồi bridge tự ra QR. Bước này không cần Hermes nên QR có sau khoảng 1 phút, không phải đợi cài Hermes 5–6 phút.
2. Một tiến trình nền canh QR: mỗi lần QR đổi thì tải về cạnh file env (`<ten-khach>-zalo-qr.png`) và in `ZALO_QR: <file>`. **Agent gửi file đó cho người dùng ngay.** Trong lúc đó Hermes vẫn cài song song.
3. Người dùng mở Zalo **trên nick phụ** → Quét QR → xác nhận trên điện thoại. Output in `ZALO_SCANNED`.
4. Sau khi Hermes cài xong, `zalo.sh finish` làm tiếp:
   - chép adapter vào `~/.hermes/plugins/zalo`;
   - tra uid từ `CUSTOMER_ZALO_PHONES`, ghi `ZALO_*`, giữ các uid đã thêm trước đó;
   - bật công cụ cho kênh Zalo (`ZALO_TOOLS`) rồi đọc lại danh sách để kiểm. Hermes không bật sẵn công cụ nào cho kênh Zalo như với Telegram. Mỗi danh sách chỉ bật một lần, nên chạy lại setup không bật lại công cụ đã cố ý tắt;
   - có skill Facebook thì ghi khối `<!-- MOC-FACEBOOK -->` vào `SOUL.md`, dặn bot chạy skill kiểm tra trước khi trả lời;
   - restart gateway và chờ log `Zalo: connected`.

Cách chạy cho agent:
```
bash scripts/setup.sh ~/khach/<ten-khach>.env      # Bash run_in_background, theo dõi output
```
Thấy `ZALO_QR:` thì gửi file. Thấy `XONG` thì báo kết quả. Thấy `LOI:` thì báo nguyên văn.

Có dòng `CANH BAO: cong cu chua bat tren Zalo` mà thiếu `skills` hoặc `terminal` thì chưa bàn giao: bot sẽ trả lời "không có quyền" thay vì chạy skill.

**An toàn:** `terminal` cho phép mọi người trong `ZALO_ALLOWED_USERS` bảo bot chạy lệnh trên VPS. Chỉ thêm người tin được. Bot dùng để tiếp khách lạ thì đừng dùng cách này, dùng skill `chatbot-tu-van`. Chưa có ai trong danh sách thì script để bot **im lặng với tất cả**; đừng sửa tay `ZALO_ALLOWED_USERS` thành trống, vì plugin hiểu trống là cho mọi người đi qua và bot sẽ nhắn mã ghép nối cho người lạ.

Nhắc khách: **đăng xuất Zalo Web/PC của nick phụ trước khi quét và đừng mở lại**, không thì phiên bot bị đá, phải quét lại. Zalo có thể khoá nick tự động hoá, vì vậy chỉ dùng nick phụ.

Không chạy `hermes-zalo-plugin setup` (không cờ) bằng tay: nó chạy `login.mjs` đăng nhập một lần rồi thoát, service đăng nhập lần nữa; chạy chồng với service thì hai tiến trình cùng ghi `qr.png`, QR đổi giữa chừng, quét không vào.

## TramAgent ("setup tramagent")

TramAgent là gateway chuẩn OpenAI (`https://ai-gateway.tramagent.com/v1`, tài liệu `https://tramagent.com/docs.md`). Khi `TRAMAGENT_API_KEY` có giá trị, `remote.sh`:
- ghi key vào `~/.hermes/.env` dưới tên **`TRAMAGENT_API_KEY`**. Không dùng `AI_GATEWAY_API_KEY` dù tài liệu TramAgent ghi vậy: trong Hermes tên đó là của Vercel AI Gateway, đặt vào thì key có thể bị gửi sang Vercel;
- khai báo `custom_providers` tên `tramagent` (`key_env: TRAMAGENT_API_KEY`, `api_mode: chat_completions`) và đặt `model.provider: custom:tramagent`, `model.default: deepseek-v4.1-flash`;
- **bỏ OpenRouter**: xoá `OPENROUTER_API_KEY` khỏi `.env` và khỏi kho đăng nhập Hermes (`hermes auth remove openrouter`), gỡ `image_gen` (bot không tạo ảnh).

Trước khi cài, người dùng phải **thêm model `deepseek-v4.1-flash` vào key** trên tramagent.com (trang model → Thêm vào key); key chưa có model thì gọi báo `MODEL_NOT_FOUND`. Tiền trừ vào số dư TramAgent của người dùng; hết số dư thì bot báo lỗi `402` và ngừng trả lời tới khi nạp thêm. Hermes tự xử lý mã lỗi đúng như tài liệu TramAgent: 401/402/404 dừng luôn, 429/5xx tự thử lại.

**Chuyển bot đang chạy (OpenRouter hoặc ChatGPT/Codex hết hạn mức) sang TramAgent:** thêm `TRAMAGENT_API_KEY` vào file env của khách rồi chạy lại bước 3; Telegram ID, skill và `settings.json` giữ nguyên. Hoặc làm tay trên VPS:
```
hermes config set custom_providers '[{"name":"tramagent","base_url":"https://ai-gateway.tramagent.com/v1","key_env":"TRAMAGENT_API_KEY","api_mode":"chat_completions","model":"deepseek-v4.1-flash"}]'
hermes config set model.provider custom:tramagent
hermes config set model.base_url https://ai-gateway.tramagent.com/v1
hermes config set model.default deepseek-v4.1-flash
```
cộng dòng `TRAMAGENT_API_KEY=sk-...` trong `~/.hermes/.env`, rồi `systemctl --user restart hermes-gateway`. Kiểm bằng bảng "Kiểm tra miễn phí" ở mục Quy tắc (không dùng `hermes -z`, mỗi lượt là tiền của khách); khi khách nhắn tin thật thì `grep "provider=custom" ~/.hermes/logs/agent.log | tail -2`.

### Đọc ảnh (OCR) và tạo ảnh qua TramAgent

Bot không cần model thứ hai cho hai việc này (đã kiểm trên Hermes v1.0.5):
- **Đọc ảnh / OCR:** `deepseek-v4.1-flash` đọc được ảnh (trang model TramAgent ghi "Đọc ảnh"; TramAgent không có endpoint OCR riêng). Hermes không tự biết điều này với provider custom, nên phải bật: `hermes config set model.supports_vision true`. Thiếu dòng này thì ảnh khách gửi không tới được model.
- **Tạo ảnh `gpt-image-2`:** chỉ khi `/v1/models` của key có `gpt-image-2` (khách bấm "Thêm vào key" trên tramagent.com). Plugin `image_gen` OpenAI của Hermes dùng chung địa chỉ và key với provider `tramagent`, không cần thêm key:
  ```
  hermes config set image_gen.provider openai
  hermes config set image_gen.openai.provider tramagent
  hermes config set image_gen.openai.model gpt-image-2-medium
  ```
  Key không có `gpt-image-2` thì giữ như script đang làm (gỡ `image_gen`, bot không tạo ảnh). Kiểm bằng `/v1/models` và `grep -A4 "^image_gen:" ~/.hermes/config.yaml`, không tạo ảnh thử.
- `remote.sh` hiện chưa tự làm hai bước này: làm tay như trên sau khi `setup.sh` in `XONG`, rồi restart gateway.

### VPS đã cài Hermes từ trước (Coquifly / dịch vụ hệ thống)

Trước khi chạy `setup.sh` trên VPS người dùng đưa, xem đã có gì: `which hermes; systemctl list-units --all --no-pager | grep -i hermes; systemctl --user list-units --all --no-pager | grep -i hermes`. Có `hermes-gateway.service` ở mức **hệ thống** (kèm `hermes-mgmt`, `hermes-dashboard`, `hermes-rag`, Caddy) là bản cài kiểu Coquifly, không phải bản của skill này:
- **Không chạy lại `setup.sh` đầy đủ** (nó cài gateway `systemctl --user` song song, hai gateway giành tin nhắn). Chỉ đổi phần được nhờ: chuyển model bằng các lệnh `hermes config set` ở trên, thêm skill bằng `them-skill.sh`.
- Sao lưu trước khi sửa: `cp config.yaml config.yaml.bak-<việc>-$(date +%Y%m%d%H%M)`, tương tự `.env` (`chmod 600`).
- Restart bằng `systemctl restart hermes-gateway` (không `--user`). `them-skill.sh` chỉ restart service `--user`, nên với bản cài này nó in "khong thay service", phải tự restart.
- Kiểm Zalo vẫn nối sau restart: log `✓ zalo connected`.

## Crawl quảng cáo Meta (`crawl-meta-ads`)

Skill `crawl-meta-ads` cho bot lấy quảng cáo từ Thư viện quảng cáo Meta qua Crawl API của TramAgent (tài liệu `https://tramagent.com/crawl-api`): theo từ khoá, theo trang đối thủ, chi tiết, lời thoại video, job chạy nền tới 5.000 quảng cáo, xuất CSV. Giá 150 ₫ mỗi lượt (~30 quảng cáo), lỗi và đọc lại không tính; trừ vào ví TramAgent dùng chung với key model.

- Key là `tc_...` (khác key model `sk-...`), tạo ở tramagent.com/crawl/keys. Nên **một key mỗi khách** và đặt **mức chi tối đa**: chạm mức thì key đó trả 402 `key_limit`, key khác vẫn chạy.
- Cùng key đó dùng cho skill `du-lieu-facebook-google`: thông tin Trang, bài viết, bình luận, nhóm, video Facebook và kết quả Google (150 ₫ mỗi trang kết quả).
- Có `TRAM_CRAWL_KEY` trong file env thì `setup.sh` thử key (`GET /balance`, miễn phí), tự thêm cả hai skill vào `SKILLS`, ghi key vào `~/.hermes/.env` dưới tên `TRAM_CRAWL_KEY`, rồi gọi thử `meta_crawl.py balance` trên VPS.
- Skill khai báo `required_environment_variables: TRAM_CRAWL_KEY` nên Hermes cho lệnh của skill đọc biến này.
- Người dùng không dán key vào chat; key chỉ nằm trong file env của khách (`chmod 600`) và `~/.hermes/.env`.

**Thêm vào bot đang chạy** (không cài lại Hermes, không đổi model, Telegram, Zalo, `SOUL.md`):
```
bash scripts/them-skill.sh ~/khach/<ten-khach>.env crawl-meta-ads
```
File env chỉ cần `VPS_HOST` (đã vào được bằng SSH key) và `TRAM_CRAWL_KEY`. Script cài / cập nhật skill và ghi key; key đổi thì restart gateway, không đổi thì thôi. Chưa có key thì vẫn cài skill và in `CANH BAO`; điền key rồi chạy lại. `them-skill.sh` dùng được cho skill khác của hub, trừ lần đầu cài `chay-quang-cao-facebook` (cần `setup.sh` để cấu hình Zernio).

## Thử lại khi gọi model lỗi

Nguồn model (qua TramAgent hay OpenRouter) hay lỗi theo từng đợt: 502, "model tạm không dùng được", treo rồi hỏng. Xen giữa vẫn có lượt chạy nhanh, nên thử lại thường cứu được câu trả lời. Script đặt `agent.api_max_retries 20` (Hermes mặc định 3) và `agent.auto_recovery_cycles 5`: hỏng 20 lần liền thì chờ 15/30/60/60/60 giây rồi làm lại, tối đa 5 vòng. Lỗi key sai (401), hết tiền (402), chưa thêm model (404) không thử lại. Đổi bằng `API_MAX_RETRIES` / `AUTO_RECOVERY_CYCLES` trong file env. Đánh đổi: lúc nguồn sập lâu, khách chờ lâu hơn mới nhận báo lỗi.

## Tự làm mới cuộc trò chuyện (tự `/new`)

Khách hay quên gõ `/new`: cuộc trò chuyện dài mãi, tốn tiền hơn mỗi lượt và bot bám theo câu trả lời sai cũ. Vì vậy script đặt: quá `SESSION_IDLE_MINUTES` phút (mặc định 60) không ai nhắn thì **tin kế tiếp** tự mở cuộc trò chuyện mới, đi đúng đường `/new` của Hermes. Áp dụng cho mọi kênh (Telegram, Zalo), tính riêng từng cuộc trò chuyện. Bot đang làm dở thì không bị cắt. Trí nhớ dài hạn, skill, file đều giữ nguyên.

- Hermes từ v2026.9.11 **không còn tự đọc** `session_reset`. Phải có plugin `hermes-session-reset-policy` trong danh mục chính thức của Hermes (danh mục ghim sẵn commit). Chỉ `hermes config set` mà không cài plugin thì không có tác dụng, dù lệnh báo thành công.
- `hermes config set` cảnh báo `not a recognized config key` với hai khoá này: bỏ qua, plugin đọc thẳng khối đó.

**Bật cho bot đang chạy** (kể cả bản Coquifly), chạy trên VPS:
```
hermes config set session_reset.mode idle
hermes config set session_reset.idle_minutes 60
hermes plugins install hermes-session-reset-policy --enable
```
rồi restart gateway (`systemctl --user restart hermes-gateway`, bản Coquifly bỏ `--user`). Kiểm miễn phí: `grep -h "session-reset-policy" ~/.hermes/logs/*.log | tail -2` có chữ `armed`.

**Đánh đổi:** khách trả lời "ok làm đi" sau hơn 60 phút thì bot không còn nhớ đang nói việc gì. Khách hay trả lời trễ thì tăng số phút, hoặc `hermes config set session_reset.carry_over.enabled true` để bot nhận một đoạn tóm ngắn của cuộc cũ (tốn thêm ít token, có thể kéo theo ý cũ).

## Việc hay gặp sau này

- **Thêm/bớt Telegram ID, đổi model, đổi key:** sửa file env của khách rồi chạy lại bước 3. Script ghi đè giá trị cũ, giữ `settings.json` của skill.
- **Bot dùng tài khoản ChatGPT báo `HTTP 400: The '<model>' model is not supported when using Codex with a ChatGPT account`:** ChatGPT đã bỏ model đó khỏi gói của khách, thử lại không hết và mọi lịch báo cáo cũng lỗi theo. Xem trước: `bash scripts/model-chatgpt.sh ~/khach/<ten-khach>.env` (chỉ đọc, miễn phí: gói, model còn dùng được, lịch hoặc profile nào còn ghim model cũ). **Hỏi người dùng chọn model rồi mới đổi**, gợi ý bản mới hơn cùng dòng (vd `gpt-5.6-terra` → `gpt-6.1-terra`): `bash scripts/model-chatgpt.sh ~/khach/<ten-khach>.env <model>`. Script chỉ nhận model có trong danh sách của tài khoản, sao lưu, restart đúng loại service (hệ thống hoặc `--user`), hỏng thì trả lại cấu hình cũ; bot đang làm việc hoặc sát giờ lịch hẹn thì từ chối. Tin khách gửi lúc lỗi phải gửi lại. Không muốn phụ thuộc gói ChatGPT nữa thì chuyển sang TramAgent.
- **SSH vào VPS chạy lịch bằng root:** xem `loginctl show-user root -p Linger`. Ra `no` thì lúc thoát phiên SSH cuối cùng, systemd tắt luôn báo cáo đang chạy. Tránh giờ có lịch, hoặc giữ phiên SSH mở tới khi lịch chạy xong.
- **Chỉ thêm / cập nhật skill** (vd `crawl-meta-ads`), kể cả trên VPS không cài bằng skill này: `bash scripts/them-skill.sh ~/khach/<ten-khach>.env <skill-id,...>`. Không đụng model, Telegram, Zalo.
- **Thêm người được nhắn bot Zalo:** nhờ họ nhắn (hoặc @tag nick phụ trong nhóm) một tin, rồi `bash scripts/zalo-allow.sh ~/khach/<ten-khach>.env` để liệt kê người vừa nhắn (tên, uid, đã được nhắn chưa), rồi `bash scripts/zalo-allow.sh ~/khach/<ten-khach>.env <uid>` để thêm và restart gateway. Plugin bỏ qua người lạ **im lặng**, log không có `Unauthorized`, nên "bot không trả lời" thì việc đầu tiên là chạy lệnh liệt kê. Tin gửi trước khi được thêm không được xử lý lại, người đó phải nhắn lại.
- **Zalo mất đăng nhập** (`curl -s 127.0.0.1:8787/health` có `loggedIn:false`): chạy lại bước 3 với `ZALO=1`, script tự thử cookie cũ, không được thì gửi QR mới. Lý do rớt: `tail ~/.hermes-zalo/bridge.log`.
- **Ai đã nhắn bot:** `ssh <vps> 'grep -h "inbound message: platform=telegram" ~/.hermes/logs/gateway.log* | tail -20; grep -h "Blocked unauthorized" ~/.hermes/logs/gateway.log* | tail'`. Người bị chặn trước khi được thêm phải nhắn lại.
- **Đổi cách bot nhắn tin:** mặc định (`TELEGRAM_QUIET=0`) bot vừa làm vừa nhắn: câu model viết giữa các bước được gửi ngay thành tin riêng. Riêng phần lời dặn này áp dụng cho cả bot Zalo. Câu chữ giữa chừng phải do model tự viết, mà `SOUL.md` mặc định của Hermes lại dặn "no narrating tool calls". DeepSeek làm đúng y câu đó: gọi công cụ mà không viết chữ nào, khách chờ im lặng tới 10 phút. Vì vậy script bỏ câu đó và thêm khối `<!-- NHAN-GIUA-CHUNG -->` dặn mỗi lần dùng công cụ phải nhắn kèm một câu ngắn (đo thử: từ 0/57 lên 3/3 lượt có câu). Bot đã cài từ trước thì chạy lại bước 3 để có khối này. Khách muốn yên lặng thì đặt `TELEGRAM_QUIET=1` trong file env rồi chạy lại bước 3 (chỉ 1 tin kết quả, `SOUL.md` có thêm câu dặn nhắn một lần). Đổi về `0` và chạy lại thì script tự gỡ câu dặn đó. File env cũ đang ghi `TELEGRAM_QUIET=1` nên vẫn im lặng cho tới khi sửa. Đổi xong gửi `/new` cho bot để cuộc trò chuyện mới dùng lời dặn mới. Dòng ghi công cụ đang dùng (`tool_progress`) tắt ở cả hai chế độ; khách muốn xem thì `hermes config set display.platforms.telegram.tool_progress all` rồi restart gateway.
- **Open WebUI không mở / HTTPS lỗi:** `ssh <vps> 'docker logs --tail 30 open-webui; docker logs --tail 30 caddy'`. Cổng 80/443 phải mở ở firewall nhà cung cấp VPS (Let's Encrypt cần).
- **Bot không trả lời:** `ssh <vps> 'systemctl --user status hermes-gateway; tail -30 ~/.hermes/logs/gateway.log'`. Xem `references/xu-ly-loi.md`.

## Script làm gì (để giải thích khi được hỏi)

`scripts/setup.sh` (máy vận hành): kiểm key TramAgent (model có trên key) hoặc key OpenRouter + hạn mức, key Crawl API (nếu có), `getMe` Telegram, model có trên OpenRouter → cài SSH key (paramiko, dự phòng `sshpass`) → đẩy `scripts/remote.sh` kèm biến bí mật qua stdin ssh.

`scripts/remote.sh` (trên VPS): cài Hermes bằng installer chính thức (`--skip-setup`) → ghi `~/.hermes/.env` (TramAgent hoặc OpenRouter, Telegram token, `TELEGRAM_ALLOWED_USERS`, `TELEGRAM_HOME_CHANNEL`, Zernio) → `hermes config set` model chat (TramAgent: `custom_providers` + `custom:tramagent`, gỡ OpenRouter; OpenRouter: model chat + `image_gen`) → clone hub (nhánh `HUB_REF`), chép skill vào `~/.hermes/skills/<category>/<id>` (hàm dùng chung ở `scripts/skills-lib.sh`, ghép trước `remote.sh` khi đẩy qua ssh) → skill quảng cáo: `execution: zernio`, `check`, `accounts --write`, đặt tài khoản mặc định nếu chỉ có một → `crawl-meta-ads`: thử key Crawl API → dừng gateway tạm do `hermes chat` sinh ra, `hermes gateway install` (systemd user + linger), chờ log `telegram connected`.

`scripts/them-skill.sh` (máy vận hành): thử key Crawl API nếu có → đẩy `skills-lib.sh` + đoạn cài skill qua ssh: ghi `TRAM_CRAWL_KEY` / `ZERNIO_API_KEY` (và `_2`…`_9`) vào `~/.hermes/.env`, chép skill, thử key, restart gateway chỉ khi `.env` đổi.

`scripts/openwebui.sh` (trên VPS, chạy sau `remote.sh`): bật API server Hermes (`API_SERVER_ENABLED`, `API_SERVER_KEY` ngẫu nhiên, chỉ nghe `127.0.0.1:8642`) → cài Docker nếu chưa có → chạy `open-webui` (host network, chỉ nghe `127.0.0.1:3000`, tự tạo admin bằng `WEBUI_ADMIN_EMAIL/PASSWORD`, tắt đăng ký, `ENABLE_PERSISTENT_CONFIG=false` để env luôn thắng) → đăng nhập thử bằng admin → chạy `caddy` làm HTTPS tự động cho `<ip>.sslip.io` → chờ `https://<domain>/health` trả về 200.
