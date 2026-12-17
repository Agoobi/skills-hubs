#!/usr/bin/env python3
"""Crawl quang cao tu Thu vien quang cao Meta qua Crawl API cua TramAgent.

Chi can Python 3 (thu vien chuan). Key doc tu bien moi truong TRAM_CRAWL_KEY (tc_...), khong bao gio in ra.
Tai lieu API: https://tramagent.com/crawl-api

Gia: 150 VND moi luot thanh cong (1 trang ~30 quang cao). Loi, doc lai ket qua, xem trang thai: 0 VND.
Chay: python3 -I scripts/meta_crawl.py <lenh> ...   (xem `-h`)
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
PRICE = 150                      # VND moi luot co tinh phi
PER_PAGE = 30                    # ~ so quang cao moi trang
OUT_DIR = os.path.expanduser(os.environ.get("CRAWL_OUT_DIR") or "~/.hermes/crawl-meta-ads")
CONFIRM_VND = int(os.environ.get("CRAWL_CONFIRM_VND") or 5100)   # tren muc nay phai co --yes (nguoi dung da dong y)
MAX_DIRECT_PAGES = 10            # goi truc tiep toi da 10 trang (~300 quang cao); nhieu hon thi dung job
REQ_TIMEOUT = 120                # mot request co the mat toi 105s khi nguon doi key
DEADLINE = time.time() + float(os.environ.get("CRAWL_DEADLINE_S") or 170)   # Hermes cat lenh o 180s
UA = "hermes-crawl-meta-ads/0.1"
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
        die("TRAM_CRAWL_KEY phai bat dau bang tc_ (key Crawl API, khong phai key model sk-...)")
    return k


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(f"HTTP {status} {code}: {message}")
        self.status, self.code, self.message = status, code, message


HINT = {
    "invalid_key": "key sai, da tat hoac da xoa: tao key moi o tramagent.com/crawl/keys",
    "insufficient_balance": "vi TramAgent het tien: nap them o tramagent.com/nap-tien (khong thu lai)",
    "key_limit": "key cham muc chi toi da: nang muc o tramagent.com/crawl/keys",
    "bad_request": "tham so sai, doc message, dung thu lai y nguyen",
    "not_found": "khong co quang cao / yeu cau nay",
    "too_many": "qua 8 request cung luc hoac qua 5 job dang chay: doi roi thu lai",
    "disabled": "dich vu tam dung, thu lai sau vai phut",
    "provider_credits": "dich vu tam dung, thu lai sau vai phut",
}


def call(method, path, params=None, body=None, raw_text=False):
    """Goi API. Chi thu lai 429 va 5xx (loi do server tra ve thi khong tinh tien).
    Mat ket noi / het gio phia minh thi KHONG tu gui lai: request co the da chay va bi tinh tien."""
    url = BASE + path
    if params:
        q = {k: ("true" if v is True else "false" if v is False else v) for k, v in params.items() if v not in (None, "")}
        url += "?" + urllib.parse.urlencode(q)
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": f"Bearer {key()}", "Accept": "application/json", "User-Agent": UA}
    if data is not None:
        headers["Content-Type"] = "application/json"
    delay = 2
    while True:
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        left = DEADLINE - time.time()
        try:
            with urllib.request.urlopen(req, timeout=max(10, min(REQ_TIMEOUT, left))) as r:
                txt = r.read().decode("utf-8", "replace")
                meta = {"cost": r.headers.get("x-cost-vnd"), "balance": r.headers.get("x-balance-vnd")}
                if raw_text:
                    return txt, meta
                return (json.loads(txt) if txt.strip() else {}), meta
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8", "replace")
            try:
                err = json.loads(txt).get("error", {})
            except Exception:
                err = {}
            code, msg = err.get("code", "http_error"), err.get("message", txt[:300])
            retry = e.code == 429 or e.code >= 500
            if retry and time.time() + delay + 15 < DEADLINE:
                print(f"  ({e.code} {code}, thu lai sau {delay}s)", file=sys.stderr)
                time.sleep(delay)
                delay *= 2
                continue
            raise ApiError(e.code, code, msg)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            die(f"mat ket noi hoac het gio ({e}). Request co the da chay va bi tinh tien: chay `history --limit 5` "
                "xem da co ket qua chua (doc lai bang `request <id>`, mien phi) truoc khi gui lai.")


def api(method, path, params=None, body=None):
    try:
        return call(method, path, params, body)
    except ApiError as e:
        hint = HINT.get(e.code, "")
        die(f"{e}" + (f" -> {hint}" if hint else ""), 2)


# ---------- dinh dang ket qua ----------

def short(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def days_running(ad):
    try:
        start = dt.date.fromisoformat(str(ad.get("start"))[:10])
    except Exception:
        return None
    end = ad.get("end")
    try:
        end = dt.date.fromisoformat(str(end)[:10]) if end else dt.date.today()
    except Exception:
        end = dt.date.today()
    return (end - start).days


def table(ads, limit):
    rows = ads[:limit]
    if not rows:
        print("(khong co quang cao nao)")
        return
    print("| # | Trang | Chay tu | Ngay | Ban | Dang | Nut | Noi dung | Link thu vien |")
    print("|---|---|---|---|---|---|---|---|---|")
    for i, a in enumerate(rows, 1):
        d = days_running(a)
        print(f"| {i} | {short(a.get('pageName'), 28)} | {a.get('start') or ''} | {'' if d is None else d} | "
              f"{a.get('copies') or 1} | {a.get('format') or ''} | {short(a.get('cta'), 14)} | "
              f"{short(a.get('title') or a.get('text'), 70)} | {a.get('url') or ''} |")
    if len(ads) > limit:
        print(f"... con {len(ads) - limit} quang cao nua trong file.")


def slug(s):
    s = re.sub(r"[^\w-]+", "-", str(s).lower(), flags=re.U).strip("-")
    return s[:40] or "ket-qua"


CSV_COLS = ["id", "pageId", "pageName", "active", "start", "end", "days", "platforms", "format", "copies",
            "title", "text", "cta", "link", "image", "video", "url"]


def save(ads, name, meta=None):
    os.makedirs(OUT_DIR, exist_ok=True)
    stem = os.path.join(OUT_DIR, f"{dt.datetime.now():%Y%m%d-%H%M%S}-{slug(name)}")
    with open(stem + ".json", "w", encoding="utf-8") as f:
        json.dump({"meta": meta or {}, "data": ads}, f, ensure_ascii=False, indent=1)
    with open(stem + ".csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLS)
        for a in ads:
            row = dict(a, days=days_running(a), platforms=",".join(a.get("platforms") or []))
            w.writerow([row.get(c, "") if row.get(c) is not None else "" for c in CSV_COLS])
    return stem


def money(v):
    try:
        return f"{int(float(v)):,} d".replace(",", ".")
    except Exception:
        return str(v)


def search_params(a):
    p = {"country": a.country, "status": a.status, "media_type": a.media, "language": a.language,
         "sort_by": "total_impressions" if a.sort == "impressions" else None,
         "start_date": a.date_from, "end_date": a.date_to}
    if getattr(a, "exact", False):
        p["search_type"] = "keyword_exact_phrase"
    return {k: v for k, v in p.items() if v}


def paged(path, params, pages, name):
    if pages > MAX_DIRECT_PAGES:
        die(f"goi truc tiep toi da {MAX_DIRECT_PAGES} trang. Lay nhieu hon thi dung `job-create` (chay nen, tu thu lai).")
    if pages * PRICE > CONFIRM_VND and not ARGS.yes:
        die(f"{pages} trang toi da {money(pages * PRICE)}: hoi nguoi dung truoc, dong y thi chay lai kem --yes")
    ads, cursor, cost, bal, total, req_ids = [], None, 0, None, None, []
    for _ in range(pages):
        body, meta = api("GET", path, dict(params, cursor=cursor))
        ads += body.get("data") or []
        cost += int(body.get("cost") or meta.get("cost") or 0)
        bal = body.get("balance", meta.get("balance"))
        total = body.get("total_available", total)
        if body.get("request_id"):
            req_ids.append(body["request_id"])
        cursor = body.get("cursor")
        if not cursor:
            break
    stem = save(ads, name, {"params": params, "cost": cost, "request_ids": req_ids, "next_cursor": cursor})
    print(f"Lay {len(ads)} quang cao | Thu vien co khoang: {total if total is not None else '?'} | "
          f"Ton: {money(cost)} | So du: {money(bal)} | request_id: {','.join(map(str, req_ids)) or '-'}")
    print(f"File: {stem}.json va {stem}.csv")
    if cursor:
        print("Con trang sau (xem tiep: chay lai voi --pages lon hon, hoac job-create de lay nhieu).")
    table(ads, ARGS.show)


# ---------- lenh ----------

def cmd_balance(a):
    body, _ = api("GET", "/balance")
    d = body.get("data", body)
    print(json.dumps(d, ensure_ascii=False))


def cmd_key(a):
    body, _ = api("GET", "/keys/me")
    print(json.dumps(body.get("data", body), ensure_ascii=False))


def cmd_search(a):
    paged("/facebook/ads/search", dict(search_params(a), query=a.query), a.pages, a.query)


def cmd_company(a):
    if not (a.page_id or a.name):
        die("can --page-id (chinh xac nhat, lay bang lenh `pages`) hoac --name")
    p = dict(search_params(a), pageId=a.page_id, companyName=None if a.page_id else a.name)
    paged("/facebook/ads/company", p, a.pages, a.page_id or a.name)


def cmd_pages(a):
    body, meta = api("GET", "/facebook/companies/search", {"query": a.query})
    rows = body.get("data") or []
    print(f"Ton: {money(body.get('cost') or meta.get('cost') or 0)} | So du: {money(body.get('balance', meta.get('balance')))}")
    print("| page_id | Ten trang | Thong tin khac |")
    print("|---|---|---|")
    for r in rows[:30]:
        other = {k: v for k, v in r.items() if k not in ("page_id", "name", "pageName") and v not in (None, "", [])}
        print(f"| {r.get('page_id') or r.get('pageId')} | {short(r.get('name') or r.get('pageName'), 40)} | {short(json.dumps(other, ensure_ascii=False), 90)} |")


def ad_ref(ref):
    if ref.startswith("http"):
        return "/facebook/ads/details", {"url": ref}
    if not re.fullmatch(r"\d{5,25}", ref):
        die("can ma quang cao (so) hoac link Thu vien quang cao Facebook")
    return f"/facebook/ads/{ref}", {}


def cmd_ad(a):
    path, p = ad_ref(a.ref)
    p.update(get_transcript=True if a.transcript else None, cache_max_age=a.cache)
    body, meta = api("GET", path, p)
    d = body.get("data", body)
    print(f"Ton: {money(body.get('cost') or meta.get('cost') or 0)}")
    print(json.dumps(d, ensure_ascii=False, indent=1)[:12000])


def cmd_transcript(a):
    if a.ref.startswith("http"):
        path, p = "/facebook/ads/transcript", {"url": a.ref}
    else:
        path, p = f"/facebook/ads/{a.ref}/transcript", {}
    p["cache_max_age"] = a.cache
    body, meta = api("GET", path, p)
    d = body.get("data", body) or {}
    print(f"Ton: {money(body.get('cost') or meta.get('cost') or 0)}")
    t = d.get("transcript")
    print(t if t else "(video nay khong co loi thoai / phu de; khong tinh phi)")


def cmd_job_create(a):
    if not 10 <= a.max <= 5000:
        die("--max tu 10 toi 5000")
    if a.type == "search":
        if not a.query:
            die("job search can --query")
        params, typ = dict(search_params(a), query=a.query), "search_ads"
    else:
        if not (a.page_id or a.name):
            die("job company can --page-id hoac --name")
        params, typ = dict(search_params(a), pageId=a.page_id, companyName=None if a.page_id else a.name), "company_ads"
        params = {k: v for k, v in params.items() if v}
    est = math.ceil(a.max / PER_PAGE) * PRICE
    if est > CONFIRM_VND and not a.yes:
        die(f"job {a.max} quang cao ton toi da khoang {money(est)}: hoi nguoi dung truoc, dong y thi chay lai kem --yes")
    body, _ = api("POST", "/jobs", body={"type": typ, "params": params, "max_items": a.max})
    j = body.get("data", body)
    print(f"Tao job {j.get('id')} | trang thai {j.get('status')} | toi da khoang {money(est)} (het ket qua som thi tra it hon)")
    print(f"Theo doi: job-wait {j.get('id')}")


def show_job(j):
    print(f"Job {j.get('id')} | {j.get('status')} | {j.get('items', 0)} quang cao | {j.get('pages', 0)} trang | "
          f"ton {money(j.get('cost') or 0)}" + (f" | dung vi: {j.get('stop_reason')}" if j.get("stop_reason") else "")
          + (f" | dang thu lai lan {j.get('retries')}" if j.get("retries") else ""))


def cmd_job(a):
    body, _ = api("GET", f"/jobs/{a.id}")
    show_job(body.get("data", body))


def cmd_job_wait(a):
    last = None
    while True:
        body, _ = api("GET", f"/jobs/{a.id}")
        j = body.get("data", body)
        if (j.get("status"), j.get("items")) != last:
            show_job(j)
            last = (j.get("status"), j.get("items"))
        if j.get("status") not in ("queued", "running"):
            break
        if time.time() + 10 > DEADLINE:
            print(f"chua xong: chay lai `job-wait {a.id}`")
            return
        time.sleep(8)
    if j.get("status") in ("done", "partial"):
        print(f"Lay ket qua: job-items {a.id}")


def cmd_job_items(a):
    ads, after = [], None
    while True:
        body, _ = api("GET", f"/jobs/{a.id}/items", {"limit": 500, "after": after, "query": a.query})
        ads += body.get("data") or []
        after = body.get("next")
        if not after:
            break
    stem = save(ads, f"job-{a.id}" + (f"-{a.query}" if a.query else ""), {"job_id": a.id, "query": a.query})
    print(f"Job {a.id}: {len(ads)} quang cao (doc ket qua mien phi)")
    print(f"File: {stem}.json va {stem}.csv")
    table(ads, a.show)


def cmd_job_cancel(a):
    body, _ = api("POST", f"/jobs/{a.id}/cancel")
    show_job(body.get("data", body))


def cmd_jobs(a):
    body, _ = api("GET", "/jobs", {"status": a.status, "query": a.query})
    for j in (body.get("data") or [])[: a.limit]:
        p = j.get("params") or {}
        print(f"- {j.get('id')} {j.get('type')} '{p.get('query') or p.get('pageId') or p.get('companyName') or ''}' "
              f"{j.get('status')} {j.get('items', 0)} qc, {money(j.get('cost') or 0)} {j.get('created_at') or ''}")


def cmd_history(a):
    body, _ = api("GET", "/requests", {"limit": a.limit, "query": a.query, "status": a.status, "endpoint": a.endpoint})
    for r in body.get("data") or []:
        print(json.dumps({k: r.get(k) for k in ("id", "created_at", "endpoint", "status", "cost", "query", "params", "items")
                          if r.get(k) is not None}, ensure_ascii=False))


def cmd_request(a):
    body, _ = api("GET", f"/requests/{a.id}")
    d = body.get("data", body) or {}
    res = d.get("result")
    ads = res.get("data") if isinstance(res, dict) else res if isinstance(res, list) else None
    print(json.dumps(d.get("request"), ensure_ascii=False))
    if ads:
        stem = save(ads, f"request-{a.id}", {"request_id": a.id})
        print(f"{len(ads)} quang cao -> {stem}.csv")
        table(ads, ARGS.show)
    else:
        print("(khong con ket qua da luu cho request nay)")


def cmd_top(a):
    with open(a.file, encoding="utf-8") as f:
        ads = json.load(f).get("data", [])
    ads = [x for x in ads if not a.active or x.get("active")]
    ads.sort(key=lambda x: (int(x.get("copies") or 1), days_running(x) or 0), reverse=True)
    print(f"{len(ads)} quang cao, xep theo so ban (copies) roi so ngay chay:")
    table(ads, a.show)


def cmd_download(a):
    with open(a.file, encoding="utf-8") as f:
        ads = json.load(f).get("data", [])
    folder = os.path.splitext(a.file)[0] + "-media"
    os.makedirs(folder, exist_ok=True)
    n = 0
    for x in ads[: a.limit]:
        for kind in ("video", "image"):
            u = x.get(kind)
            if not u:
                continue
            ext = ".mp4" if kind == "video" else ".jpg"
            path = os.path.join(folder, f"{x.get('id')}-{kind}{ext}")
            try:
                req = urllib.request.Request(u, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as out:
                    out.write(r.read())
                n += 1
            except Exception as e:
                print(f"  bo qua {x.get('id')} {kind}: {e}", file=sys.stderr)
            break   # moi quang cao 1 file: co video thi lay video
        if time.time() + 20 > DEADLINE:
            print("het gio lenh, chay lai voi --limit nho hon")
            break
    print(f"Tai {n} file vao {folder} (link Facebook het han sau vai ngay)")


def main():
    global ARGS
    ap = argparse.ArgumentParser(description="Crawl quang cao Meta qua TramAgent Crawl API")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def filters(p):
        p.add_argument("--country", default="VN", help="ma quoc gia 2 chu hoac ALL (mac dinh VN)")
        p.add_argument("--status", default=None, choices=["ACTIVE", "INACTIVE", "ALL"], help="mac dinh ACTIVE")
        p.add_argument("--media", default=None, choices=["ALL", "IMAGE", "VIDEO", "MEME", "IMAGE_AND_MEME", "NONE"])
        p.add_argument("--language", default=None, help="VI, EN...")
        p.add_argument("--sort", default=None, choices=["relevancy", "impressions"])
        p.add_argument("--from", dest="date_from", default=None, help="YYYY-MM-DD")
        p.add_argument("--to", dest="date_to", default=None, help="YYYY-MM-DD")

    def common(p, pages=True):
        if pages:
            p.add_argument("--pages", type=int, default=1, help="so trang (~30 qc, 150 d moi trang), mac dinh 1")
        p.add_argument("--show", type=int, default=15, help="so dong in ra bang")
        p.add_argument("--yes", action="store_true", help="nguoi dung da dong y muc chi")

    sub.add_parser("balance", help="so du vi va don gia (mien phi)")
    sub.add_parser("key", help="thong tin key dang dung (mien phi)")
    p = sub.add_parser("search", help="tim quang cao theo tu khoa (150 d / trang)")
    p.add_argument("query")
    p.add_argument("--exact", action="store_true", help="dung nguyen cum tu")
    filters(p); common(p)
    p = sub.add_parser("company", help="quang cao cua 1 trang (150 d / trang)")
    p.add_argument("--page-id"); p.add_argument("--name")
    filters(p); common(p)
    p = sub.add_parser("pages", help="tim trang theo ten de lay page_id (150 d)")
    p.add_argument("query")
    for name in ("ad", "transcript"):
        p = sub.add_parser(name, help="chi tiet 1 quang cao" if name == "ad" else "loi thoai video (0 d neu khong co)")
        p.add_argument("ref", help="ma quang cao hoac link Thu vien quang cao")
        p.add_argument("--cache", choices=["1d", "3d", "7d", "14d", "30d"], help="dung ban luu gan day")
        if name == "ad":
            p.add_argument("--transcript", action="store_true", help="kem loi thoai")
    p = sub.add_parser("job-create", help="tao job chay nen lay nhieu quang cao")
    p.add_argument("type", choices=["search", "company"])
    p.add_argument("--query"); p.add_argument("--page-id"); p.add_argument("--name")
    p.add_argument("--max", type=int, default=300, help="so quang cao toi da 10-5000 (mac dinh 300)")
    p.add_argument("--exact", action="store_true")
    filters(p); common(p, pages=False)
    for name, h in (("job", "trang thai job"), ("job-wait", "cho job toi ~170s"), ("job-cancel", "dung job, giu phan da lay")):
        sub.add_parser(name, help=h).add_argument("id")
    p = sub.add_parser("job-items", help="tai ket qua job ve file (mien phi)")
    p.add_argument("id"); p.add_argument("--query", help="loc theo ID, ten trang, noi dung"); p.add_argument("--show", type=int, default=15)
    p = sub.add_parser("jobs", help="danh sach job")
    p.add_argument("--status"); p.add_argument("--query"); p.add_argument("--limit", type=int, default=10)
    p = sub.add_parser("history", help="nhat ky request (mien phi)")
    p.add_argument("--limit", type=int, default=10); p.add_argument("--query"); p.add_argument("--status"); p.add_argument("--endpoint")
    p = sub.add_parser("request", help="doc lai ket qua 1 request (mien phi)")
    p.add_argument("id"); p.add_argument("--show", type=int, default=15)
    p = sub.add_parser("top", help="xep hang quang cao trong file .json theo so ban + so ngay chay")
    p.add_argument("file"); p.add_argument("--active", action="store_true"); p.add_argument("--show", type=int, default=15)
    p = sub.add_parser("download", help="tai anh/video cua quang cao trong file .json")
    p.add_argument("file"); p.add_argument("--limit", type=int, default=10)

    ARGS = ap.parse_args()
    if not hasattr(ARGS, "yes"):
        ARGS.yes = False
    if not hasattr(ARGS, "show"):
        ARGS.show = 15
    globals()["cmd_" + ARGS.cmd.replace("-", "_")](ARGS)


ARGS = None
if __name__ == "__main__":
    main()
