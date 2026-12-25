# Ham dung chung TREN VPS cho remote.sh va them-skill.sh (duoc ghep truoc script chinh trong stdin cua ssh).
# Can bien $ENV = duong dan ~/.hermes/.env (dat truoc khi goi ham).
HUB_URL="${HUB_URL:-https://github.com/Agoobi/skills-hubs}"

# Dat hoac thay mot khoa trong $ENV, khong nhan doi.
setenv() {
  python3 - "$ENV" "$1" "$2" <<'PY'
import sys, re
path, key, val = sys.argv[1:]
lines = open(path).read().splitlines()
out, done = [], False
for l in lines:
    if re.match(rf"^{re.escape(key)}=", l):
        if not done: out.append(f"{key}={val}"); done = True
    else: out.append(l)
if not done: out.append(f"{key}={val}")
open(path, "w").write("\n".join(out) + "\n")
PY
}

# Ghi cac key Zernio co trong moi truong: ZERNIO_API_KEY, ZERNIO_API_KEY_2.._9 (khach co nhieu tai khoan Zernio). Trong = giu nguyen.
set_zernio_keys() {
  local n
  for n in ZERNIO_API_KEY ZERNIO_API_KEY_{2..9}; do [ -z "${!n:-}" ] || setenv "$n" "${!n}"; done
}

# Clone/cap nhat hub, chep tung skill (id cach dau phay) vao ~/.hermes/skills/<category>/<id>, giu settings.json cu.
install_skills() {
  local HUB="$HOME/.hermes/skills-hub-src" ref="${HUB_REF:-main}" id src cat dst
  # Ban sao hub chi la bo nho dem: luon dua ve dung nhanh can cai (HUB_REF, mac dinh main; nhanh PR de thu truoc khi merge).
  [ -d "$HUB/.git" ] || git clone -q --depth 1 "$HUB_URL" "$HUB"
  git -C "$HUB" fetch -q --depth 1 origin "$ref" && git -C "$HUB" reset -q --hard FETCH_HEAD \
    || { echo "LOI: khong lay duoc nhanh $ref cua hub"; return 1; }
  for id in $(echo "$1" | tr ',' ' '); do
    src="$HUB/skills/$id"; [ -f "$src/SKILL.md" ] || { echo "  BO QUA: hub khong co skill $id"; continue; }
    cat="$(python3 -I -c 'import json,sys;m=json.load(open(sys.argv[1]));print(next((s["category"] for s in m["skills"] if s["id"]==sys.argv[2]),"hub"))' "$HUB/manifest.json" "$id")"
    dst="$HOME/.hermes/skills/$cat/$id"; mkdir -p "$dst"
    tar -C "$src" --exclude=settings.json -cf - . | tar -C "$dst" -xf -
    [ -f "$dst/settings.example.json" ] && [ ! -f "$dst/settings.json" ] && cp "$dst/settings.example.json" "$dst/settings.json"
    [ -f "$dst/settings.json" ] && chmod 600 "$dst/settings.json"
    echo "  Skill: $id -> $dst"
  done
}

# Skill crawl-meta-ads: thu key Crawl API (GET /balance, mien phi). Khong co skill thi bo qua.
check_crawl() {
  local dir key out
  dir="$(ls -d "$HOME"/.hermes/skills/*/crawl-meta-ads 2>/dev/null | head -1 || true)"
  [ -n "$dir" ] || return 0
  key="$(grep '^TRAM_CRAWL_KEY=' "$ENV" | tail -1 | cut -d= -f2- || true)"
  if [ -z "$key" ]; then
    echo "  CANH BAO: da cai crawl-meta-ads nhung chua co TRAM_CRAWL_KEY: them vao file env cua khach roi chay lai them-skill.sh"
    return 0
  fi
  if out="$(cd "$dir" && TRAM_CRAWL_KEY="$key" python3 -I scripts/meta_crawl.py balance 2>&1)"; then
    echo "  Crawl Meta Ads: key OK | $out"
  else
    echo "  CANH BAO: thu key Crawl API loi: $out"
  fi
}
