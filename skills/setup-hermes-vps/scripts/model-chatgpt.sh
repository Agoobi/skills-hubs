#!/usr/bin/env bash
# Bot chay bang tai khoan ChatGPT (provider openai-codex): xem tai khoan con duoc dung model nao, va doi model.
#   bash scripts/model-chatgpt.sh <khach.env>            # chi xem: model dang dat, goi, model duoc dung (mien phi, khong doi gi)
#   bash scripts/model-chatgpt.sh <khach.env> <model>    # sao luu, doi model.default, restart gateway, hong thi tra lai nhu cu
# Dung khi bot bao: HTTP 400 "The '<model>' model is not supported when using Codex with a ChatGPT account".
# File env chi can VPS_HOST (+ VPS_USER/VPS_PORT). Chay duoc ca ban cai dich vu he thong (Coquifly) lan --user.
# FORCE=1: van restart du bot dang tra loi hoac sat gio lich hen.
set -euo pipefail
die() { echo "LOI: $*" >&2; exit 1; }
[ $# -ge 1 ] && [ $# -le 2 ] || die "Dung: bash scripts/model-chatgpt.sh <khach.env> [model]"
ENV_FILE="$1"; NEW="${2:-}"; [ -f "$ENV_FILE" ] || die "khong thay $ENV_FILE"
[[ "$NEW" =~ ^[A-Za-z0-9._-]*$ ]] || die "ten model khong hop le"
FORCE_ARG="${FORCE:-0}"
set -a; # shellcheck disable=SC1090
. "$ENV_FILE"; set +a
[ -n "${VPS_HOST:-}" ] || die "VPS_HOST dang trong trong $ENV_FILE"
TARGET="${VPS_USER:-root}@$VPS_HOST"
SSH_OPTS=(-p "${VPS_PORT:-22}" -o StrictHostKeyChecking=accept-new -o ConnectTimeout=15 -o BatchMode=yes)

{ printf 'export NEW=%q FORCE=%q\n' "$NEW" "$FORCE_ARG"; cat <<'REMOTE'
set -euo pipefail
export PATH="$HOME/.local/bin:/usr/local/bin:$PATH"; XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"; export XDG_RUNTIME_DIR
command -v hermes >/dev/null || { echo "LOI: VPS chua cai Hermes"; exit 1; }
H="$HOME/.hermes"; CFG="$H/config.yaml"
[ -f "$CFG" ] || { echo "LOI: khong thay $CFG"; exit 1; }

RC=0
python3 -I - "$H" "$NEW" "$FORCE" <<'PY' || RC=$?
import base64, datetime, glob, json, os, re, sys, urllib.error, urllib.request
home, new, force = sys.argv[1:4]
URL = os.environ.get("CODEX_MODELS_URL", "https://chatgpt.com/backend-api/codex/models?client_version=1.0.0")

def load(path):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return {}

def model_block(path):
    out, inside = {}, False
    for line in open(path, encoding="utf-8"):
        if re.match(r"model:\s*(#.*)?$", line): inside = True; continue
        if inside and re.match(r"[^\s#]", line): break
        m = re.match(r"\s+(default|provider):\s*['\"]?([^'\"#\s]+)", line) if inside else None
        if m: out[m.group(1)] = m.group(2)
    return out

def stop(msg, code=1): print("LOI: " + msg); sys.exit(code)

cur = model_block(home + "/config.yaml")
print(f"  Dang dat: {cur.get('default')} ({cur.get('provider')})")
if cur.get("provider") != "openai-codex":
    stop("bot nay khong chay bang tai khoan ChatGPT (openai-codex), script nay khong ap dung")

auth = load(home + "/auth.json")
# Chi lay dang nhap cua openai-codex: auth.json con token cua dich vu khac, khong duoc gui sang ChatGPT.
creds = list((auth.get("credential_pool") or {}).get("openai-codex") or [])
p = (auth.get("providers") or {}).get("openai-codex") or {}
creds += [p, p.get("tokens") or {}]
token = info = None; expired = False
for c in creds:
    t = c.get("access_token") if isinstance(c, dict) else None
    try: claims = json.loads(base64.urlsafe_b64decode(t.split(".")[1] + "=="))
    except Exception: continue
    if claims.get("iss") != "https://auth.openai.com": continue
    if claims.get("exp", 0) < datetime.datetime.now().timestamp(): expired = True; continue
    token, info = t, claims.get("https://api.openai.com/auth") or {}
    break
if not token:
    stop("dang nhap ChatGPT da het han: nhan bot mot tin de Hermes tu lam moi; van loi thi khach dang nhap lai: hermes auth add openai-codex --type oauth"
         if expired else "chua co dang nhap ChatGPT tren VPS: hermes auth add openai-codex --type oauth")
req = urllib.request.Request(URL, headers={"Authorization": "Bearer " + token, "ChatGPT-Account-Id": info.get("chatgpt_account_id", ""),
                                           "originator": "codex_cli_rs", "User-Agent": "codex_cli_rs/1.0.0"})
try:
    with urllib.request.urlopen(req, timeout=20) as r: data = json.load(r)
except urllib.error.HTTPError as e: stop(f"ChatGPT tra ve HTTP {e.code} khi hoi danh sach model" + (": khach dang nhap lai (hermes auth add openai-codex --type oauth)" if e.code in (401, 403) else ""))
except (OSError, ValueError) as e: stop(f"khong hoi duoc danh sach model: {type(e).__name__}")
models = [m["slug"] for m in data.get("models", []) if m.get("slug") and m.get("visibility") == "list"]
if not models: stop("ChatGPT khong tra ve model nao, chua ket luan duoc")
print(f"  Goi ChatGPT: {info.get('chatgpt_plan_type')} | model duoc dung: {', '.join(models)}")
ok = cur.get("default") in models
print("  " + ("OK: model dang dat van dung duoc" if ok else f"HONG: tai khoan nay KHONG con duoc dung {cur.get('default')}, phai doi model"))

jobs = load(home + "/cron/jobs.json"); jobs = jobs.get("jobs", []) if isinstance(jobs, dict) else jobs
for j in jobs:
    if j.get("model") and j.get("provider") in (None, "openai-codex") and j["model"] not in models:
        print(f"  CANH BAO: lich '{j.get('name')}' ghim rieng model {j['model']}, phai doi rieng")
for cfg in sorted(glob.glob(home + "/profiles/*/config.yaml")):
    b = model_block(cfg)
    if b.get("provider") == "openai-codex" and b.get("default") not in models:
        print(f"  CANH BAO: profile {cfg.split('/')[-2]} cung dat {b.get('default')} (khong dung duoc), script nay chi doi bot chinh")

if not new: sys.exit(0)
if new not in models: stop(f"tai khoan nay khong duoc dung {new}, chon mot model trong danh sach tren")
if new == cur.get("default"): print("  Da dat san model nay, khong doi gi"); sys.exit(10)
if force != "1":
    n = load(home + "/gateway_state.json").get("active_agents") or 0
    if n: stop(f"bot dang lam {n} viec, restart se cat ngang. Doi xong roi chay lai (hoac FORCE=1)")
    now = datetime.datetime.now(datetime.timezone.utc)
    for j in jobs:
        try: at = datetime.datetime.fromisoformat(j["next_run_at"])
        except (KeyError, TypeError, ValueError): continue
        if j.get("enabled") and at.tzinfo and abs((at - now).total_seconds()) < 90:
            stop(f"sat gio lich '{j.get('name')}'. Doi vai phut roi chay lai (hoac FORCE=1)")
sys.exit(20)
PY
case "$RC" in 0|10) exit 0;; 20) ;; *) exit 1;; esac

if systemctl cat hermes-gateway >/dev/null 2>&1; then SC=(systemctl)
elif systemctl --user cat hermes-gateway >/dev/null 2>&1; then SC=(systemctl --user)
else echo "LOI: khong thay service hermes-gateway, chua doi gi"; exit 1; fi

B="$H/backups/truoc-doi-model-$(date +%Y%m%d%H%M%S)"; mkdir -p "$B"; chmod 700 "$B"; cp -p "$CFG" "$B/"
LOG="$H/logs/gateway.log"; M=0; [ ! -f "$LOG" ] || M="$(wc -l <"$LOG")"
undo() { cp -p "$B/config.yaml" "$CFG"; "${SC[@]}" restart hermes-gateway || true; echo "LOI: $1. Da tra lai cau hinh cu"; exit 1; }
hermes config set model.default "$NEW" </dev/null >/dev/null 2>&1 || undo "khong ghi duoc model vao config"
"${SC[@]}" restart hermes-gateway || undo "gateway khong khoi dong lai duoc"
UP=0
for _ in $(seq 1 "${WAIT_TRIES:-25}"); do
  sleep 2
  if tail -n +"$((M+1))" "$LOG" 2>/dev/null | grep -q "✓ .* connected"; then UP=1; break; fi
done
"${SC[@]}" is-active --quiet hermes-gateway || undo "gateway khong chay sau khi doi model"
echo "  Da doi sang $NEW, sao luu o $B"
[ "$UP" = 1 ] && echo "  Kenh nhan tin da noi lai" || echo "  CANH BAO: chua thay kenh nao noi lai, xem: tail -30 $LOG"
echo "XONG. Tin khach gui luc loi khong duoc xu ly lai: nho khach gui lai"
REMOTE
} | tr -d '\r' | ssh "${SSH_OPTS[@]}" "$TARGET" 'bash -s'
