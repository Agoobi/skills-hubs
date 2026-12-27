#!/usr/bin/env python3
"""Lay du lieu cong khai Facebook (Trang, bai viet, binh luan, nhom, video) va Google Search qua Data API TramAgent.

Chi can Python 3 (thu vien chuan). Key doc tu bien moi truong TRAM_CRAWL_KEY (tc_...), khong bao gio in ra.
Tai lieu API: https://tramagent.com/crawl-api.md

Gia: 150 VND moi trang ket qua. Loi, trang thai job, doc lai ket qua: 0 VND.
Chay: python3 -I scripts/tram_data.py <lenh> ...   (xem `-h`)
"""
import argparse
import csv
import datetime as dt
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("TRAM_CRAWL_URL", "https://tramagent.com/api/crawl/v1").rstrip("/")
PRICE = 150                      # VND moi trang
OUT_DIR = os.path.expanduser(os.environ.get("TRAM_DATA_OUT_DIR") or "~/.hermes/du-lieu-facebook-google")
CONFIRM_VND = int(os.environ.get("CRAWL_CONFIRM_VND") or 5100)   # tren muc nay phai co --yes (nguoi dung da dong y)
MAX_DIRECT_PAGES = 10            # nhieu hon thi dung job
REQ_TIMEOUT = 120                # mot request co the mat toi 105s
DEADLINE = time.time() + float(os.environ.get("CRAWL_DEADLINE_S") or 170)   # Hermes cat lenh o 180s
UA = "hermes-du-lieu-facebook-google/0.1"
# So ket qua moi trang (theo tai lieu), de uoc tien.
PER_PAGE = {"posts": 3, "reels": 10, "videos": 8, "photos": 8, "events": 8, "ads": 30, "comments": 10,
            "replies": 10, "google": 10}
# Gioi han so luong tung phan cua job: (it nhat, nhieu nhat)
LIMITS = {"posts": (3, 1000), "reels": (3, 1000), "videos": (3, 1000), "photos": (3, 1000), "events": (3, 500),
          "ads": (10, 5000), "comments": (3, 3000)}
for _s in (sys.stdout, sys.stderr):   # -I bo qua PYTHONUTF8: ep UTF-8 de tieng Viet khong vo
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def die(msg, code=1):
    print(f"LOI: {msg}", file=sys.stderr)
    sys.exit(code)


def key():
    k = os.environ.get("TRAM_CRAWL_KEY", "").strip()
    if not k:
        die("chua co TRAM_CRAWL_KEY. Nguoi van hanh them vao ~/.hermes/.env (dong TRAM_CRAWL_KEY=tc_...) roi restart gateway. "
            "Khong xin nguoi dung dan key vao chat.")
    if not k.startswith("tc_"):
        die("TRAM_CRAWL_KEY phai bat dau bang tc_ (key Data API, khong phai key model sk-...)")
    return k


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(f"HTTP {status} {code}: {message}")
        self.code = code


HINT = {
    "invalid_key": "key sai, da tat hoac da xoa: tao key moi o tramagent.com/crawl/keys",
    "insufficient_balance": "vi TramAgent het tien: nap them o tramagent.com/nap-tien (khong thu lai)",
    "key_limit": "key cham muc chi toi da: nang muc o tramagent.com/crawl/keys",
    "bad_request": "tham so sai, doc message, dung thu lai y nguyen",
    "forbidden": "noi dung rieng tu hoac bi han che (nhom kin, trang ca nhan): bo qua, khong thu lai",
    "not_found": "khong co Trang / bai viet / yeu cau nay, kiem lai link",
    "not_running": "job da ket thuc roi, xem bang lenh `job <id>`",
    "too_many": "qua 8 request cung luc hoac qua 5 job dang chay: doi roi thu lai",
    "disabled": "dich vu tam dung, thu lai sau vai phut",
    "provider_credits": "dich vu tam dung, thu lai sau vai phut",
}


def call(method, path, params=None, body=None):
    """Chi thu lai 429 va 5xx (server da tra loi loi = khong tinh tien). Mat ket noi / het gio phia minh thi
    KHONG tu gui lai: request co the da chay va da tru tien."""
    url = BASE + path
    q = {k: ("true" if v is True else v) for k, v in (params or {}).items() if v not in (None, "", False)}
    if q:
        url += "?" + urllib.parse.urlencode(q)
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": f"Bearer {key()}", "Accept": "application/json", "User-Agent": UA}
    if data is not None:
        headers["Content-Type"] = "application/json"
    delay = 2
    while True:
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=max(10, min(REQ_TIMEOUT, DEADLINE - time.time()))) as r:
                txt = r.read().decode("utf-8", "replace")
                return json.loads(txt) if txt.strip() else {}
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8", "replace")
            try:
                err = json.loads(txt).get("error") or {}
            except Exception:
                err = {}
            if (e.code == 429 or e.code >= 500) and time.time() + delay + 15 < DEADLINE:
                print(f"  ({e.code} {err.get('code', '')}, thu lai sau {delay}s)", file=sys.stderr)
                time.sleep(delay)
                delay *= 2
                continue
            raise ApiError(e.code, err.get("code", "http_error"), err.get("message", txt[:300]))
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            look = "`jobs`" if method == "POST" else "`history --limit 5` (doc lai bang `request <id>`)"
            raise ApiError(0, "network", f"mat ket noi hoac het gio ({e}). Yeu cau co the da chay va da tinh tien: "
                                         f"xem {look} truoc khi gui lai (mien phi)")


def fail(e):
    hint = HINT.get(e.code, "")
    die(f"{e}" + (f" -> {hint}" if hint else ""), 2)


def api(method, path, params=None, body=None):
    try:
        return call(method, path, params, body)
    except ApiError as e:
        fail(e)


# ---------- dinh dang ----------

def short(s, n):
    s = re.sub(r"\s+", " ", str("" if s is None else s)).strip().replace("|", "/")
    return s if len(s) <= n else s[: n - 1] + "…"


def money(v):
    try:
        return f"{int(float(v)):,} d".replace(",", ".")
    except Exception:
        return "?"


def num(v):
    return "" if v is None else str(v)


COLS = {
    "google": [("Hang", "position", 4), ("Tieu de", "title", 60), ("Ten mien", "domain", 30), ("Loai", "site", 8), ("Link", "url", 200)],
    "comment": [("Ngay", "at", 10), ("Nguoi viet", "author", 24), ("Noi dung", "text", 140), ("Cam xuc", "reactions", 8), ("Tra loi", "replies", 8)],
    "event": [("Ngay", "at", 10), ("Su kien", "name", 60), ("Noi to chuc", "place", 40), ("Link", "url", 200)],
    "ad": [("Chay tu", "start", 10), ("Trang", "pageName", 28), ("Noi dung", "text", 70), ("Ban", "copies", 5), ("Link", "url", 200)],
    "post": [("Loai", "type", 6), ("Ngay", "at", 10), ("Nguoi dang", "author", 24), ("Noi dung", "text", 80), ("Cam xuc", "reactions", 9),
             ("BL", "comments", 7), ("Chia se", "shares", 7), ("Xem", "views", 9), ("Link", "url", 200)],
}
SINGLE = ("profile", "postinfo", "group", "answer")


def kind(row):
    t = row.get("type")
    if t in ("google", "event"):
        return t
    if t in ("comment", "reply"):
        return "comment"
    if "pageName" in row or "copies" in row:
        return "ad"
    return "post"


def show_one(d):
    """In doi tuong don (Trang, bai viet, nhom), bo truong trong va link anh dai."""
    d = {k: v for k, v in d.items() if v not in (None, "", [], {}) and k not in ("avatar", "cover", "feedbackId", "raw")}
    print(json.dumps(d, ensure_ascii=False, indent=1)[:9000])


def table(rows, limit):
    groups = {}
    for r in rows:
        groups.setdefault("single" if r.get("type") in SINGLE else kind(r), []).append(r)
    if not rows:
        print("(khong co ket qua nao)")
    for k, part in groups.items():
        if k == "single":
            for r in part:
                show_one(r)
            continue
        cols = COLS[k]
        print("| # | " + " | ".join(c[0] for c in cols) + " |")
        print("|---" * (len(cols) + 1) + "|")
        for i, r in enumerate(part[:limit], 1):
            print(f"| {i} | " + " | ".join(short(num(r.get(f)), n) if f != "at" else str(r.get("at") or r.get("when") or "")[:10]
                                           for _, f, n in cols) + " |")
        if len(part) > limit:
            print(f"... con {len(part) - limit} dong nua trong file.")


FIRST = ["type", "position", "at", "when", "author", "name", "title", "text", "reactions", "comments", "shares", "views",
         "replies", "domain", "site", "url", "id"]


def cell(v):
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        v = json.dumps(v, ensure_ascii=False)
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v          # noi dung nguoi la viet: chan cong thuc khi mo bang Excel
    return v


def save(rows, name, meta):
    os.makedirs(OUT_DIR, exist_ok=True)
    slug = re.sub(r"[^\w-]+", "-", re.sub(r"^https?://(www\.|m\.)?", "", str(name).lower()), flags=re.U).strip("-")[:50] or "ket-qua"
    base = stem = os.path.join(OUT_DIR, f"{dt.datetime.now():%Y%m%d-%H%M%S}-{slug}")
    n = 2
    while os.path.exists(stem + ".json"):
        stem, n = f"{base}-{n}", n + 1
    with open(stem + ".json", "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "data": rows}, f, ensure_ascii=False, indent=1)
    keys = {k for r in rows for k in r} - {"raw", "feedbackId", "token"}
    cols = [c for c in FIRST if c in keys] + sorted(keys - set(FIRST))
    with open(stem + ".csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([cell(r.get(c)) for c in cols])
    print(f"File: {stem}.json va {stem}.csv")
    return stem


def confirm(vnd, what):
    if vnd > CONFIRM_VND and not ARGS.yes:
        die(f"{what} ton khoang {money(vnd)}: hoi nguoi dung truoc, dong y thi chay lai kem --yes")


# ---------- lay truc tiep ----------

def one(path, params, name):
    body = api("GET", path, params)
    d = body.get("data") or {}
    print(f"Ton: {money(body.get('cost') or 0)} | So du: {money(body.get('balance'))} | request_id: {body.get('request_id') or '-'}")
    if d:
        save([d], name, {"params": params, "cost": body.get("cost"), "request_ids": [body.get("request_id")]})
        show_one(d)
    return d


def paged(path, params, name):
    pages = ARGS.pages
    if not 1 <= pages <= MAX_DIRECT_PAGES:
        die(f"--pages tu 1 toi {MAX_DIRECT_PAGES}. Lay nhieu hon thi dung `job-create` (chay nen, tu thu lai).")
    confirm(pages * PRICE, f"{pages} trang")
    rows, cursor, cost, bal, ids, err = [], None, 0, None, [], None
    for i in range(pages):
        try:
            body = call("GET", path, dict(params, cursor=cursor))
        except ApiError as e:
            if not rows:
                fail(e)
            err = e              # giu cac trang da tra tien, bao loi o cuoi
            break
        rows += body.get("data") or []
        cost += int(body.get("cost") or 0)
        bal = body.get("balance", bal)
        if body.get("request_id"):
            ids.append(str(body["request_id"]))
        cursor = body.get("cursor")
        if not cursor:
            break
        if i + 1 < pages and DEADLINE - time.time() < 60:
            print("het gio lenh, dung o day. Muon lay tiep thi dung `job-create`.")
            break
    print(f"Lay {len(rows)} ket qua | Ton: {money(cost)} | So du: {money(bal)} | request_id: {','.join(ids) or '-'}")
    save(rows, name, {"params": params, "cost": cost, "request_ids": ids, "next_cursor": cursor})
    if cursor and not err:
        print("Con trang sau: chay lai voi --pages lon hon (tinh tien lai tu trang 1), hoac dung `job-create`.")
    table(rows, ARGS.show)
    if err:
        print(f"DUNG GIUA CHUNG: {err}. Phan da lay van luu o file tren.", file=sys.stderr)
        sys.exit(2)


def fb_url(u, what="Trang"):
    if not re.match(r"https?://([\w-]+\.)*(facebook\.com|fb\.com|fb\.watch|fb\.me)/\S+", u or ""):
        die(f"can link {what} Facebook day du, vd https://www.facebook.com/ten-trang")
    return u


def cmd_balance(a):
    print(json.dumps(api("GET", "/balance"), ensure_ascii=False))


def cmd_page(a):
    one("/facebook/profile", {"url": fb_url(a.url), "get_business_hours": a.hours, "cache_max_age": a.cache}, a.url)


def _section(part):
    return lambda a: paged(f"/facebook/profile/{part}", {"url": fb_url(a.url)}, f"{a.url}-{part}")


cmd_posts, cmd_reels, cmd_videos, cmd_photos, cmd_events = map(_section, ("posts", "reels", "videos", "photos", "events"))


def cmd_post(a):
    one("/facebook/post", {"url": fb_url(a.url, "bai viet"), "get_transcript": a.transcript}, a.url)


def cmd_transcript(a):
    body = api("GET", "/facebook/post/transcript", {"url": fb_url(a.url, "video")})
    d = body.get("data")
    t = d.get("transcript") or d.get("text") if isinstance(d, dict) else d
    print(f"Ton: {money(body.get('cost') or 0)}")
    print(t if isinstance(t, str) and t else json.dumps(t, ensure_ascii=False) if t else "(video khong co loi thoai, khong tinh phi)")


def cmd_comments(a):
    paged("/facebook/post/comments", {"url": fb_url(a.url, "bai viet"), "sort": a.sort}, f"{a.url}-comments")


def cmd_replies(a):
    with open(a.file, encoding="utf-8") as f:
        rows = [r for r in json.load(f).get("data", []) if r.get("type") == "comment"]
    if not 1 <= a.row <= len(rows):
        die(f"--row tu 1 toi {len(rows)} (so thu tu binh luan trong bang)")
    c = rows[a.row - 1]
    if not (c.get("token") and c.get("feedbackId")):
        die("binh luan nay khong co tra loi de lay")
    paged("/facebook/post/comments/replies", {"feedback_id": c["feedbackId"], "expansion_token": c["token"]}, "replies")


def cmd_group(a):
    one("/facebook/group", {"url": fb_url(a.url, "nhom")}, a.url)


def cmd_group_posts(a):
    paged("/facebook/group/posts", {"url": fb_url(a.url, "nhom"), "sort_by": GROUP_SORT.get(a.sort)}, f"{a.url}-posts")


def cmd_find_videos(a):
    paged("/facebook/videos/search", {"query": a.query}, f"video-{a.query}")


def cmd_answers(a):
    one("/facebook/answers", {"url": fb_url(a.url, "fb-answers")}, a.url)


def region(a):
    return None if a.region.upper() == "ALL" else a.region.upper()


def cmd_google(a):
    paged("/google/search", {"query": a.query, "region": region(a), "date_posted": a.date}, f"google-{a.query}")


# ---------- job chay nen ----------

GROUP_SORT = {"moi": "CHRONOLOGICAL", "hoat-dong": "RECENT_ACTIVITY", "noi-bat": "TOP_POSTS", "rao-vat": "CHRONOLOGICAL_LISTINGS"}


def cmd_job_create(a):
    body, est = {}, 0
    if a.type in ("page", "post", "group"):
        allowed = {"page": ("posts", "reels", "videos", "photos", "events", "ads"), "post": ("comments",), "group": ("posts",)}[a.type]
        default = {"page": {"posts": 30, "reels": 20}, "post": {"comments": 100}, "group": {"posts": 30}}[a.type]
        want = {p: getattr(a, p) for p in LIMITS if getattr(a, p) is not None}
        bad = [p for p in want if p not in allowed]
        if bad:
            die(f"job {a.type} khong co phan {', '.join('--' + b for b in bad)} (chi co {', '.join('--' + p for p in allowed)})")
        if a.transcript and a.type != "post":
            die("--transcript chi dung cho job post")
        for p, n in want.items():
            lo, hi = LIMITS[p]
            if not lo <= n <= hi:
                die(f"--{p} tu {lo} toi {hi}")
        if not want and not a.transcript:
            want = default       # ghi ro so luong mac dinh, khong de server tu chon
        params = dict({"url": fb_url(a.target)}, **want)
        est = PRICE + sum(math.ceil(n / PER_PAGE[p]) * PRICE for p, n in want.items())
        if a.transcript:
            params["transcript"], est = True, est + PRICE
        if a.type == "post" and a.sort:
            params["sort"] = a.sort
        if a.type == "group" and a.sort:
            params["sort_by"] = GROUP_SORT.get(a.sort) or die(f"--sort cua nhom: {', '.join(GROUP_SORT)}")
        body = {"type": f"fb_{a.type}", "params": params}
    elif a.type == "google":
        n = a.max or 30
        if not 10 <= n <= 110:
            die("--max cua google tu 10 toi 110")
        est = math.ceil(n / PER_PAGE["google"]) * PRICE
        body = {"type": "google_search", "max_items": n,
                "params": {k: v for k, v in (("query", a.target), ("region", region(a)), ("date_posted", a.date)) if v}}
    else:
        n = a.max or 40
        if not 3 <= n <= 500:
            die("--max cua find-videos tu 3 toi 500")
        est = math.ceil(n / PER_PAGE["videos"]) * PRICE
        body = {"type": "fb_search_videos", "params": {"query": a.target}, "max_items": n}
    confirm(est, "job nay")
    j = api("POST", "/jobs", body=body)
    j = j.get("data", j)
    print(f"Tao job {j.get('id')} | {j.get('status')} | khoang {money(est)} (het ket qua som thi tra it hon, trang it ket qua thi nhieu hon)")
    print(f"Theo doi: job-wait {j.get('id')}")


def show_job(j):
    print(f"Job {j.get('id')} | {j.get('type')} | {j.get('status')} | {j.get('items', 0)} ket qua | {j.get('pages', 0)} trang | "
          f"ton {money(j.get('cost') or 0)}" + (f" | dung vi: {j['stop_reason']}" if j.get("stop_reason") else "")
          + (f" | dang thu lai lan {j['retries']}" if j.get("retries") else ""))
    for p in j.get("parts") or []:
        if p.get("note"):
            print(f"  - {p.get('part')}: {p.get('items', 0)} ket qua, {p['note']}")


def cmd_job(a):
    j = api("GET", f"/jobs/{a.id}")
    show_job(j.get("data", j))


def cmd_job_wait(a):
    last = None
    while True:
        j = api("GET", f"/jobs/{a.id}")
        j = j.get("data", j)
        now = (j.get("status"), j.get("items"))
        if now != last:
            show_job(j)
            last = now
        if j.get("status") not in ("queued", "running"):
            break
        if time.time() + 10 > DEADLINE:
            print(f"chua xong: chay lai `job-wait {a.id}`")
            return
        time.sleep(8)
    if j.get("items"):
        print(f"Lay ket qua (mien phi): job-items {a.id}")


def cmd_job_items(a):
    rows, after = [], None
    while True:
        body = api("GET", f"/jobs/{a.id}/items", {"limit": 500, "after": after, "query": a.query, "part": a.part})
        rows += body.get("data") or []
        after = body.get("next")
        if not after:
            break
    print(f"Job {a.id}: {len(rows)} ket qua (mien phi)")
    save(rows, "-".join(filter(None, ("job", a.id[-12:], a.part, a.query))), {"job_id": a.id, "part": a.part, "query": a.query})
    table(rows, a.show)


def cmd_job_cancel(a):
    j = api("POST", f"/jobs/{a.id}/cancel")
    show_job(j.get("data", j))


def cmd_jobs(a):
    for j in api("GET", "/jobs", {"limit": a.limit}).get("data") or []:
        print(f"- {j.get('id')} {j.get('type')} {short(j.get('title'), 50)} | {j.get('status')} | {j.get('items', 0)} ket qua | "
              f"{money(j.get('cost') or 0)} | {j.get('created_at') or ''}")


def cmd_history(a):
    for r in api("GET", "/requests", {"limit": a.limit}).get("data") or []:
        print(json.dumps({k: r.get(k) for k in ("id", "created_at", "endpoint", "status", "cost", "query", "params", "items")
                          if r.get(k) is not None}, ensure_ascii=False))


def cmd_request(a):
    d = api("GET", f"/requests/{a.id}").get("data") or {}
    res = d.get("result")
    if isinstance(res, dict) and "data" in res:
        res = res["data"]
    rows = res if isinstance(res, list) else [res] if isinstance(res, dict) and res else []
    print(json.dumps(d.get("request"), ensure_ascii=False))
    if rows:
        save(rows, f"request-{a.id[-12:]}", {"request_id": a.id})
        table(rows, a.show)
    else:
        print("(khong con ket qua da luu cho request nay)")


def cmd_top(a):
    with open(a.file, encoding="utf-8") as f:
        rows = [r for r in json.load(f).get("data", []) if r.get(a.by) is not None]
    rows.sort(key=lambda r: float(r[a.by]), reverse=True)
    print(f"{len(rows)} ket qua co so `{a.by}`, xep giam dan:")
    table(rows, a.show)


def main():
    global ARGS
    ap = argparse.ArgumentParser(description="Du lieu cong khai Facebook + Google qua TramAgent Data API")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def cmd(name, help_, target=None, pages=False, show=False):
        p = sub.add_parser(name, help=help_)
        if target:
            p.add_argument(target)
        if pages:
            p.add_argument("--pages", type=int, default=1, help="so trang, 150 d moi trang (mac dinh 1)")
            p.add_argument("--yes", action="store_true", help="nguoi dung da dong y muc chi")
        if pages or show:
            p.add_argument("--show", type=int, default=15, help="so dong in ra bang")
        return p

    cmd("balance", "so du vi (mien phi)")
    p = cmd("page", "thong tin Trang: theo doi, lien he, gio mo cua, co chay quang cao khong (150 d)", "url")
    p.add_argument("--hours", action="store_true", help="kem gio mo cua")
    p.add_argument("--cache", choices=["1d", "3d", "7d", "14d", "30d"], help="chap nhan ban luu gan day")
    for n, h in (("posts", "bai viet cua Trang (~3/trang)"), ("reels", "reels (~10/trang)"), ("videos", "video (~8/trang)"),
                 ("photos", "anh (~8/trang)"), ("events", "su kien (~8/trang)")):
        cmd(n, h, "url", pages=True)
    cmd("post", "mot bai viet / reel / video (150 d)", "url").add_argument("--transcript", action="store_true", help="kem loi thoai")
    cmd("transcript", "loi thoai video (0 d neu khong co)", "url")
    cmd("comments", "binh luan cua bai (~10/trang)", "url", pages=True).add_argument("--sort", choices=["most_relevant", "all"])
    p = cmd("replies", "tra loi cua mot binh luan trong file da lay", "file", pages=True)
    p.add_argument("--row", type=int, required=True, help="so thu tu binh luan trong bang")
    cmd("group", "thong tin nhom (150 d)", "url")
    cmd("group-posts", "bai trong nhom cong khai (~3/trang)", "url", pages=True).add_argument("--sort", choices=list(GROUP_SORT))
    cmd("find-videos", "tim video Facebook theo tu khoa (~8/trang)", "query", pages=True)
    cmd("answers", "bai tong hop Facebook Answers (150 d)", "url")
    p = cmd("google", "ket qua Google (~10/trang)", "query", pages=True)
    p2 = sub.add_parser("job-create", help="chay nen, lay nhieu ket qua / nhieu phan")
    p2.add_argument("type", choices=["page", "post", "group", "google", "find-videos"])
    p2.add_argument("target", help="link Facebook, hoac tu khoa")
    for part in LIMITS:
        p2.add_argument(f"--{part}", type=int, help="so luong %d-%d" % LIMITS[part])
    p2.add_argument("--transcript", action="store_true")
    p2.add_argument("--sort")
    p2.add_argument("--max", type=int, help="so ket qua (google 10-110, find-videos 3-500)")
    p2.add_argument("--yes", action="store_true", help="nguoi dung da dong y muc chi")
    for x in (p, p2):
        x.add_argument("--region", default="VN", help="ma nuoc 2 chu, ALL = khong gioi han (mac dinh VN)")
        x.add_argument("--date", choices=["last-hour", "last-day", "last-week", "last-month", "last-year"])
    for n, h in (("job", "trang thai job"), ("job-wait", "cho job toi ~170s"), ("job-cancel", "dung job, giu phan da lay")):
        cmd(n, h, "id")
    p = cmd("job-items", "tai ket qua job ve file (mien phi)", "id", show=True)
    p.add_argument("--part", help="posts, reels, videos, photos, events, ads, comments")
    p.add_argument("--query", help="loc theo noi dung")
    cmd("jobs", "danh sach job (mien phi)").add_argument("--limit", type=int, default=10)
    cmd("history", "nhat ky request (mien phi)").add_argument("--limit", type=int, default=10)
    cmd("request", "doc lai ket qua da tra tien (mien phi)", "id", show=True)
    p = cmd("top", "xep hang ket qua trong file .json", "file", show=True)
    p.add_argument("--by", choices=["reactions", "comments", "shares", "views", "replies"], default="reactions")

    ARGS = ap.parse_args()
    globals()["cmd_" + ARGS.cmd.replace("-", "_")](ARGS)


ARGS = None
if __name__ == "__main__":
    main()
