#!/usr/bin/env python3
"""Cong cu cho skill viet-bai-facebook-fanpage. Chi dung thu vien chuan.

Lenh: pages | sync-accounts | search-images | download | upload | check | validate | draft | update | schedule | publish | status
Mac dinh bai dung o draft. schedule/publish chi chay khi user da duyet ro rang (--i-have-user-approval);
publish khong co co nay thi chi in loi nhac kem noi dung bai, khong dang.
Ket qua in ra JSON de agent doc.
"""
import argparse, json, mimetypes, os, sys, urllib.parse, urllib.request, urllib.error, unicodedata, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

SKILL = Path(__file__).resolve().parents[1]
SETTINGS = SKILL / "settings.json"
UA = "agoobi-fanpage-skill/0.1 (https://github.com/Agoobi/skills-hubs)"
ZERNIO_KEY = "ZERNIO_API_KEY"
ZERNIO_KEY_NAMES = [ZERNIO_KEY] + [f"{ZERNIO_KEY}_{i}" for i in range(2, 10)]
POST_URL = "https://zernio.com/dashboard/posts-all?post={post_id}"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def out(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def die(msg, code=1):
    out({"ok": False, "error": msg})
    sys.exit(code)


def load():
    if not SETTINGS.exists():
        die(f"Chua co {SETTINGS}. Copy settings.example.json -> settings.json roi dien key Zernio.")
    return json.loads(SETTINGS.read_text(encoding="utf-8"))


def save(cfg):
    SETTINGS.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def zkeys(cfg):
    """{ten bien: key} theo thu tu. Moi key la MOT tai khoan Zernio rieng, chi thay page va bai cua chinh no."""
    z, found = cfg.get("zernio", {}), {}
    for name in ZERNIO_KEY_NAMES:
        saved = z.get("api_key") if name == ZERNIO_KEY else (z.get("api_keys") or {}).get(name)
        key = (os.environ.get(name) or saved or "").strip()
        if not key or "DAN_KEY" in key:
            continue
        if not key.startswith("sk_"):
            die(f"{name} khong phai key Zernio (sk_...).")
        if key not in found.values():
            found[name] = key
    if not found:
        die("Thieu API key Zernio hop le (sk_...). Dien vao settings.json > zernio.api_key hoac env ZERNIO_API_KEY.")
    return found


def http(method, url, headers=None, body=None, raw=False, missing_ok=False):
    """raw=True: body la bytes, tra ve bytes. Nguoc lai body la JSON, tra ve JSON.
    missing_ok=True: 403/404 tra ve (ma loi, None) thay vi dung (bai nam o key Zernio khac)."""
    h = {"User-Agent": UA, **(headers or {})}
    data = None
    if raw:
        data = body
    elif body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = r.read()
            if raw:
                return r.status, txt
            return r.status, (json.loads(txt) if txt else {})
    except urllib.error.HTTPError as e:
        if missing_ok and e.code in (403, 404):
            return e.code, None
        die(f"HTTP {e.code} {url.split('?')[0]}: {e.read().decode(errors='replace')[:500]}")
    except OSError as e:  # gom URLError, het gio cho, mat ket noi
        die(f"Loi mang {url.split('?')[0]}: {getattr(e, 'reason', e)}")


def zapi(cfg, method, path, body=None, headers=None, key=None, missing_ok=False):
    """key: ten bien chua key (ZERNIO_API_KEY, ZERNIO_API_KEY_2, ...); bo trong = key dau tien."""
    keys = zkeys(cfg)
    name = key or next(iter(keys))
    if name not in keys:
        die(f"Page nay dung {name} nhung chua co key do. Them key roi chay: sync-accounts --write")
    base = cfg.get("zernio", {}).get("base_url", "https://zernio.com/api/v1").rstrip("/")
    return http(method, base + path, {"Authorization": f"Bearer {keys[name]}", **(headers or {})}, body,
                missing_ok=missing_ok)[1]


def find_post(cfg, post_id):
    """Tra (post, ten key) cua tai khoan Zernio dang giu bai nay."""
    names = list(zkeys(cfg))
    for name in names:
        res = zapi(cfg, "GET", f"/posts/{post_id}", key=name, missing_ok=len(names) > 1)
        if res is not None:
            return res.get("post", res), name
    die(f"Khong thay post {post_id} o key Zernio nao ({', '.join(names)}).")


def key_note(cfg, name):
    return {"zernio_key": name} if len(zkeys(cfg)) > 1 else {}


def page_of(cfg, alias):
    alias = alias or cfg.get("default_page")
    p = cfg.get("pages", {}).get(alias)
    if not p:
        die(f"Khong co page '{alias}'. Page da cau hinh: {list(cfg.get('pages', {}))}")
    if not p.get("account_id") or "ZERNIO_ACCOUNT_ID" in p["account_id"]:
        die(f"Page '{alias}' chua co account_id. Chay: sync-accounts --write")
    return alias, p


def cmd_pages(a):
    cfg = load()
    keys = ("label", "account_id", "timezone", "brand_voice", "audience", "default_cta", "hashtags", "avoid", "best_times")
    out({"default": cfg.get("default_page"),
         "pages": {k: {kk: v.get(kk) for kk in keys} for k, v in cfg.get("pages", {}).items()}})


def slug(text):
    """'ĐỨC DƯƠNG' -> 'duc-duong'"""
    t = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return "-".join("".join(c if c.isascii() and c.isalnum() else " " for c in t).split())[:40]


def cmd_sync(a):
    cfg = load()
    accs = [{"account_id": x["_id"], "name": x.get("displayName") or x.get("username"),
             "username": x.get("username"), "active": x.get("isActive"), **key_note(cfg, name)}
            for name in zkeys(cfg)
            for x in zapi(cfg, "GET", "/accounts?platform=facebook", key=name).get("accounts", [])]
    if a.write:
        pages = cfg.setdefault("pages", {})
        known = {p.get("account_id"): p for p in pages.values()}
        for x in accs:
            alias = slug(x["username"] or x["name"] or "") or x["account_id"]
            if x["account_id"] in known:
                known[x["account_id"]].pop("zernio_key", None)
                known[x["account_id"]].update({k: x[k] for k in ("zernio_key",) if k in x})
                continue
            if alias in pages:   # hai page trung ten: khong ghi de page da cau hinh
                alias = f"{alias}-{x['account_id'][-4:]}"
            pages[alias] = {"label": x["name"], "account_id": x["account_id"], "timezone": "Asia/Ho_Chi_Minh",
                            "brand_voice": "", "audience": "", "default_cta": "", "hashtags": [], "avoid": [], "best_times": [],
                            **{k: x[k] for k in ("zernio_key",) if k in x}}
        if not cfg.get("default_page") and pages:
            cfg["default_page"] = next(iter(pages))
        save(cfg)
    out({"facebook_accounts": accs, "written": a.write})


def cmd_search(a):
    res = []
    if a.source == "commons":
        q = urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                                    "gsrsearch": a.query, "gsrlimit": a.limit, "prop": "imageinfo",
                                    "iiprop": "url|extmetadata|size", "iiurlwidth": 1200})
        _, d = http("GET", "https://commons.wikimedia.org/w/api.php?" + q)
        for p in (d.get("query", {}).get("pages", {}) or {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            m = ii.get("extmetadata", {})
            if not ii.get("thumburl"):
                continue
            res.append({"title": p["title"], "url": ii["thumburl"], "width": ii.get("thumbwidth"),
                        "license": m.get("LicenseShortName", {}).get("value"),
                        "author": m.get("Artist", {}).get("value"), "page": ii.get("descriptionurl"),
                        "source": "wikimedia-commons"})
    else:
        q = urllib.parse.urlencode({"q": a.query, "page_size": a.limit, "license_type": "commercial"})
        _, d = http("GET", "https://api.openverse.org/v1/images/?" + q)
        for r in d.get("results", []):
            res.append({"title": r.get("title"), "url": r.get("url"),
                        "license": f"{r.get('license')} {r.get('license_version')}", "author": r.get("creator"),
                        "page": r.get("foreign_landing_url"), "source": "openverse/" + str(r.get("source"))})
    out({"query": a.query,
         "note": "Kiem tra giay phep; ghi credit neu CC-BY/CC-BY-SA. Anh co nguoi/thuong hieu: can than quyen hinh anh.",
         "results": res})


def cmd_download(a):
    dest = SKILL / "downloads"
    dest.mkdir(exist_ok=True)
    name = a.name or Path(urllib.parse.urlparse(a.url).path).name or "image.jpg"
    _, data = http("GET", a.url, raw=True)
    f = dest / name
    f.write_bytes(data)
    out({"path": str(f), "bytes": len(data)})


def upload(cfg, path, key=None):
    p = Path(path)
    ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    pre = zapi(cfg, "POST", "/media/presign", {"filename": p.name, "contentType": ctype, "size": p.stat().st_size}, key=key)
    http("PUT", pre["uploadUrl"], {"Content-Type": ctype}, p.read_bytes(), raw=True)
    # Docs API ghi publicUrl, skill chinh thuc cua Zernio ghi fileUrl: nhan ca hai
    url = pre.get("publicUrl") or pre.get("fileUrl")
    if not url:
        die(f"Presign khong tra ve publicUrl/fileUrl: {list(pre)}")
    return {"type": "video" if ctype.startswith("video") else "image", "url": url}


def cmd_upload(a):
    cfg = load()
    out({"mediaItem": upload(cfg, a.file, page_of(cfg, a.page)[1].get("zernio_key") if a.page else None)})


def build_post(cfg, a, state):
    alias, page = page_of(cfg, a.page)
    content = Path(a.content_file).read_text(encoding="utf-8").strip()
    if not content:
        die("Noi dung bai rong.")
    key = page.get("zernio_key")
    media = [upload(cfg, m, key) if Path(m).exists() else {"type": "image", "url": m} for m in (a.media or [])]
    target = {"platform": "facebook", "accountId": page["account_id"]}
    if a.first_comment:
        target["platformSpecificData"] = {"firstComment": a.first_comment}
    body = {"content": content, "platforms": [target]}
    if media:
        body["mediaItems"] = media
    body.update(state)
    return alias, body, key


def post_url(cfg, post_id):
    return cfg.get("zernio", {}).get("post_url_template", POST_URL).replace("{post_id}", str(post_id))


def finish(cfg, alias, post, extra=None):
    p = post.get("post", post)
    out({"ok": True, "page": alias, "post_id": p.get("_id"), "status": p.get("status"),
         "post_url": post_url(cfg, p.get("_id")),
         "note": "Gui post_url cho user de mo bai tren Zernio, kiem tra va Publish bang tay.", **(extra or {})})


def create_post(cfg, body, key):
    # Idempotency-Key: retry trong 24h tra ve post cu, khong tao trung
    return zapi(cfg, "POST", "/posts", body, {"Idempotency-Key": str(uuid.uuid4())}, key=key)


def cmd_validate(a):
    """Dry-run qua /tools/validate/post: khong tao post, khong dang."""
    cfg = load()
    a.media = [m for m in (a.media or []) if not Path(m).exists()]  # validate khong xu ly file local
    alias, body, key = build_post(cfg, a, {})
    out({"page": alias, "result": zapi(cfg, "POST", "/tools/validate/post", body, key=key)})


def cmd_draft(a):
    cfg = load()
    # isDraft: true thang publishNow va scheduledFor -> post chi duoc luu, khong bao gio dang
    alias, body, key = build_post(cfg, a, {"isDraft": True})
    finish(cfg, alias, create_post(cfg, body, key), {
        **key_note(cfg, key or ZERNIO_KEY),
        "intended_time": a.intended_time,
        "note": "Gui post_url cho user kiem tra. User tu bam Publish tren Zernio, hoac muon dang ngay thi chay: publish <post_id>"})


def cmd_schedule(a):
    """Chi chay SAU KHI user da duyet ro rang viec len lich."""
    if not a.i_have_user_approval:
        die("Tu choi: len lich can user duyet ro rang. Mac dinh chi tao draft.")
    cfg = load()
    _, page = page_of(cfg, a.page)
    tz = a.timezone or page.get("timezone", "Asia/Ho_Chi_Minh")
    # Zernio dang NGAY neu scheduledFor da qua -> phai chan
    try:
        when = datetime.fromisoformat(a.time.replace("Z", "+00:00"))
        if when.tzinfo is None:
            when = when.replace(tzinfo=ZoneInfo(tz))
    except (ValueError, KeyError) as e:
        die(f"Gio khong hop le ({a.time}, {tz}): {e}")
    if when <= datetime.now(timezone.utc) + timedelta(minutes=5):
        die(f"Tu choi: {when.isoformat()} da qua hoac qua sat hien tai; Zernio se dang ngay lap tuc.")
    alias, body, key = build_post(cfg, a, {"scheduledFor": when.isoformat(), "timezone": tz})
    finish(cfg, alias, create_post(cfg, body, key),
           {"scheduled_for": when.isoformat(), **key_note(cfg, key or ZERNIO_KEY)})


def account_id(p):
    acc = p.get("accountId")
    return acc.get("_id") if isinstance(acc, dict) else acc


def cmd_publish(a):
    """Dang NGAY mot draft. Khong co --i-have-user-approval: chi doc draft va in loi nhac de user duyet."""
    cfg = load()
    cur, key = find_post(cfg, a.post_id)
    if cur.get("status") != "draft":
        die(f"Tu choi: post {a.post_id} dang o trang thai '{cur.get('status')}', chi dang duoc draft. "
            f"Xem tren Zernio: {post_url(cfg, a.post_id)}")
    labels = {p.get("account_id"): p.get("label") or k for k, p in cfg.get("pages", {}).items()}
    targets = cur.get("platforms", [])
    pages = [labels.get(account_id(p)) or f"{p.get('platform')} {account_id(p)}" for p in targets]
    if not a.i_have_user_approval:
        out({"ok": False, "needs_approval": True, "post_id": a.post_id, "pages": pages,
             "content": cur.get("content"), "media": [m.get("url") for m in cur.get("mediaItems") or []],
             "first_comment": [(p.get("platformSpecificData") or {}).get("firstComment") for p in targets],
             "post_url": post_url(cfg, a.post_id),
             "reminder": f"⚠️ Bài sẽ lên {', '.join(pages)} NGAY, khách thấy liền. Kiểm lại giá, khuyến mãi, "
                         "số điện thoại, link và ảnh. Đúng hết thì trả lời \"đăng\".",
             "note": "CHUA DANG. Gui nguyen van reminder + noi dung cho user, cho tra loi, roi chay lai voi --i-have-user-approval."})
        return
    # Khong gui platforms: Zernio giu nguyen page va first comment cua draft
    res = zapi(cfg, "PUT", f"/posts/{a.post_id}", {"isDraft": False, "publishNow": True}, key=key)
    p = res.get("post", res)
    status = p.get("status")
    failed = status in ("failed", "partial", "draft")
    if status == "published":
        note = "Da dang. Gui live_urls cho user."
    elif failed:
        note = "CHUA dang het. Bao loi nguyen van cho user, xu ly tren Zernio; khong tao post moi."
    else:
        note = "Zernio dang xu ly, CHUA chac da len trang. Chay status sau vai phut; khong dang lai."
    out({"ok": status == "published", "post_id": a.post_id, "status": status, "pages": pages,
         "live_urls": [x["platformPostUrl"] for x in p.get("platforms", []) if x.get("platformPostUrl")],
         "errors": [x["errorMessage"] for x in p.get("platforms", []) if x.get("errorMessage")],
         "post_url": post_url(cfg, a.post_id), "note": note})
    if failed:
        sys.exit(1)


def cmd_check(a):
    """Kiem tra key, goi cuoc va tinh trang ket noi cac page. Chi doc."""
    cfg = load()
    res = {name: {"usage": zapi(cfg, "GET", "/usage-stats", key=name),
                  "health": zapi(cfg, "GET", "/accounts/health", key=name)} for name in zkeys(cfg)}
    out({"keys": res} if len(res) > 1 else next(iter(res.values())))


def cmd_update(a):
    """Sua draft da tao (noi dung, anh, first comment). Chi ap dung cho post dang o trang thai draft."""
    if not (a.content_file or a.media is not None or a.first_comment is not None):
        die("Khong co gi de cap nhat: can --content-file, --media hoac --first-comment.")
    cfg = load()
    cur, key = find_post(cfg, a.post_id)
    if cur.get("status") != "draft":
        die(f"Tu choi: post {a.post_id} dang o trang thai '{cur.get('status')}', chi duoc sua draft.")
    # isDraft: true giu post o trang thai draft; khong bao gio gui scheduledFor/publishNow
    body = {"isDraft": True}
    if a.content_file:
        content = Path(a.content_file).read_text(encoding="utf-8").strip()
        if not content:
            die("Noi dung bai rong.")
        body["content"] = content
    if a.media is not None:  # --media khong kem gia tri = xoa het anh
        body["mediaItems"] = [upload(cfg, m, key) if Path(m).exists() else {"type": "image", "url": m} for m in a.media]
    if a.first_comment is not None:  # --first-comment "" = xoa comment
        platforms = []
        for p in cur.get("platforms", []):
            psd = dict(p.get("platformSpecificData") or {})
            if p.get("platform") == "facebook":
                if a.first_comment:
                    psd["firstComment"] = a.first_comment
                else:
                    psd.pop("firstComment", None)
            platforms.append({"platform": p.get("platform"), "accountId": account_id(p),
                              **({"platformSpecificData": psd} if psd else {})})
        body["platforms"] = platforms
    res = zapi(cfg, "PUT", f"/posts/{a.post_id}", body, key=key)
    p = res.get("post", res)
    if p.get("status") != "draft":
        die(f"Canh bao: sau khi cap nhat post o trang thai '{p.get('status')}', kiem tra ngay tren Zernio.")
    out({"ok": True, "post_id": a.post_id, "status": p.get("status"), "post_url": post_url(cfg, a.post_id),
         "updated": [k for k in ("content", "mediaItems", "platforms") if k in body],
         "note": "Draft da duoc cap nhat tai cho, khong tao post moi."})


def cmd_status(a):
    cfg = load()
    post, key = find_post(cfg, a.post_id)
    out({"post_url": post_url(cfg, a.post_id), **key_note(cfg, key), "post": post})


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("pages").set_defaults(f=cmd_pages)
    s = sp.add_parser("sync-accounts")
    s.add_argument("--write", action="store_true")
    s.set_defaults(f=cmd_sync)
    s = sp.add_parser("search-images")
    s.add_argument("query")
    s.add_argument("--source", choices=["commons", "openverse"], default="commons")
    s.add_argument("--limit", type=int, default=8)
    s.set_defaults(f=cmd_search)
    s = sp.add_parser("download")
    s.add_argument("url")
    s.add_argument("--name")
    s.set_defaults(f=cmd_download)
    s = sp.add_parser("upload")
    s.add_argument("file")
    s.add_argument("--page", help="Page se dung anh nay (can khi co nhieu key Zernio)")
    s.set_defaults(f=cmd_upload)
    sp.add_parser("check").set_defaults(f=cmd_check)
    for n, f in (("validate", cmd_validate), ("draft", cmd_draft), ("schedule", cmd_schedule)):
        s = sp.add_parser(n)
        s.add_argument("--page")
        s.add_argument("--content-file", required=True)
        s.add_argument("--media", nargs="*", help="Duong dan file local hoac URL anh")
        s.add_argument("--first-comment")
        if n == "draft":
            s.add_argument("--intended-time", help="Gio user muon dang (chi ghi chu, KHONG len lich)")
        elif n == "schedule":
            s.add_argument("--time", required=True, help="ISO 8601, vd 2026-10-10T20:00:00")
            s.add_argument("--timezone")
            s.add_argument("--i-have-user-approval", action="store_true")
        s.set_defaults(f=f)
    s = sp.add_parser("update", help="Sua draft da tao, giu nguyen trang thai draft")
    s.add_argument("post_id")
    s.add_argument("--content-file")
    s.add_argument("--media", nargs="*", help="Thay toan bo anh; de trong de xoa anh")
    s.add_argument("--first-comment", help='Dat first comment; "" de xoa')
    s.set_defaults(f=cmd_update)
    s = sp.add_parser("publish", help="Dang NGAY mot draft; thieu --i-have-user-approval thi chi in loi nhac")
    s.add_argument("post_id")
    s.add_argument("--i-have-user-approval", action="store_true")
    s.set_defaults(f=cmd_publish)
    s = sp.add_parser("status")
    s.add_argument("post_id")
    s.set_defaults(f=cmd_status)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
