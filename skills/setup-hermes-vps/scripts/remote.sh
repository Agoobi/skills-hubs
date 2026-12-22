# Chay TREN VPS, do setup.sh day qua stdin cua ssh (bien bi mat da export phia tren).
# Chay lai nhieu lan van an toan: ghi de gia tri cu, khong nhan doi.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
# HUB_URL, setenv, install_skills, check_crawl: o scripts/skills-lib.sh (setup.sh ghep vao truoc file nay).

# --- Goi can co san: git, curl, python3 (VPS toi gian, nhat la AlmaLinux/Rocky, thuong thieu git) ---
need=""
for c in git curl python3; do command -v "$c" >/dev/null || need="$need $c"; done
if [ -n "$need" ]; then
  echo "  Cai goi con thieu:$need"
  if command -v apt-get >/dev/null; then
    DEBIAN_FRONTEND=noninteractive apt-get update -qq >/tmp/prereq-install.log 2>&1 \
      && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq $need ca-certificates tar xz-utils >>/tmp/prereq-install.log 2>&1
  elif command -v dnf >/dev/null; then
    dnf install -y $need tar xz >/tmp/prereq-install.log 2>&1
  elif command -v yum >/dev/null; then
    yum install -y $need tar xz >/tmp/prereq-install.log 2>&1
  else
    echo "LOI: VPS khong co apt/dnf/yum, hay tu cai$need roi chay lai"; exit 1
  fi || { tail -20 /tmp/prereq-install.log; echo "LOI: cai goi can thiet that bai:$need"; exit 1; }
fi

if ! command -v hermes >/dev/null; then
  echo "  Cai Hermes Agent (vai phut)..."
  curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash -s -- --skip-setup >/tmp/hermes-install.log 2>&1 \
    || { tail -20 /tmp/hermes-install.log; echo "LOI: cai Hermes that bai"; exit 1; }
  export PATH="$HOME/.local/bin:$PATH"
fi
echo "  $(hermes --version | head -1)"

# --- .env: dat hoac thay tung khoa ---
ENV="$(hermes config env-path)"; touch "$ENV"; chmod 600 "$ENV"
HAS_TG=0; [ -n "${TELEGRAM_BOT_TOKEN:-}" ] && HAS_TG=1   # ZALO=1 thi Telegram khong bat buoc
if [ "$HAS_TG" = "1" ]; then
  setenv TELEGRAM_BOT_TOKEN "$TELEGRAM_BOT_TOKEN"
  setenv TELEGRAM_ALLOWED_USERS "$ALLOWED_IDS"
  setenv TELEGRAM_HOME_CHANNEL "$HOME_CHANNEL"
fi
[ -n "$ZERNIO_API_KEY" ] && setenv ZERNIO_API_KEY "$ZERNIO_API_KEY"
[ -n "${TRAM_CRAWL_KEY:-}" ] && setenv TRAM_CRAWL_KEY "$TRAM_CRAWL_KEY"   # Crawl API (skill crawl-meta-ads), khac key model sk-...

if [ "${PROVIDER:-openrouter}" = "tramagent" ]; then
  # TramAgent la endpoint chuan OpenAI. Key de ten TRAMAGENT_API_KEY: ten AI_GATEWAY_API_KEY Hermes danh cho Vercel AI Gateway.
  setenv TRAMAGENT_API_KEY "$TRAMAGENT_API_KEY"
  # Bo OpenRouter: xoa key trong .env va trong kho dang nhap cua Hermes (ca khi doi tu OpenRouter sang).
  python3 - "$ENV" <<'PY'
import sys
p = sys.argv[1]; L = open(p).read().splitlines()
open(p, "w").write("\n".join(l for l in L if not l.startswith("OPENROUTER_API_KEY=")) + "\n")
PY
  for _ in 1 2 3; do hermes auth list </dev/null 2>/dev/null | grep -q '^openrouter' || break; hermes auth remove openrouter 1 </dev/null >/dev/null 2>&1 || break; done
  hermes config set custom_providers "[{\"name\":\"tramagent\",\"base_url\":\"$TRAMAGENT_URL\",\"key_env\":\"TRAMAGENT_API_KEY\",\"api_mode\":\"chat_completions\",\"model\":\"$CHAT_MODEL\"}]" >/dev/null
  hermes config set model.provider custom:tramagent >/dev/null
  hermes config set model.base_url "$TRAMAGENT_URL" >/dev/null
  hermes config set model.default "$CHAT_MODEL" >/dev/null
  hermes config unset image_gen.provider >/dev/null 2>&1 || true
  hermes config unset image_gen.model >/dev/null 2>&1 || true
  echo "  Model chat: $CHAT_MODEL qua TramAgent | Tao anh: khong cai"
else
  setenv OPENROUTER_API_KEY "$OPENROUTER_API_KEY"
  hermes config set model.provider openrouter >/dev/null
  hermes config set model.default "$CHAT_MODEL" >/dev/null
  hermes config set image_gen.provider openrouter >/dev/null
  hermes config set image_gen.model "$IMAGE_MODEL" >/dev/null
  echo "  Model chat: $CHAT_MODEL | Model anh: $IMAGE_MODEL"
fi

# --- Thu lai khi goi model loi (502, "model tam khong dung duoc", timeout): nguon loi theo tung dot, thu lai thuong cuu duoc luot tra loi.
# api_max_retries: so lan thu lai ngay (mac dinh Hermes 3). auto_recovery_cycles: het luot tren thi cho 15/30/60/60/60s roi lam lai (mac dinh 5).
hermes config set agent.api_max_retries "${API_MAX_RETRIES:-20}" >/dev/null
hermes config set agent.auto_recovery_cycles "${AUTO_RECOVERY_CYCLES:-5}" >/dev/null
echo "  Thu lai khi loi: ${API_MAX_RETRIES:-20} lan, ${AUTO_RECOVERY_CYCLES:-5} vong"

# --- Cach nhan tin: mac dinh vua lam vua nhan (tin giua chung, ca Telegram lan Zalo); TELEGRAM_QUIET=1 = Telegram chi 1 tin ket qua ---
SOUL="$HOME/.hermes/SOUL.md"; touch "$SOUL"
# Go loi dan cua lan cai truoc (dong danh dau + dong ngay sau), roi ghi lai theo che do hien tai.
sed -i '/<!-- MOC-IM-LANG -->/,+1d; /<!-- NHAN-GIUA-CHUNG -->/,+1d' "$SOUL"
_c="$(cat "$SOUL")"; printf '%s' "$_c" >"$SOUL"   # bo dong trong thua o cuoi, chay lai nhieu lan khong phinh file
if [ "$HAS_TG" = "1" ] && [ "${TELEGRAM_QUIET:-0}" = "1" ]; then
  INTERIM=false
  printf '\n\n<!-- MOC-IM-LANG -->\nTrên Telegram: làm xong rồi mới nhắn một lần. Không nhắn từng bước, không kể quá trình suy nghĩ, không báo "đang làm". Việc dài thì cứ làm, hệ thống tự hiện trạng thái chờ.\n' >>"$SOUL"
  echo "  Telegram: che do yen lang (1 tin ket qua, tien do gom 1 bong bong tu xoa)"
else
  INTERIM=true
  # SOUL mac dinh cua Hermes dan "no narrating tool calls": DeepSeek theo dung cau nay, goi tool ma khong viet chu nao,
  # khach cho im lang toi 10 phut (do tren mot VPS: 57/57 luot goi tool khong kem chu). Bo cau do, dan nguoc lai.
  sed -i 's/, no narrating tool calls the user can see\././' "$SOUL"
  printf '\n\n<!-- NHAN-GIUA-CHUNG -->\n%s\n' 'QUY TẮC BẮT BUỘC: mỗi lượt gọi công cụ PHẢI có kèm một câu ngắn tiếng Việt ở phần nội dung (không chỉ trong phần suy nghĩ), nói cho người dùng biết mình sắp làm gì, ví dụ "Em đang lấy số liệu quảng cáo 7 ngày qua…", "Xong phần chi phí, giờ em xem tới bài viết…". Người dùng thấy các câu này ngay trên Telegram/Zalo trong lúc chờ, nên không bao giờ gọi công cụ mà để trống nội dung. Mỗi câu một việc, không lặp lại, không ghi tên lệnh hay tên công cụ. Kết quả cuối vẫn gửi đầy đủ như bình thường.' >>"$SOUL"
  echo "  Cach nhan: vua lam vua nhan (moi buoc mot cau ngan)"
fi
if [ "$HAS_TG" = "1" ]; then
  for kv in tool_progress=off interim_assistant_messages=$INTERIM show_reasoning=false busy_ack_detail=false \
            suppress_warning_notifications=true cleanup_progress=true long_running_notifications=true; do
    hermes config set "display.platforms.telegram.${kv%%=*}" "${kv#*=}" >/dev/null
  done
fi

# --- Tu lam moi cuoc tro chuyen (nhu go /new) khi khong ai nhan trong SESSION_IDLE_MINUTES phut; 0 = tat ---
# Hermes tu v2026.9.11 KHONG con tu doc session_reset: phai co plugin hermes-session-reset-policy trong danh muc chinh thuc
# (danh muc ghim san commit). Ban Hermes cu hon tu doc khoi nay, khong co plugin cung chay.
IDLE="${SESSION_IDLE_MINUTES:-60}"; RP=hermes-session-reset-policy; IDLE_PLUGIN=0
if [ "$IDLE" = "0" ]; then
  hermes config set session_reset.mode none >/dev/null 2>&1 || { echo "LOI: khong ghi duoc session_reset vao config"; exit 1; }
  echo "  Tu lam moi cuoc tro chuyen: tat"
else
  { hermes config set session_reset.mode idle && hermes config set session_reset.idle_minutes "$IDLE"; } >/dev/null 2>&1 \
    || { echo "LOI: khong ghi duoc session_reset vao config"; exit 1; }
  # </dev/null: script nay dang chay tu stdin cua ssh, khong cho lenh con doc mat.
  if [ -f "$HOME/.hermes/plugins/$RP/plugin.yaml" ]; then hermes plugins enable "$RP" </dev/null >/tmp/idle-plugin.log 2>&1 || true
  else hermes plugins install "$RP" --enable </dev/null >/tmp/idle-plugin.log 2>&1 || true; fi
  if [ -f "$HOME/.hermes/plugins/$RP/plugin.yaml" ] && grep -qE "^ *- +$RP *\$" "$HOME/.hermes/config.yaml"; then
    IDLE_PLUGIN=1; echo "  Tu lam moi cuoc tro chuyen: sau $IDLE phut khong ai nhan"
  else
    tail -3 /tmp/idle-plugin.log | sed 's/^/    /'
    echo "  CANH BAO: chua cai duoc plugin $RP, bot se KHONG tu lam moi cuoc tro chuyen (Hermes truoc v2026.9.11 thi khong can plugin)"
  fi
fi

# --- Skill tu hub ---
install_skills "$SKILLS"

# --- Rieng skill quang cao: dung Zernio, key doc tu env, tu dien tai khoan ---
ADS="$(ls -d "$HOME"/.hermes/skills/*/chay-quang-cao-facebook 2>/dev/null | head -1 || true)"
if [ -n "$ADS" ] && [ -n "$ZERNIO_API_KEY" ]; then
  python3 -I - "$ADS/settings.json" <<'PY'
import json, sys
p = sys.argv[1]; s = json.load(open(p))
s["execution"] = "zernio"
s.setdefault("zernio", {})["api_key"] = ""          # key nam trong ~/.hermes/.env
for k in ("access_token", "business_id"):
    if str(s.get("meta", {}).get(k, "")).startswith(("DAN_", "ID_")): s["meta"][k] = ""
json.dump(s, open(p, "w"), ensure_ascii=False, indent=2)
PY
  ( cd "$ADS" && python3 -I scripts/meta_ads.py check >/tmp/ads-check.json 2>&1 ) \
    || { cat /tmp/ads-check.json; echo "LOI: Zernio check that bai"; exit 1; }
  ( cd "$ADS" && python3 -I scripts/meta_ads.py accounts --write >/tmp/ads-acc.json 2>&1 ) || cat /tmp/ads-acc.json
  python3 -I - "$ADS/settings.json" /tmp/ads-acc.json <<'PY'
import json, sys
p, acc = sys.argv[1:]; s = json.load(open(p))
try: accs = json.load(open(acc)).get("ad_accounts", [])
except Exception: accs = []
m = s.setdefault("meta", {})
if len(accs) == 1: m["default_ad_account"] = accs[0]["id"]
elif str(m.get("default_ad_account", "")).startswith("act_ID"): m["default_ad_account"] = ""
json.dump(s, open(p, "w"), ensure_ascii=False, indent=2)
print(f"  Zernio: {len(accs)} tai khoan quang cao")
for a in accs:
    st = "ACTIVE" if a.get("account_status") == 1 else a.get("account_status")
    print(f"    - {a.get('name')} ({a['id']}) {a.get('currency')} {st}, the: {'co' if a.get('has_payment_method') else 'CHUA'}")
if len(accs) != 1: print("  -> Nhieu/khong co tai khoan: chua dat mac dinh, bot se hoi.")
PY
  rm -f /tmp/ads-check.json /tmp/ads-acc.json
fi

check_crawl

# --- Gateway Telegram chay nen bang systemd ---
# `hermes chat` tu bat mot gateway tam (--idle-exit); no giu lock va chan service. Dung no truoc.
pkill -f "gateway run --quiet --idle-exit" 2>/dev/null && sleep 3 || true
hermes gateway install >/tmp/gw-install.log 2>&1 || { tail -20 /tmp/gw-install.log; exit 1; }
pkill -f "gateway run --quiet --idle-exit" 2>/dev/null && sleep 3 || true
armed() { cat "$HOME"/.hermes/logs/{gateway,agent}.log 2>/dev/null | grep -c "session-reset-policy v.* armed" || true; }
ARMED0="$(armed)"
LOG="$HOME/.hermes/logs/gateway.log"; MARK=$(wc -l 2>/dev/null <"$LOG" || echo 0)
systemctl --user restart hermes-gateway
for _ in $(seq 1 30); do
  sleep 2
  [ "$HAS_TG" = "1" ] || { sleep 8; break; }
  tail -n +"$((MARK+1))" "$LOG" 2>/dev/null | grep -q "telegram connected" && break
done
systemctl --user is-active --quiet hermes-gateway || { systemctl --user status hermes-gateway --no-pager | head; echo "LOI: gateway khong chay"; exit 1; }
if [ "$HAS_TG" = "0" ]; then
  echo "  Gateway: chay nen (systemd, song sau reboot/logout), khong co Telegram"
elif tail -n +"$((MARK+1))" "$LOG" | grep -q "telegram connected"; then
  echo "  Gateway: chay nen (systemd, song sau reboot/logout), Telegram da ket noi"
else
  tail -n +"$((MARK+1))" "$LOG" | grep -iE "error|conflict|telegram" | tail -8
  echo "LOI: gateway chay nhung Telegram chua ket noi (token dang dung o noi khac?)"; exit 1
fi
if tail -n +"$((MARK+1))" "$LOG" | grep -qi "conflict"; then
  echo "CANH BAO: Telegram bao Conflict - bot nay dang chay o may khac. Moi VPS phai dung bot rieng."
fi
if [ "$IDLE_PLUGIN" = "1" ] && [ "$(armed)" -le "$ARMED0" ]; then
  echo "CANH BAO: gateway chua nap plugin $RP, bot chua tu lam moi cuoc tro chuyen. Xem: hermes plugins list"
fi
