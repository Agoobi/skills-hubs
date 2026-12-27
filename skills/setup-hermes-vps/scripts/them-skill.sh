#!/usr/bin/env bash
# Them / cap nhat skill tu hub tren VPS DA CO Hermes, khong dung toi model, Telegram, Zalo, SOUL.md hay Open WebUI.
# Dung: bash scripts/them-skill.sh <khach.env> [skill-id,...]
#   Khong ghi skill-id thi lay SKILLS trong file env. Co TRAM_CRAWL_KEY thi tu them crawl-meta-ads, du-lieu-facebook-google.
#   File env chi can VPS_HOST (+ VPS_USER/VPS_PORT), va key skill can: TRAM_CRAWL_KEY, ZERNIO_API_KEY (+ _2.._9).
# Ghi key moi vao ~/.hermes/.env thi restart gateway (de bot doc key); khong doi key thi khong restart.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
die() { echo "LOI: $*" >&2; exit 1; }

[ $# -ge 1 ] || die "Dung: bash scripts/them-skill.sh <khach.env> [skill-id,...]"
ENV_FILE="$1"; [ -f "$ENV_FILE" ] || die "khong thay $ENV_FILE"
chmod 600 "$ENV_FILE" 2>/dev/null || true
set -a; # shellcheck disable=SC1090
. "$ENV_FILE"; set +a
[ -n "${VPS_HOST:-}" ] || die "VPS_HOST dang trong trong $ENV_FILE"
VPS_USER="${VPS_USER:-root}"; VPS_PORT="${VPS_PORT:-22}"
SKILLS="${2:-${SKILLS:-}}"
if [ -n "${TRAM_CRAWL_KEY:-}" ]; then
  for s in crawl-meta-ads du-lieu-facebook-google; do case ",$SKILLS," in *,$s,*) ;; *) SKILLS="${SKILLS:+$SKILLS,}$s";; esac; done
fi
[ -n "$SKILLS" ] || die "chua co skill nao: ghi skill-id hoac SKILLS trong file env"

if [ -n "${TRAM_CRAWL_KEY:-}" ]; then
  CR_CODE="$(curl -sS -o /tmp/crawl-bal.$$ -w '%{http_code}' https://tramagent.com/api/crawl/v1/balance -H "Authorization: Bearer $TRAM_CRAWL_KEY")" || die "khong goi duoc Crawl API TramAgent"
  rm -f /tmp/crawl-bal.$$
  [ "$CR_CODE" = "200" ] || die "TRAM_CRAWL_KEY bi tu choi (HTTP $CR_CODE): kiem tra key o tramagent.com/crawl/keys"
  echo "  Crawl API: key OK"
fi

SSH_OPTS=(-p "$VPS_PORT" -o StrictHostKeyChecking=accept-new -o ConnectTimeout=15 -o BatchMode=yes)
TARGET="$VPS_USER@$VPS_HOST"
ssh "${SSH_OPTS[@]}" "$TARGET" true 2>/dev/null || die "chua vao duoc $TARGET bang SSH key: chay setup.sh (hoac py scripts/install-key.py $ENV_FILE) truoc"

q() { printf '%q' "$1"; }
echo "== Cai skill len $VPS_HOST: $SKILLS"
{
  echo "export HUB_REF=$(q "${HUB_REF:-main}") SKILLS=$(q "$SKILLS") TRAM_CRAWL_KEY=$(q "${TRAM_CRAWL_KEY:-}") ZERNIO_API_KEY=$(q "${ZERNIO_API_KEY:-}")"
  for n in ZERNIO_API_KEY_{2..9}; do [ -z "${!n:-}" ] || echo "export $n=$(q "${!n}")"; done
  cat "$HERE/skills-lib.sh"
  cat <<'REMOTE'
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
command -v hermes >/dev/null || { echo "LOI: VPS chua cai Hermes, chay setup.sh truoc"; exit 1; }
ENV="$(hermes config env-path)"; touch "$ENV"; chmod 600 "$ENV"
BEFORE="$(md5sum <"$ENV")"
[ -n "$TRAM_CRAWL_KEY" ] && setenv TRAM_CRAWL_KEY "$TRAM_CRAWL_KEY"
set_zernio_keys
install_skills "$SKILLS"
case ",$SKILLS," in *,chay-quang-cao-facebook,*) echo "  Luu y: chay-quang-cao-facebook can cau hinh Zernio, dung setup.sh de cai skill nay lan dau";; esac
check_crawl
if [ "$BEFORE" != "$(md5sum <"$ENV")" ]; then
  if systemctl --user cat hermes-gateway >/dev/null 2>&1; then
    systemctl --user restart hermes-gateway; sleep 5
    systemctl --user is-active --quiet hermes-gateway || { echo "LOI: gateway khong chay lai sau khi restart"; exit 1; }
    echo "  Da ghi key moi vao $ENV, restart gateway: OK"
  else
    echo "  Da ghi key moi vao $ENV (khong thay service hermes-gateway, tu restart Hermes neu dang chay)"
  fi
else
  echo "  Key trong $ENV khong doi, khong restart gateway (skill moi dung tu cuoc tro chuyen moi: gui /new)"
fi
REMOTE
} | tr -d '\r' | ssh "${SSH_OPTS[@]}" "$TARGET" 'bash -s'
echo "XONG. Skill tren $VPS_HOST: $SKILLS"
