#!/usr/bin/env bash
# Chạy bản demo BizClaw để quay video. Gọi qua scripts/bizclaw.py, không gọi tay:
# bizclaw.py truyền key GitHub và cấu hình bằng biến môi trường (chạy trên máy) hoặc qua stdin của ssh (chạy trên VPS).
#
#   bash bizclaw.sh up      kéo source, cài, dựng DB riêng, migrate, seed tiệm hoa, build, chạy web + worker
#   bash bizclaw.sh reset   xoá sạch dữ liệu, migrate + seed lại, khởi động lại (trước mỗi lần quay)
#   bash bizclaw.sh start | stop | status
#
# Biến vào: BZ_DIR BZ_REPO BZ_BRANCH BZ_PORT BZ_EMAIL, và BZ_SSH_KEY (deploy key) hoặc BZ_TOKEN (chỉ cho up)
# Postgres/Redis chạy bằng docker compose riêng (project bizclaw-video, cổng 55432/56379) để không đụng DB có sẵn trên máy.
set -euo pipefail

CMD="${1:-status}"
DIR="${BZ_DIR:?}"; DIR="${DIR/#\~/$HOME}"
PORT="${BZ_PORT:-3210}"
PG_PORT=55432; REDIS_PORT=56379
COMPOSE=(docker compose -p bizclaw-video -f "$DIR/tmp/video-compose.yml")
PNPM=(pnpm); command -v pnpm >/dev/null 2>&1 || PNPM=(corepack pnpm)

say() { printf '>> %s\n' "$*"; }

pull() {
  local url keyfile=""
  if [ -n "${BZ_SSH_KEY:-}" ]; then
    # Deploy key chỉ đọc: ghi ra file tạm quyền 600, xoá ngay sau khi kéo xong.
    keyfile=$(mktemp); chmod 600 "$keyfile"; printf '%s\n' "$BZ_SSH_KEY" > "$keyfile"
    export GIT_SSH_COMMAND="ssh -i $keyfile -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o BatchMode=yes"
    url="git@github.com:$BZ_REPO.git"; say "dùng deploy key"
  else
    local auth
    auth=$(printf 'x-access-token:%s' "${BZ_TOKEN:?thiếu key GitHub (deploy key hoặc token)}" | base64 | tr -d '\n')
    # Token chỉ nằm trong biến môi trường của lệnh git, không ghi vào .git/config, không hiện trên dòng lệnh.
    export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.https://github.com/.extraheader GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $auth"
    url="https://github.com/$BZ_REPO.git"; say "dùng token GitHub"
  fi
  if [ -d "$DIR/.git" ]; then
    say "cập nhật source $BZ_REPO@$BZ_BRANCH"
    git -C "$DIR" fetch --depth 1 "$url" "$BZ_BRANCH" -q
    git -C "$DIR" reset --hard FETCH_HEAD -q
  else
    say "kéo source $BZ_REPO@$BZ_BRANCH"
    mkdir -p "$(dirname "$DIR")"
    git clone --depth 1 -b "$BZ_BRANCH" "$url" "$DIR" -q
  fi
  [ -n "$keyfile" ] && rm -f "$keyfile"
  unset GIT_SSH_COMMAND GIT_CONFIG_COUNT GIT_CONFIG_KEY_0 GIT_CONFIG_VALUE_0
  git -C "$DIR" log --oneline -1
}

env_file() {
  cd "$DIR"
  mkdir -p tmp
  cat > tmp/video-compose.yml <<YML
services:
  postgres:
    image: postgres:17-alpine
    environment: { POSTGRES_USER: biz, POSTGRES_PASSWORD: biz, POSTGRES_DB: biz_development }
    ports: ["127.0.0.1:$PG_PORT:5432"]
    healthcheck: { test: ["CMD-SHELL", "pg_isready -U biz -d biz_development"], interval: 3s, timeout: 3s, retries: 30 }
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--maxmemory-policy", "noeviction"]
    ports: ["127.0.0.1:$REDIS_PORT:6379"]
    healthcheck: { test: ["CMD", "redis-cli", "ping"], interval: 3s, timeout: 3s, retries: 30 }
YML
  if [ ! -f .env ]; then
    cp .env.example .env
    local secret pass
    secret=$(node -e "console.log(require('crypto').randomBytes(48).toString('base64url'))")
    pass=$(node -e "console.log(require('crypto').randomBytes(12).toString('base64url'))")
    node - "$secret" "$pass" "$BZ_EMAIL" "$PG_PORT" "$REDIS_PORT" <<'JS'
const fs = require("fs");
const [secret, pass, email, pg, redis] = process.argv.slice(2);
const set = { APP_SECRET: secret, SEED_ADMIN_PASSWORD: pass, SEED_ADMIN_EMAIL: email,
  DATABASE_URL: `postgres://biz:biz@127.0.0.1:${pg}/biz_development`, REDIS_URL: `redis://127.0.0.1:${redis}` };
let t = fs.readFileSync(".env", "utf8");
for (const [k, v] of Object.entries(set)) t = new RegExp(`^${k}=.*$`, "m").test(t) ? t.replace(new RegExp(`^${k}=.*$`, "m"), `${k}=${v}`) : t + `\n${k}=${v}\n`;
fs.writeFileSync(".env", t);
JS
    say "đã tạo .env (mật khẩu đăng nhập demo nằm trong .env, không in ra)"
  fi
}

load_env() { cd "$DIR"; set -a; . ./.env; set +a; }

services() {
  say "bật Postgres + Redis riêng cho video"
  "${COMPOSE[@]}" up -d --wait >/dev/null
}

seed() {
  load_env
  say "migrate"
  "${PNPM[@]}" db:migrate >/dev/null
  say "seed dữ liệu tiệm hoa"
  "${PNPM[@]}" db:seed | grep -v -i "password\|mật khẩu" | tail -3
}

stop() {
  cd "$DIR"
  for p in web worker; do
    if [ -f "tmp/video-$p.pid" ]; then
      local pid; pid=$(cat "tmp/video-$p.pid")
      if command -v taskkill >/dev/null 2>&1; then taskkill //PID "$pid" //T //F >/dev/null 2>&1 || true; else kill -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true; fi
      rm -f "tmp/video-$p.pid"
    fi
  done
}

start() {
  load_env
  stop
  say "chạy web :$PORT và worker"
  if command -v setsid >/dev/null 2>&1; then SS=(setsid); else SS=(); fi
  nohup "${SS[@]}" "${PNPM[@]}" --filter @biz/web exec next start -p "$PORT" -H 127.0.0.1 > tmp/video-web.log 2>&1 &
  echo $! > tmp/video-web.pid
  nohup "${SS[@]}" "${PNPM[@]}" --filter @biz/worker start > tmp/video-worker.log 2>&1 &
  echo $! > tmp/video-worker.pid
  for _ in $(seq 1 90); do
    if curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/sign-in" | grep -q 200; then say "web sẵn sàng: http://127.0.0.1:$PORT"; return 0; fi
    sleep 2
  done
  echo "web chưa lên sau 3 phút, xem $DIR/tmp/video-web.log" >&2; tail -20 tmp/video-web.log >&2; exit 1
}

case "$CMD" in
  up)
    pull; env_file; services
    cd "$DIR"; say "cài thư viện (pnpm install)"; "${PNPM[@]}" install --frozen-lockfile >/dev/null
    seed
    cd "$DIR"; say "build web (vài phút)"; load_env; "${PNPM[@]}" build >/dev/null
    start ;;
  reset)
    stop
    "${COMPOSE[@]}" down -v >/dev/null 2>&1 || true
    services; seed; start ;;
  start) services; start ;;
  stop) stop; "${COMPOSE[@]}" stop >/dev/null 2>&1 || true; say "đã dừng" ;;
  status)
    cd "$DIR"; git log --oneline -1 || true
    "${COMPOSE[@]}" ps --format '{{.Service}} {{.State}}' 2>/dev/null || true
    curl -s -o /dev/null -w "web %{http_code}\n" "http://127.0.0.1:$PORT/sign-in" || true ;;
  *) echo "lệnh không hợp lệ: $CMD" >&2; exit 2 ;;
esac
