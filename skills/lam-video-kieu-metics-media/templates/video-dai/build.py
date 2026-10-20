# -*- coding: utf-8 -*-
"""Dựng index.html (HyperFrames) từ story.py + scenes/<id>.py.

Mỗi cảnh là một file riêng trong scenes/, chạy trong namespace của file này (dùng chung helper bên dưới).
Làm TỪNG CẢNH MỘT: nêu concept → viết scenes/<id>.py/.css → build → snapshot cảnh đó → tự review → sửa → cảnh sau.
"""
import html as H_
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from story import PAD, TITLE, at, build  # noqa: E402

SC, TOTAL = build()
S = {s["id"]: s for s in SC}
W, H = 1920, 1080
BRAND = "assets/logos/logo.jpg"          # logo thật của kênh (tải từ nguồn chính thức)
CAP = "captures"
ACC, ACC2, OK, BAD = "#4C94FF", "#FFB547", "#34D399", "#F0506E"
html, js, track, uidn = [], [], [0], [0]


# ------------------------------------------------------------------ helper
def uid(p="e"):
    uidn[0] += 1
    return f"{p}{uidn[0]}"


def esc(t):
    return H_.escape(t, quote=False)


def lu(name, size=48, stroke=2, cls=""):
    """Icon Lucide (ISC) từ assets/icons/<name>.svg, kế thừa màu chữ."""
    raw = (ROOT / "assets" / "icons" / f"{name}.svg").read_text(encoding="utf-8")
    inner = re.search(r"<svg[^>]*>(.*)</svg>", raw, re.S).group(1).strip()
    return f'<svg class="lu {cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{inner}</svg>'


def J(o):
    return json.dumps(o, ensure_ascii=False)


def fromto(sel, a, b, t, d=0.45, ease="power3.out"):
    js.append(f'tl.fromTo("{sel}", {J(a)}, {{...{J(b)}, duration: {d}, ease: "{ease}"}}, {round(t, 3)});')


def to(sel, props, t, d=0.4, ease="power2.out"):
    js.append(f'tl.to("{sel}", {{...{J(props)}, duration: {d}, ease: "{ease}"}}, {round(t, 3)});')


def setp(sel, props):
    js.append(f'gsap.set("{sel}", {J(props)});')


def rise(sel, t, y=26, d=0.5):
    fromto(sel, {"y": y, "opacity": 0}, {"y": 0, "opacity": 1}, t, d)


def fade(sel, t, d=0.4):
    fromto(sel, {"opacity": 0}, {"opacity": 1}, t, d, "power1.out")


def out(sel, t, d=0.3):
    to(sel, {"opacity": 0}, t, d, "power1.in")


def pop(sel, t, d=0.4):
    fromto(sel, {"scale": 0.82, "opacity": 0}, {"scale": 1, "opacity": 1}, t, d, "back.out(1.6)")


def count(sel, t, value, d=1.0, start=0, suffix="", fmt="plain"):
    f = 'Math.round(o.v).toString().replace(/\\B(?=(\\d{3})+(?!\\d))/g, ".")' if fmt == "dot" else "Math.round(o.v)"
    js.append(f'(() => {{ const o = {{v: {start}}}, el = document.querySelector("{sel}"); tl.to(o, {{v: {value}, duration: {d}, ease: "power2.out", onUpdate: () => {{ el.textContent = {f} + "{suffix}"; }}}}, {round(t, 3)}); }})();')


def section(sid, start, dur, body, cls="", z=None, tr=None):
    track[0] += 1
    zi = f' style="z-index:{z}"' if z is not None else ""
    html.append(f'<section class="clip {cls}" id="{sid}" data-start="{round(start, 3)}" data-duration="{round(dur, 3)}" data-track-index="{track[0] % 3 if tr is None else tr}"{zi}>{body}</section>')


def zoom_to(sel, region, t, d=0.7, fw=W, fh=H, avail=None, smax=2.4, ease="power3.inOut"):
    x0, y0, x1, y1 = region
    avail = avail or fh
    s = min(fw / (x1 - x0), avail / (y1 - y0), smax)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    tx, ty = min(0, max(fw - fw * s, fw / 2 - cx * s)), min(0, max(fh - fh * s, avail / 2 - cy * s))
    to(sel, {"scale": round(s, 4), "x": round(tx, 1), "y": round(ty, 1)}, t, d, ease)


def zoom_reset(sel, t, d=0.7):
    to(sel, {"scale": 1, "x": 0, "y": 0}, t, d, "power3.inOut")


def A(sid, i, kw, lead=0.0):
    return at(S[sid], i, kw, lead)


def B(sid, i):
    b = S[sid]["bt"][i]
    return b["start"], b["dur"]


def log_boxes(name):
    """id cảnh quay -> hộp phần tử cuối cùng con trỏ chỉ tới (theo captures/<name>.log.json của capture.cjs)."""
    d = json.loads((ROOT / CAP / f"{name}.log.json").read_text(encoding="utf-8"))
    res = {}
    for sc in d["scenes"]:
        a, b = sc["start"], sc["start"] + sc["duration"] + 0.05
        for st in d["steps"]:
            if st.get("box") and a - 0.02 <= st["t"] <= b:
                res[sc["id"]] = st["box"]
    return res


def clip_el(name, i, start, dur, trk=2):
    """Đoạn quay của câu i (capture.cjs cắt sẵn <name>-b<i>.mp4 dài đúng câu đó)."""
    return f'<video id="v-{name}{i}" class="clip" src="{CAP}/{name}-b{i}.mp4" data-start="{round(start, 3)}" data-duration="{round(dur + 0.03, 3)}" data-track-index="{trk}" muted playsinline></video>'


# ------------------------------------------------------------------ phụ đề: chữ trắng đứng yên, KHÔNG có vệt sáng chạy (Khang không thích)
def chunks(text, maxw=8, maxc=44):
    out_, sents = [], re.split(r"(?<=[.?!:])\s+", text.strip())
    for s in sents:
        cur = []
        for w in s.split():
            if cur and (len(cur) >= maxw or len(" ".join(cur + [w])) > maxc):
                out_.append(" ".join(cur))
                cur = []
            cur.append(w)
        if cur:
            out_.append(" ".join(cur))
    merged = []
    for c in out_:
        if merged and len(c.split()) < 3 and len(merged[-1]) + len(c) + 1 <= 52:
            merged[-1] += " " + c
        else:
            merged.append(c)
    return merged


def subtitles(sc):
    for b in sc["bt"]:
        ch = chunks(b["text"])
        total = sum(len(c) for c in ch)
        span = (b["voice"] + 0.1) if b.get("voice") else b["dur"] - PAD * 0.4
        t = b["start"]
        for c in ch:
            d = span * len(c) / total
            sid = uid("sb")
            html.append(f'<div class="clip subc" id="{sid}" data-start="{round(t, 3)}" data-duration="{round(d, 3)}" data-track-index="7" style="z-index:80"><div class="subbox">{esc(c)}</div></div>')
            fromto(f"#{sid} .subbox", {"y": 10, "opacity": 0}, {"y": 0, "opacity": 1}, t, 0.18, "power2.out")
            t += d


# ------------------------------------------------------------------ giọng đọc: một <audio> cho mỗi câu (độ dài slot = đúng độ dài file)
for _s in SC:
    for _i, _b in enumerate(_s["bt"]):
        if _b.get("file"):
            html.append(f'<audio id="vo-{_s["id"]}-{_i}" src="audio/{_b["file"]}" data-start="{_b["start"]}" data-duration="{round(_b["voice"] - 0.02, 3)}" data-track-index="9" data-volume="1"></audio>')

# ------------------------------------------------------------------ nền chung (orb trôi chậm + lưới mờ)
html.append(f'<section class="clip bgl" id="bgl" data-start="0" data-duration="{TOTAL}" data-track-index="0" style="z-index:0"><div class="orb o1" id="orb1"></div><div class="orb o2" id="orb2"></div><div class="gridbg"></div></section>')
fromto("#orb1", {"x": -80, "y": 30}, {"x": 120, "y": -60}, 0, TOTAL, "sine.inOut")
fromto("#orb2", {"x": 60, "y": -40}, {"x": -140, "y": 50}, 0, TOTAL, "sine.inOut")

# ------------------------------------------------------------------ thẻ chương + thanh tiến độ
CH = [s for s in SC if s["kind"] == "chapter"]
if CH:
    first, last = CH[0]["start"], SC[-1]["start"]
    html.append(f'<section class="clip progress" id="pg" data-start="{first}" data-duration="{round(last - first, 3)}" data-track-index="8" style="z-index:90">' + "".join(f'<div class="seg"><i id="pg-{i}"></i></div>' for i in range(len(CH))) + "</section>")
    ends = [c["start"] for c in CH[1:]] + [last]
    for i, c in enumerate(CH):
        a, d = c["start"], c["dur"]
        fromto(f"#pg-{i}", {"scaleX": 0}, {"scaleX": 1}, a, ends[i] - a, "none")
        section(c["id"], a, d, f'<div class="numw"><div class="num" id="{c["id"]}-n" data-layout-ignore>{i + 1:02d}</div></div><div class="chl">Phần {i + 1} / {len(CH)}</div><div class="ctit" id="{c["id"]}-t">{esc(c["title"])}</div><i class="cline" id="{c["id"]}-ln"></i>', cls="chap", z=60, tr=6)
        fromto(f"#{c['id']}-n", {"y": 40, "scale": 1.04}, {"y": -40, "scale": 1}, a, d, "none")
        rise(f"#{c['id']}-t", a + 0.2, y=26, d=0.5)
        fromto(f"#{c['id']}-ln", {"scaleX": 0}, {"scaleX": 1}, a + 0.4, 0.7)
        out(f"#{c['id']}", a + d - 0.25, 0.25)

# ------------------------------------------------------------------ từng cảnh (file riêng, theo thứ tự story)
for s in SC:
    if s["kind"] in ("chapter",):
        continue
    f = ROOT / "scenes" / f"{s['id']}.py"
    if not f.exists() and s["kind"] == "tail":
        logo = f'<img class="tail-logo" id="tail-l" src="{BRAND}" alt="">' if (ROOT / BRAND).exists() else ""
        section("sc-tail", s["start"], s["dur"], f'<div class="tailc">{logo}<div class="tail-n" id="tail-n">{esc(TITLE)}</div></div>', cls="scn", z=20)
        rise("#tail-n", s["start"] + 0.4, y=16, d=0.5)
        continue
    if not f.exists():
        print(f"  (chưa dựng) cảnh {s['id']}: thiếu scenes/{s['id']}.py — chỉ có phụ đề", file=sys.stderr)
        subtitles(s)
        continue
    exec(f.read_text(encoding="utf-8"))

# ------------------------------------------------------------------ CSS + tài liệu
CSS = "\n".join([(ROOT / "style.css").read_text(encoding="utf-8")] + [p.read_text(encoding="utf-8") for p in sorted((ROOT / "scenes").glob("*.css"))])
doc = f'''<!doctype html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>{esc(TITLE)}</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>{CSS}</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{TOTAL}">
{chr(10).join(html)}
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
window.__timelines["main"] = tl;
</script>
</body>
</html>
'''
(ROOT / "index.html").write_text(doc, encoding="utf-8", newline="\n")
print("index.html", TOTAL, "giây |", len(SC), "cảnh |", len(js), "tween |", len(html), "phần tử")
