"""Sinh lớp phủ kiểu reel POV (tiêu đề hook đứng yên, sticker 3D bật theo chữ, chip, màn kết đen)
từ một file mô tả JSON, ghi ra work/custom/pov_*.html|js và storyboard.json cho compose.py.

Dùng: python -I scripts/pov_gen.py <dự án> <pov.json>
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
root = Path(sys.argv[1])
spec = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
out = root / "work" / "custom"
out.mkdir(parents=True, exist_ok=True)

COMMON_CSS = """<style>
  .fx { position: absolute; }
  .fx-emo { position: absolute; display: block; filter: drop-shadow(0 18px 30px rgba(0,0,0,.55)); }
  .pov-chip { position: absolute; display: inline-flex; align-items: center; gap: 14px; padding: 16px 30px; border-radius: 999px;
    font: 800 42px Lexend, sans-serif; color: #fff; background: rgba(13,16,51,.88); border: 3px solid rgba(255,255,255,.85);
    box-shadow: 0 16px 40px rgba(0,0,0,.5); white-space: nowrap; }
  .pov-chip.warm { background: var(--warm-strong); border-color: #fff; }
  .pov-chip.good { background: #039855; border-color: #fff; }
  .pov-chip.bad { background: #d92d20; border-color: #fff; }
  .pov-chip img { width: 58px; height: 58px; }
  .pov-head { position: absolute; left: 30px; right: 30px; top: 150px; text-align: center; font-family: Lexend, sans-serif; font-weight: 800; color: #fff;
    text-shadow: 0 0 2px #000, 0 3px 0 #000, 0 -2px 0 #000, 2px 0 0 #000, -2px 0 0 #000, 0 6px 18px rgba(0,0,0,.7); line-height: 1.12; }
  .pov-head .l { display: flex; justify-content: center; align-items: center; gap: 12px; }
  .pov-head img { height: 1.05em; width: auto; filter: drop-shadow(0 4px 6px rgba(0,0,0,.6)); }
  .pov-head .sub { color: #ff6b6b; font-size: .62em; margin-top: 8px; }
  /* phụ đề kiểu reel: chữ trắng viền đen, không nền */
  .cap-t { background: rgba(0,0,0,.42) !important; box-shadow: none !important; padding: 4px 18px !important; border-radius: 18px !important; font-weight: 800 !important; font-size: 54px !important;
    color: #fff !important; text-shadow: 0 0 3px #000, 0 3px 0 #000, 0 -3px 0 #000, 3px 0 0 #000, -3px 0 0 #000, 0 8px 20px rgba(0,0,0,.8) !important; }
</style>
"""


def img(name: str, style: str, iid: str) -> str:
    return f'<img class="fx-emo" id="{iid}" src="assets/fluent/{name}.png" alt="" style="{style}">'


def header() -> None:
    h = spec["header"]
    lines = []
    for i, line in enumerate(h["lines"]):
        parts = "".join(f'<img src="assets/fluent/{p[1:]}.png" alt="">' if p.startswith("@") else f"<span>{p}</span>" for p in line)
        lines.append(f'<div class="l" id="ph{i}">{parts}</div>')
    sub = f'<div class="sub" id="phs">{h["sub"]}</div>' if h.get("sub") else ""
    html_ = COMMON_CSS + '<div class="fx" style="left:0;top:0;width:1080px;height:560px;background:linear-gradient(rgba(0,0,0,.78),rgba(0,0,0,.55) 60%,transparent)"></div>' + f'<div class="pov-head" style="font-size:{h.get("size", 62)}px">{"".join(lines)}{sub}</div>'
    js = ["// Tiêu đề hook đứng yên suốt video, từng dòng bật vào rồi nhịp nhẹ theo nhạc."]
    for i in range(len(h["lines"])):
        js.append(f'tl.fromTo("#ph{i}", {{opacity: 0, y: -40, scale: 1.2}}, {{opacity: 1, y: 0, scale: 1, duration: 0.35, ease: "back.out(2)"}}, {0.1 + i * 0.25});')
    if h.get("sub"):
        js.append(f'tl.fromTo("#phs", {{opacity: 0}}, {{opacity: 1, duration: 0.3}}, {0.1 + len(h["lines"]) * 0.25});')
    js.append(f'tl.to(".pov-head img", {{y: -8, duration: 0.45, yoyo: true, repeat: {int(spec.get("bob_repeat", 60))}, ease: "sine.inOut"}}, 1.0);')
    (out / "pov_head.html").write_text(html_, encoding="utf-8")
    (out / "pov_head.js").write_text("\n".join(js) + "\n", encoding="utf-8")


def scene_overlay(sc: dict) -> dict | None:
    items = sc.get("items") or []
    if not items:
        return None
    sid = sc["id"]
    html_, js, anchors, sfx = [], [], {}, []
    for k, it in enumerate(items):
        iid = f"{sid}i{k}"
        anchors[f"a{k}"] = it["at"]
        kind = it.get("kind", "sticker")
        if kind == "sticker":
            html_.append(img(it["icon"], f'left:{it["x"]}px;top:{it["y"]}px;width:{it.get("w", 200)}px', iid))
            js.append(f'tl.fromTo("#{iid}", {{scale: 0, rotation: {it.get("rot", -25)}, opacity: 0}}, {{scale: 1, rotation: 0, opacity: 1, duration: 0.35, ease: "back.out(3)"}}, A.a{k});')
            motion = it.get("motion", "bob")
            if motion == "bob":
                js.append(f'tl.to("#{iid}", {{y: -18, duration: 0.4, yoyo: true, repeat: 5, ease: "sine.inOut"}}, A.a{k} + 0.35);')
            elif motion == "shake":
                js.append(f'tl.to("#{iid}", {{rotation: 14, duration: 0.07, yoyo: true, repeat: 11, ease: "sine.inOut"}}, A.a{k} + 0.35);')
            elif motion == "spin":
                js.append(f'tl.to("#{iid}", {{rotation: 360, duration: 1.6, ease: "none", repeat: 1}}, A.a{k} + 0.35);')
            elif motion == "slam":
                js.append(f'tl.fromTo("#{iid}", {{scale: 2.4}}, {{scale: 1, duration: 0.22, ease: "power4.in", immediateRender: false}}, A.a{k});')
            sfx.append({"at": f"a{k}", "sfx": it.get("sfx", "pop")})
        elif kind == "chip":
            icon = f'<img src="assets/fluent/{it["icon"]}.png" alt="">' if it.get("icon") else ""
            html_.append(f'<div class="pov-chip {it.get("tone", "")}" id="{iid}" style="left:{it["x"]}px;top:{it["y"]}px;font-size:{it.get("size", 42)}px">{icon}{it["text"]}</div>')
            js.append(f'tl.fromTo("#{iid}", {{scale: 0, rotation: -12, opacity: 0}}, {{scale: 1, rotation: {it.get("rot", -3)}, opacity: 1, duration: 0.3, ease: "back.out(3)"}}, A.a{k});')
            sfx.append({"at": f"a{k}", "sfx": it.get("sfx", "pop")})
        elif kind == "count":
            html_.append(f'<div class="pov-chip {it.get("tone", "")}" id="{iid}" style="left:{it["x"]}px;top:{it["y"]}px;font-size:{it.get("size", 90)}px;padding:20px 44px">'
                         + (f'<img src="assets/fluent/{it["icon"]}.png" alt="" style="width:110px;height:110px">' if it.get("icon") else "")
                         + f'<span id="{iid}v">0</span>{it.get("suffix", "")}</div>')
            js.append(f'tl.fromTo("#{iid}", {{scale: 0, opacity: 0}}, {{scale: 1, opacity: 1, duration: 0.3, ease: "back.out(3)"}}, A.a{k});')
            js.append(f'(function(){{var o={{v:0}},el=document.getElementById("{iid}v");tl.fromTo(o,{{v:0}},{{v:{it["value"]},duration:{it.get("dur", 0.8)},ease:"power2.out",immediateRender:false,'
                      f'onUpdate:function(){{el.textContent=Math.round(o.v).toLocaleString("vi-VN");}}}},A.a{k}+0.1);}})();')
            js.append(f'tl.to("#{iid}", {{scale: 1.15, duration: 0.12, yoyo: true, repeat: 3}}, A.a{k} + {it.get("dur", 0.8) + 0.1});')
            sfx.append({"at": f"a{k}", "sfx": "tick"})
        if it.get("until"):
            anchors[f"u{k}"] = it["until"]
            js.append(f'tl.to("#{iid}", {{opacity: 0, scale: 0.6, duration: 0.2}}, A.u{k});')
    (out / f"pov_{sid}.html").write_text("\n".join(html_) + "\n", encoding="utf-8")
    (out / f"pov_{sid}.js").write_text("\n".join(js) + "\n", encoding="utf-8")
    return {"type": "custom", "html": f"work/custom/pov_{sid}.html", "js": f"work/custom/pov_{sid}.js", "anchors": anchors, "sfx": sfx}


def cta() -> None:
    c = spec["cta"]
    html_ = (f'<div class="fx" style="left:0;top:0;width:1080px;height:1920px;background:#0b0b0d"></div>'
             f'<div class="fx" id="pcta" style="left:60px;right:60px;top:820px;text-align:center;font:700 64px Lexend,sans-serif;color:#fff;line-height:1.3">{c["text"]}</div>'
             + img(c.get("icon", "speech_balloon"), "left:440px;top:560px;width:200px", "pctai"))
    js = ('tl.fromTo("#pcta", {opacity: 0, y: 40}, {opacity: 1, y: 0, duration: 0.4, ease: "power3.out"}, T0 + 0.1);\n'
          'tl.fromTo("#pctai", {scale: 0, rotation: -30}, {scale: 1, rotation: 0, duration: 0.4, ease: "back.out(3)"}, T0 + 0.3);\n'
          'tl.to("#pctai", {y: -20, duration: 0.45, yoyo: true, repeat: 5, ease: "sine.inOut"}, T0 + 0.7);\n')
    (out / "pov_cta.html").write_text(html_, encoding="utf-8")
    (out / "pov_cta.js").write_text(js, encoding="utf-8")


header()
cta()
scenes = []
for sc in spec["scenes"]:
    s = {k: v for k, v in sc.items() if k != "items"}
    s.setdefault("view", "source")
    ov = scene_overlay(sc)
    if ov:
        s["overlays"] = [ov]
    scenes.append(s)
scenes.append({"id": "cta", "view": "card", "start": "end", "dur": spec["cta"].get("dur", 3.2), "global": False, "captions": False,
               "overlays": [{"type": "custom", "html": "work/custom/pov_cta.html", "js": "work/custom/pov_cta.js",
                             "sfx": [{"at": "+0.1", "sfx": "whoosh-in"}, {"at": "+0.3", "sfx": "pop"}]}]})
board = {"version": 1, "music": spec.get("music"), "sfx": "auto", "auto_punch": True, "captions": True,
         "global_overlays": [{"type": "custom", "html": "work/custom/pov_head.html", "js": "work/custom/pov_head.js"}],
         "scenes": scenes}
(root / "work" / "storyboard.json").write_text(json.dumps(board, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(scenes)} cảnh → {root / 'work' / 'storyboard.json'}")
