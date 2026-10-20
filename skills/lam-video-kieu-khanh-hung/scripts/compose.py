#!/usr/bin/env python3
"""Dựng index.html (HyperFrames) từ work/storyboard.json của một dự án.

    python -I scripts/compose.py --project <thư mục dự án>

Đọc: project.json, settings.json (brand/cta của kênh), media/cut.mp4, work/cut_map.json,
work/words_cut.json, work/captions.json, work/storyboard.json.
Ghi: index.html, assets/ (font, css, gsap, icon, sfx, logo), media/ (b-roll đã cắt, nhạc đã khớp độ dài),
work/compose_report.json (bảng cảnh, mốc đã tính, SFX).
Định dạng storyboard: references/storyboard.md.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from footage import (FPS, H, SKILL, W, die, ffprobe, frames, load_inventory, load_project, load_settings,  # noqa: E402
                     channel, norm_word, read_json, run, video_filter, write_json)

GSAP_VERSION = "3.14.2"
DEFAULT_BRAND = {
    "accent": "#465fff", "accent_light": "#9cb9ff", "accent_2": "#3641f5", "accent_deep": "#161950", "deep_2": "#0d1033",
    "warm": "#f79009", "warm_strong": "#dc6803", "good": "#12b76a", "bad": "#f04438", "ink": "#070912",
}
SFX_VOLUME = {"whoosh-in": 0.16, "whoosh-out": 0.16, "pop": 0.2, "tick": 0.22, "click": 0.25, "click-btn": 0.22,
              "marker": 0.2, "confirm": 0.16, "error": 0.16, "thud": 0.2, "switch": 0.16}
SFX_LEN = {"whoosh-in": 0.37, "whoosh-out": 0.37, "pop": 0.12, "tick": 0.05, "click": 0.05, "click-btn": 0.09,
           "marker": 0.13, "confirm": 0.28, "error": 0.1, "thud": 0.5, "switch": 0.61}


def rgb(hex_color: str) -> str:
    value = hex_color.lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    return ",".join(str(int(value[i:i + 2], 16)) for i in (0, 2, 4))


def esc(text: object) -> str:
    """Thoát HTML; *chữ* thành chữ nhấn màu."""
    safe = html.escape(str(text))
    return re.sub(r"\*(.+?)\*", r'<span class="em">\1</span>', safe)


def num(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".") or "0"


def fit_size(text: str, max_px: int, width: int = 990, factor: float = 0.7) -> int:
    longest = max((len(line) for line in text.split("|")), default=1)
    return int(max(48, min(max_px, width / (factor * max(longest, 1)))))


class Composer:
    def __init__(self, root: Path, project: dict, settings: dict) -> None:
        self.root, self.project, self.settings = root, project, settings
        self.alias, self.cfg = channel(settings, project["channel"])
        self.brand = {**DEFAULT_BRAND, **(self.cfg.get("brand") or {})}
        self.board = read_json(root / "work" / "storyboard.json")
        self.cut_map = read_json(root / "work" / "cut_map.json")
        self.words = read_json(root / "work" / "words_cut.json", [])
        # Một "từ" sau bảng sửa có thể là cụm ("việc mạng xã hội"), nên neo tìm trên từng âm tiết, nhớ âm tiết thuộc từ nào.
        self.tokens: list[str] = []
        self.token_word: list[int] = []
        for index, word in enumerate(self.words):
            for part in word["text"].split():
                if norm_word(part):
                    self.tokens.append(norm_word(part))
                    self.token_word.append(index)
        self.parts: list[str] = []
        self.media: list[str] = []
        self.tl: list[str] = []
        self.sfx: list[tuple[float, str]] = []
        self.report: list[dict] = []
        self.icons: dict[str, str] = {}
        self.uid = 0
        self.assets = root / "assets"

    # ------------------------------------------------------------ tiện ích

    def nid(self, prefix: str) -> str:
        self.uid += 1
        return f"{prefix}{self.uid}"

    def icon(self, name: str | None, cls: str = "i") -> str:
        if not name:
            return ""
        if name not in self.icons:
            path = SKILL / "assets" / "icons" / f"{name}.svg"
            if not path.exists():
                names = sorted(p.stem for p in (SKILL / "assets" / "icons").glob("*.svg"))
                die(f"không có icon '{name}'. Có: {', '.join(names)}")
            svg = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S).strip()
            svg = re.sub(r'\sclass="[^"]*"', "", svg, count=1)
            svg = re.sub(r'\s(width|height)="24"', "", svg)
            self.icons[name] = re.sub(r"\s+", " ", svg)
        return self.icons[name].replace("<svg", f'<svg class="{cls}"', 1)

    def brand_file(self, value: str | None, sub: str) -> str | None:
        """Chép file thương hiệu (logo, avatar, icon nền tảng) vào assets/<sub>/ và trả đường dẫn tương đối."""
        if not value:
            return None
        src = Path(value)
        if not src.is_absolute():
            src = (SKILL / value) if (SKILL / value).exists() else (self.root / value)
        if not src.exists():
            die(f"không thấy file {value}")
        dest = self.assets / sub / src.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.stat().st_size != src.stat().st_size:
            shutil.copy2(src, dest)
        return f"assets/{sub}/{src.name}"

    def platform(self, name: str) -> str:
        path = SKILL / "assets" / "platforms" / f"{name}.svg"
        if not path.exists():
            die(f"không có logo nền tảng '{name}' trong assets/platforms")
        return f'<span class="plat"><img src="{self.brand_file(str(path), "platforms")}" alt=""></span>'

    def at(self, value: object, scene: dict, default: float | None = None) -> float:
        """Mốc thời gian trên bản cắt. Số = giây tuyệt đối; '+1.2' = tính từ đầu cảnh;
        '~cụm từ' = lúc bắt đầu nói cụm đó (thêm '+0.2' để lệch, '@2' để lấy lần thứ hai); 'c01w12' = id từ."""
        if value is None:
            if default is None:
                die(f"cảnh {scene['id']}: thiếu mốc")
            return default
        if isinstance(value, (int, float)):
            return float(value)
        text = str(value).strip()
        if text == "end":
            return self.cut_map["duration"]
        if text.startswith("+"):
            return scene["_start"] + float(text[1:])
        if re.fullmatch(r"c\d+w\d+", text):
            for word in self.words:
                if word["id"] == text:
                    return word["start"]
            die(f"cảnh {scene['id']}: không thấy từ {text} trong bản cắt")
        if text.startswith("~"):
            m = re.fullmatch(r"~(.+?)(?:@(\d+))?([+-][\d.]+)?", text)
            phrase, nth, shift = m.group(1), int(m.group(2) or 1), float(m.group(3) or 0)
            target = [norm_word(t) for t in phrase.split() if norm_word(t)]
            hits = [self.token_word[i] for i in range(len(self.tokens) - len(target) + 1) if self.tokens[i:i + len(target)] == target]
            hits = list(dict.fromkeys(hits))
            inside = [i for i in hits if scene["_start"] - 0.6 <= self.words[i]["start"] < scene["_end"] + 0.6]
            pool = inside or [i for i in hits if self.words[i]["start"] >= scene["_start"] - 0.6] or hits
            if len(pool) < nth:
                spoken = " ".join(w["text"] for w in self.words if scene["_start"] <= w["start"] < scene["_end"])
                die(f"cảnh {scene['id']}: không thấy cụm '{phrase}' (lần {nth}). Lời trong cảnh: {spoken[:300]}")
            return self.words[pool[nth - 1]]["start"] + shift
        die(f"cảnh {scene['id']}: mốc '{value}' không hiểu được")
        return 0.0

    def tween(self, target: str, start: dict | None, end: dict, t: float) -> None:
        if start is None:
            self.tl.append(f"tl.to({json.dumps(target)}, {json.dumps(end)}, {num(t)});")
        else:
            self.tl.append(f"tl.fromTo({json.dumps(target)}, {json.dumps(start)}, {json.dumps(end)}, {num(t)});")

    def setp(self, target: str, props: dict, t: float) -> None:
        self.tl.append(f"tl.set({json.dumps(target)}, {json.dumps(props)}, {num(t)});")

    def pop_in(self, target: str, t: float, kind: str = "up") -> None:
        starts = {"up": {"opacity": 0, "y": 34}, "down": {"opacity": 0, "y": -34}, "left": {"opacity": 0, "x": -60},
                  "right": {"opacity": 0, "x": 60}, "zoom": {"opacity": 0, "scale": 1.18}, "pop": {"opacity": 0, "scale": 0.6}}
        ends = {"up": {"y": 0}, "down": {"y": 0}, "left": {"x": 0}, "right": {"x": 0}, "zoom": {"scale": 1}, "pop": {"scale": 1}}
        ease = "back.out(2)" if kind == "pop" else "power3.out"
        self.tween(target, starts[kind], {"opacity": 1, **ends[kind], "duration": 0.34, "ease": ease}, t)

    def fade_out(self, target: str, t: float) -> None:
        self.tween(target, None, {"opacity": 0, "duration": 0.2, "ease": "power1.in"}, t)

    def cue(self, t: float, name: str) -> None:
        if self.board.get("sfx", "auto") != "off":
            self.sfx.append((t, name))

    # ------------------------------------------------------------ khung chung

    def prepare(self) -> list[dict]:
        scenes = self.board.get("scenes") or die("storyboard chưa có scenes")
        cut_len = self.cut_map["duration"]
        for scene in scenes:
            scene.setdefault("id", self.nid("s"))
            scene["_start"] = 0.0
            scene["_end"] = cut_len
        # Mốc đầu cảnh có thể là cụm từ: tìm từ đầu cảnh trước trở đi, để cụm lặp lại không bắt nhầm lần nói trước.
        floor = 0.0
        for i, scene in enumerate(scenes):
            if scene.get("start") is None and i > 0:
                die(f"cảnh {scene['id']}: thiếu start (chỉ cảnh đầu được bỏ trống, mặc định 0)")
            scene["_start"] = floor
            scene["_start"] = self.at(scene.get("start"), scene, 0.0)
            floor = scene["_start"]
        for i, scene in enumerate(scenes):
            nxt = scenes[i + 1]["_start"] if i + 1 < len(scenes) else None
            scene["_end"] = self.at(scene.get("end"), scene, nxt if nxt is not None else cut_len)
            if "dur" in scene:
                scene["_end"] = scene["_start"] + float(scene["dur"])
        scenes.sort(key=lambda s: s["_start"])
        for i, scene in enumerate(scenes):
            scene["_start"] = frames(scene["_start"])
            scene["_end"] = frames(scene["_end"])
            if i == 0 and scene["_start"] > 0.05:
                die(f"cảnh đầu {scene['id']} phải bắt đầu ở 0 (đang {scene['_start']})")
            if i > 0:
                prev = scenes[i - 1]
                if abs(scene["_start"] - prev["_end"]) > 0.08:
                    die(f"hở/chồng giữa {prev['id']} (hết {prev['_end']}) và {scene['id']} (bắt đầu {scene['_start']})")
                scene["_start"] = prev["_end"]
            if scene["_end"] - scene["_start"] < 0.3:
                die(f"cảnh {scene['id']} ngắn quá ({scene['_end'] - scene['_start']:.2f}s)")
        if scenes[-1]["_end"] < cut_len - 0.05:
            die(f"cảnh cuối hết ở {scenes[-1]['_end']} nhưng bản cắt dài {cut_len}: lời cuối sẽ mất hình")
        # Đoạn giọng VieNeu trong bản cắt chỉ có khung đen, nên phải phủ bằng thẻ hoặc b-roll.
        for seg in self.cut_map["segments"]:
            if seg["kind"] != "tts":
                continue
            for scene in scenes:
                if scene.get("view", "source") == "source" and scene["_start"] < seg["out_end"] - 0.05 and seg["out_start"] + 0.05 < scene["_end"]:
                    die(f"cảnh {scene['id']} (source) đè lên đoạn giọng VieNeu {seg['out_start']}–{seg['out_end']}s (khung đen). "
                        "Dùng view card, broll hoặc end cho đoạn này.")
        return scenes

    def css(self) -> str:
        b = self.brand
        fonts = []
        ranges = {
            "vietnamese": "U+0102-0103, U+0110-0111, U+0128-0129, U+0168-0169, U+01A0-01A1, U+01AF-01B0, U+0300-0301, U+0303-0304, U+0308-0309, U+0323, U+0329, U+1EA0-1EF9, U+20AB",
            "latin-ext": "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF",
            "latin": "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD",
        }
        for subset, rng in ranges.items():
            rel = self.brand_file(str(SKILL / "assets" / "fonts" / f"lexend-{subset}.woff2"), "fonts")
            fonts.append(f'@font-face {{ font-family: "Lexend"; font-weight: 100 900; font-style: normal; font-display: block; '
                         f'src: url("{rel}") format("woff2"); unicode-range: {rng}; }}')
        root_vars = (f":root {{ --accent: {b['accent']}; --accent-rgb: {rgb(b['accent'])}; --accent-light: {b['accent_light']}; "
                     f"--accent-light-rgb: {rgb(b['accent_light'])}; --accent-2: {b['accent_2']}; --accent-deep: {b['accent_deep']}; "
                     f"--deep-2: {b['deep_2']}; --warm: {b['warm']}; --warm-rgb: {rgb(b['warm'])}; --warm-strong: {b['warm_strong']}; --good: {b['good']}; "
                     f"--bad: {b['bad']}; --bad-rgb: {rgb(b['bad'])}; --ink: {b['ink']}; }}")
        extra = (".scene { position: absolute; inset: 0; } .scene-in { position: absolute; inset: 0; } .title .ln { display: block; } "
                 ".broll { position: absolute; inset: 0; z-index: 5; overflow: hidden; } "
                 ".shade-top { position: absolute; left: 0; right: 0; top: 0; height: 820px; "
                 "background: linear-gradient(180deg, rgba(5,7,20,.82) 0%, rgba(5,7,20,.5) 55%, transparent 100%); }")
        shutil.copy2(SKILL / "assets" / "blocks.css", self.assets / "blocks.css")
        return "\n".join(fonts + [root_vars, extra])

    def gsap(self) -> str:
        cache = SKILL / ".cache" / f"gsap-{GSAP_VERSION}.min.js"
        if not cache.exists():
            cache.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(f"https://cdn.jsdelivr.net/npm/gsap@{GSAP_VERSION}/dist/gsap.min.js", cache)
        shutil.copy2(cache, self.assets / "gsap.min.js")
        return "assets/gsap.min.js"

    # ------------------------------------------------------------ cảnh

    def scene_source(self, scene: dict, z: int) -> str:
        t0, t1 = scene["_start"], scene["_end"]
        base = float(scene.get("punch", 1.0))
        focus = scene.get("focus") or {}
        origin = f"{num(float(focus.get('x', 0.5)) * 100)}% {num(float(focus.get('y', 0.4)) * 100)}%"
        blur = float(scene.get("blur", 0))
        self.setp("#arw-in", {"scale": base, "transformOrigin": origin, "filter": f"blur({num(blur)}px)",
                              "x": 0, "y": 0}, t0)
        self.setp("#dim", {"opacity": float(scene.get("dim", 0.55 if blur else 0))}, t0)
        if scene.get("push"):
            self.tween("#arw-in", {"scale": base}, {"scale": float(scene["push"]), "duration": t1 - t0, "ease": "none"}, t0)
        elif self.board.get("auto_punch", True) and scene.get("auto_punch", True):
            # Mỗi mối nối nằm giữa cảnh (cùng góc máy) đổi cỡ khung 1.0 ↔ 1.1 để che giật hình.
            level = 0
            for seg in self.cut_map["segments"][1:]:
                if t0 + 0.2 < seg["out_start"] < t1 - 0.2:
                    level ^= 1
                    self.setp("#arw-in", {"scale": base * (1.1 if level else 1.0)}, seg["out_start"])
        if scene.get("enter") == "blur":
            self.tween("#arw-in", {"filter": "blur(22px)"}, {"filter": f"blur({num(blur)}px)", "duration": 0.35, "ease": "power2.out"}, t0)
        return self.overlay_section(scene, z, "")

    def scene_broll(self, scene: dict, z: int) -> str:
        t0, t1 = scene["_start"], scene["_end"]
        sid = scene["id"]
        if scene.get("still"):
            rel = self.brand_file(scene["still"], "stills")
            self.parts.append(f'<img id="b-{sid}" class="clip broll" src="{rel}" data-start="{num(t0)}" data-duration="{num(t1 - t0)}" '
                              f'data-track-index="3" style="z-index:{z}; object-fit:cover; width:100%; height:100%" alt="">')
            if scene.get("push"):
                self.tween(f"#b-{sid}", {"scale": 1.0}, {"scale": float(scene["push"]), "duration": t1 - t0, "ease": "none"}, t0)
        else:
            out = self.root / "media" / f"broll_{sid}.mp4"
            inv = load_inventory(self.root)
            clip = inv["clips"].get(scene.get("clip")) or die(f"cảnh {sid}: b-roll cần 'clip' có trong inventory")
            length = t1 - t0
            src_from = float(scene.get("from", 0))
            rate = float(scene.get("speed", 1.0))
            if src_from + length * rate > clip["duration"] + 0.05:
                die(f"cảnh {sid}: b-roll {scene['clip']} từ {src_from}s không đủ {length * rate:.1f}s nguồn")
            vf = video_filter(clip, scene.get("crop", "fill")) + (f",setpts=PTS/{rate}" if rate != 1 else "")
            run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{src_from:.3f}", "-i", str(self.root / clip["file"]),
                 "-t", f"{length * rate + 0.2:.3f}", "-an", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                 "-pix_fmt", "yuv420p", str(out)])
            inner = self.nid("bw")
            self.parts.append(f'<div class="broll" style="z-index:{z}"><div class="arw-in" id="{inner}" data-layout-allow-overflow>'
                              f'<video id="b-{sid}" class="clip" src="media/{out.name}" data-start="{num(t0)}" data-duration="{num(length)}" '
                              f'data-track-index="3" muted playsinline></video></div></div>')
            punch = float(scene.get("punch", 1.0))
            if scene.get("push"):
                self.tween(f"#{inner}", {"scale": punch}, {"scale": float(scene["push"]), "duration": length, "ease": "none"}, t0)
            elif punch != 1.0:
                self.setp(f"#{inner}", {"scale": punch}, t0)
        return self.overlay_section(scene, z + 1, "")

    def scene_card(self, scene: dict, z: int) -> str:
        t0 = scene["_start"]
        sid = scene["id"]
        head = ""
        body_top = scene.get("body_top")
        if scene.get("kicker") or scene.get("title"):
            k_id, t_id = f"{sid}-k", f"{sid}-t"
            title = str(scene.get("title", ""))
            size = fit_size(title, int(scene.get("title_size", 132)))
            lines = "".join(f'<span class="ln">{esc(x.strip())}</span>' for x in title.split("|"))
            head = (f'<div class="card-head">' + (f'<div class="kicker" id="{k_id}">{esc(scene["kicker"])}</div>' if scene.get("kicker") else "")
                    + (f'<div class="title" id="{t_id}" style="font-size:{size}px">{lines}</div>' if title else "") + "</div>")
            if scene.get("kicker"):
                self.pop_in(f"#{k_id}", t0 + 0.02, "down")
            if title:
                tt = self.at(scene.get("title_at"), scene, t0 + 0.08)
                self.tween(f"#{t_id}", {"opacity": 0, "scale": 1.25}, {"opacity": 1, "scale": 1, "duration": 0.38, "ease": "power4.out"}, tt)
            if body_top is None:
                # Đầu thẻ: top 136 + dòng nhỏ 47 + chữ lớn (mỗi dòng 0,98 cỡ chữ, cộng đệm dấu 0,42 cỡ chữ) + 50 khoảng thở.
                nlines = title.count("|") + 1 if title else 0
                body_top = 136 + (47 if scene.get("kicker") else 0) + (int(size * (0.98 * nlines + 0.42)) if title else 0) + 50
        widget = self.widget(scene.get("widget"), scene) if scene.get("widget") else ""
        body = (f'<div class="card-body{" top" if scene.get("body_align") == "top" else ""}" style="--body-top:{int(body_top or 300)}px">'
                f'{widget}</div>') if widget else ""
        if self.board.get("sfx", "auto") != "off" and scene.get("_prev_view") not in ("card", "end"):
            self.cue(t0, "whoosh-in")
        return self.overlay_section(scene, z, f'<div class="bg"></div><div class="scene-in">{head}{body}</div>')

    def scene_end(self, scene: dict, z: int) -> str:
        t0 = scene["_start"]
        sid = scene["id"]
        b = self.brand
        logo = self.brand_file(b.get("logo"), "brand")
        if scene.get("kind", "brand") == "brand":
            chips = scene.get("chips", b.get("chips", []))
            inner = (f'<div class="logo-big" id="{sid}-logo"><img src="{logo}" alt=""></div>' if logo else "")
            inner += f'<div class="title" id="{sid}-name" style="font-size:{fit_size(scene.get("name", b.get("logo_text", "")), 130)}px">{esc(scene.get("name", b.get("logo_text", "")))}</div>'
            if scene.get("tagline", b.get("tagline")):
                inner += f'<div class="tagline" id="{sid}-tag">{esc(scene.get("tagline", b.get("tagline")))}</div>'
            if chips:
                inner += '<div class="chips">' + "".join(
                    f'<span class="chip" id="{sid}-c{i}">{self.icon(c.get("icon"), "ic")}{esc(c["text"])}</span>' for i, c in enumerate(chips)) + "</div>"
            if logo:
                self.pop_in(f"#{sid}-logo", t0 + 0.05, "pop")
            self.tween(f"#{sid}-name", {"opacity": 0, "scale": 1.2}, {"opacity": 1, "scale": 1, "duration": 0.4, "ease": "power4.out"}, t0 + 0.3)
            if scene.get("tagline", b.get("tagline")):
                self.pop_in(f"#{sid}-tag", t0 + 0.6)
            for i in range(len(chips)):
                self.pop_in(f"#{sid}-c{i}", t0 + 0.85 + 0.12 * i, "pop")
            self.cue(t0 + 0.05, "whoosh-out")
        else:
            cta = {**(self.cfg.get("cta") or {}), **{k: v for k, v in scene.items() if k in ("kicker", "title", "offers", "button", "url")}}
            inner = (f'<div class="logo-small" id="{sid}-logo">' + (f'<img src="{logo}" alt="">' if logo else "") + f'{esc(b.get("logo_text", ""))}</div>')
            if cta.get("kicker"):
                inner += f'<div class="kicker" id="{sid}-k">{esc(cta["kicker"])}</div>'
            inner += f'<div class="title" id="{sid}-t" style="font-size:{fit_size(cta.get("title", ""), 140)}px">{esc(cta.get("title", ""))}</div>'
            for i, offer in enumerate(cta.get("offers", [])):
                inner += (f'<div class="offer" id="{sid}-o{i}"><div class="offer-l">{esc(offer.get("label", ""))}</div>'
                          f'<div class="offer-v">{esc(offer.get("value", ""))}</div></div>')
            if cta.get("button"):
                inner += f'<div class="cta-btn" id="{sid}-b">{esc(cta["button"])}</div>'
            if cta.get("url"):
                inner += f'<div class="cta-url" id="{sid}-u">{esc(cta["url"])}</div>'
            self.pop_in(f"#{sid}-logo", t0 + 0.02, "down")
            if cta.get("kicker"):
                self.pop_in(f"#{sid}-k", t0 + 0.12, "down")
            self.tween(f"#{sid}-t", {"opacity": 0, "scale": 1.25}, {"opacity": 1, "scale": 1, "duration": 0.4, "ease": "power4.out"}, t0 + 0.25)
            for i in range(len(cta.get("offers", []))):
                self.pop_in(f"#{sid}-o{i}", t0 + 0.7 + 0.35 * i)
            tb = t0 + 0.8 + 0.35 * len(cta.get("offers", []))
            if cta.get("button"):
                self.pop_in(f"#{sid}-b", tb, "pop")
                self.tween(f"#{sid}-b", {"scale": 1}, {"scale": 1.06, "duration": 0.6, "ease": "sine.inOut", "yoyo": True,
                                                       "repeat": max(0, int((scene["_end"] - tb - 0.5) / 0.6) - 1),
                                                       "immediateRender": False}, tb + 0.45)
                self.cue(tb, "click-btn")
            if cta.get("url"):
                self.pop_in(f"#{sid}-u", tb + 0.15)
        return self.overlay_section(scene, z, f'<div class="bg"></div><div class="end-wrap">{inner}</div>')

    def overlay_section(self, scene: dict, z: int, content: str) -> str:
        overlays = "".join(self.overlay(o, scene) for o in scene.get("overlays", []))
        t0, t1 = scene["_start"], scene["_end"]
        return (f'<section class="clip scene" id="sc-{scene["id"]}" data-start="{num(t0)}" data-duration="{num(t1 - t0)}" '
                f'data-track-index="{4 if scene["view"] in ("card", "end") else 6}" style="z-index:{z}">{content}{overlays}</section>')

    # ------------------------------------------------------------ lớp phủ

    def overlay(self, o: dict, scene: dict) -> str:
        kind = o.get("type")
        oid = self.nid("o")
        t = self.at(o.get("at"), scene, scene["_start"] + 0.1)
        until = self.at(o["until"], scene) if o.get("until") is not None else None
        if kind == "hook":
            lines = []
            for i, line in enumerate(o["lines"]):
                lid = f"{oid}-{i}"
                accent = line.get("accent", False)
                size = fit_size(line["text"], 170 if accent else 112)
                lines.append(f'<div class="title{"" if accent else " white"}" id="{lid}" style="font-size:{size}px">{esc(line["text"])}</div>')
                lt = self.at(line.get("at"), scene, t + 0.35 * i)
                self.tween(f"#{lid}", {"opacity": 0, "scale": 1.35 if accent else 1.2},
                           {"opacity": 1, "scale": 1, "duration": 0.32, "ease": "back.out(1.6)" if accent else "power4.out"}, lt)
                self.cue(lt, "thud" if accent else "pop")
            html_ = f'<div class="hook" id="{oid}">{"".join(lines)}</div>'
        elif kind == "headline":
            size = fit_size(o.get("title", ""), int(o.get("size", 130)))
            shade = '<div class="shade-top"></div>' if o.get("shade", True) else ""
            html_ = (f'<div id="{oid}">{shade}<div class="head" style="--y:{int(o.get("y", 160))}px">'
                     + (f'<div class="kicker" id="{oid}-k">{esc(o["kicker"])}</div>' if o.get("kicker") else "")
                     + f'<div class="title" id="{oid}-t" style="font-size:{size}px">{esc(o.get("title", ""))}</div></div></div>')
            if o.get("kicker"):
                self.pop_in(f"#{oid}-k", t, "down")
            self.tween(f"#{oid}-t", {"opacity": 0, "scale": 1.25}, {"opacity": 1, "scale": 1, "duration": 0.36, "ease": "power4.out"}, t + 0.08)
        elif kind == "pill":
            tone = o.get("tone", "dark")
            icon = self.icon(o.get("icon", "sparkles"))
            html_ = (f'<div class="pill {tone}" id="{oid}" style="--y:{int(o.get("y", 150))}px"><span class="pill-b" id="{oid}-b">'
                     f'<span class="pill-i">{icon}</span>{esc(o["text"])}</span></div>')
            self.pop_in(f"#{oid}-b", t, "down")
            self.cue(t, "click")
        elif kind == "share":
            prompt = {**(self.cfg.get("share_prompt") or {}), **o}
            html_ = (f'<div class="share" id="{oid}" style="--y:{int(o.get("y", 290))}px"><div><div class="share-q">{esc(prompt.get("question", ""))}</div>'
                     f'<div class="share-l">{esc(prompt.get("line", ""))}</div></div><span class="share-b">{self.icon("share-2")}</span></div>')
            self.pop_in(f"#{oid}", t, "right")
            self.cue(t, "pop")
        elif kind == "sticker":
            html_ = (f'<div class="sticker{" brand" if o.get("tone") == "brand" else ""}" id="{oid}" '
                     f'style="--x:{int(o.get("x", 560))}px;--y:{int(o.get("y", 520))}px;--size:{int(o.get("size", 40))}px">{esc(o["text"])}</div>')
            self.tween(f"#{oid}", {"opacity": 0, "scale": 2.2, "rotation": float(o.get("rotate", -7)) - 14},
                       {"opacity": 1, "scale": 1, "rotation": float(o.get("rotate", -7)), "duration": 0.3, "ease": "back.out(2.2)"}, t)
            self.cue(t, "pop")
        elif kind == "nametag":
            avatar = self.brand_file(o.get("avatar") or self.brand.get("avatar") or self.brand.get("logo"), "brand")
            nt_cls = "nt-a" if (o.get("avatar") or self.brand.get("avatar")) else "nt-a logo"
            sticker = (f'<span class="sticker" id="{oid}-s" style="--size:36px">{esc(o["sticker"])}</span>' if o.get("sticker") else "")
            html_ = (f'<div class="nametag" id="{oid}" style="--y:{int(o.get("y", 290))}px"><span class="nt-b" id="{oid}-b">'
                     f'<span class="{nt_cls}"><img src="{avatar}" alt=""></span>{esc(o["name"])}</span>{sticker}</div>')
            self.pop_in(f"#{oid}-b", t, "left")
            if o.get("sticker"):
                st = self.at(o.get("sticker_at"), scene, t + 0.6)
                self.tween(f"#{oid}-s", {"opacity": 0, "scale": 2, "rotation": -20}, {"opacity": 1, "scale": 1, "rotation": -5,
                                                                                      "duration": 0.3, "ease": "back.out(2.2)"}, st)
                self.cue(st, "pop")
        elif kind == "tap":
            html_ = f'<div class="tap" id="{oid}" style="--x:{int(o["x"])}px;--y:{int(o["y"])}px"><b id="{oid}-d"></b><i id="{oid}-r"></i></div>'
            self.tween(f"#{oid}-d", {"opacity": 0, "scale": 0.4}, {"opacity": 0.9, "scale": 1, "duration": 0.12, "ease": "power2.out"}, t)
            self.tween(f"#{oid}-d", None, {"opacity": 0, "duration": 0.3, "ease": "power1.in"}, t + 0.25)
            self.tween(f"#{oid}-r", {"opacity": 1, "scale": 0.3}, {"opacity": 0, "scale": 1.5, "duration": 0.7, "ease": "power2.out"}, t)
            self.cue(t, "click-btn")
            until = None
        elif kind == "custom":
            # Đồ hoạ riêng phủ cả khung 1080×1920 (dùng được trên cảnh quay lẫn thẻ), cùng hợp đồng với widget custom.
            html_ = f'<div class="ov-custom" id="{oid}" style="position:absolute;inset:0">{self.custom(o, scene, oid)}</div>'
        else:
            die(f"cảnh {scene['id']}: lớp phủ '{kind}' không có. Có: hook, headline, pill, share, sticker, nametag, tap, custom")
            return ""
        if until is not None:
            self.fade_out(f"#{oid}", until)
        return html_

    # ------------------------------------------------------------ đồ hoạ trong thẻ

    def spread(self, items: list[dict], scene: dict, key: str = "at") -> list[float]:
        t0, t1 = scene["_start"], scene["_end"]
        span = max(0.4, (t1 - t0) * 0.6)
        return [self.at(item.get(key), scene, t0 + 0.35 + span * i / max(1, len(items))) for i, item in enumerate(items)]

    def widget(self, w: dict, scene: dict) -> str:
        kind = w.get("type")
        wid = self.nid("w")
        t0 = scene["_start"]
        if kind == "list":
            tone = w.get("panel", "light")
            items = w["items"]
            times = self.spread(items, scene)
            rows = []
            for i, (item, ti) in enumerate(zip(items, times)):
                rid = f"{wid}-{i}"
                check = f'<span class="li-c" id="{rid}-c">{self.icon("check")}</span>' if item.get("check") is not None else ""
                strike = f'<span class="li-s" id="{rid}-s" data-layout-allow-occlusion></span>' if item.get("strike") is not None else ""
                rows.append(f'<div class="li" id="{rid}"><span class="li-i">{self.icon(item.get("icon", "check"))}</span>'
                            f'<span class="li-t" id="{rid}-t" data-layout-allow-occlusion>{esc(item["text"])}</span>{check}{strike}</div>')
                self.pop_in(f"#{rid}", ti)
                self.cue(ti, "tick")
                if item.get("strike") is not None:
                    ts = self.at(item["strike"], scene)
                    self.tween(f"#{rid}-s", {"scaleX": 0}, {"scaleX": 1, "duration": 0.3, "ease": "power2.out"}, ts)
                    self.tween(f"#{rid}-t", None, {"opacity": 0.38, "duration": 0.3}, ts)
                    self.cue(ts, "marker")
                if item.get("check") is not None:
                    tc = self.at(item["check"], scene)
                    self.tween(f"#{rid}-c", {"scale": 0, "opacity": 0}, {"scale": 1, "opacity": 1, "duration": 0.3, "ease": "back.out(2.4)"}, tc)
                    self.cue(tc, "confirm")
            label = f'<div class="w-label">{esc(w["label"])}</div>' if w.get("label") else ""
            stamp = ""
            if w.get("stamp"):
                st = self.at(w["stamp"].get("at"), scene, scene["_end"] - 1.2)
                logo = self.brand_file(self.brand.get("logo"), "brand")
                stamp = f'<div class="stamp" id="{wid}-st"><img src="{logo}" alt="">{esc(w["stamp"]["text"])}</div>'
                self.tween(f"#{wid}-st", {"opacity": 0, "scale": 2.4, "rotation": -18}, {"opacity": 1, "scale": 1, "rotation": -6,
                                                                                         "duration": 0.32, "ease": "back.out(1.8)"}, st)
                self.cue(st, "thud")
            self.pop_in(f"#{wid}", t0 + 0.1, "zoom")
            return f'<div class="w-list {tone}" id="{wid}">{label}{"".join(rows)}</div>{stamp}'

        if kind == "steps":
            items = w["items"]
            times = self.spread(items, scene)
            tile = {1: 300, 2: 300, 3: 270, 4: 222, 5: 178}.get(len(items), 170)
            cells = []
            for i, (item, ti) in enumerate(zip(items, times)):
                if i:
                    cells.append(f'<span class="st-link" id="{wid}-l{i}"></span>')
                    self.tween(f"#{wid}-l{i}", {"scaleX": 0}, {"scaleX": 1, "duration": 0.2, "ease": "power2.out"}, ti - 0.12)
                cells.append(f'<div class="st" id="{wid}-{i}"><span class="st-i">{self.icon(item.get("icon", "check"))}</span>'
                             f'<span class="st-t">{esc(item["text"])}</span></div>')
                self.pop_in(f"#{wid}-{i}", ti, "pop")
                self.cue(ti, "tick")
            label = ""
            if w.get("label"):
                label = f'<div class="w-steps-label" id="{wid}-lb">{self.icon(w.get("label_icon", "monitor"), "ic")}{esc(w["label"])}</div>'
                self.pop_in(f"#{wid}-lb", times[0] - 0.2 if times else t0)
            return f'{label}<div class="w-steps" style="--tile-w:{tile}px">{"".join(cells)}</div>'

        if kind == "bars":
            rows = []
            for i, item in enumerate(w["items"]):
                rid = f"{wid}-{i}"
                ti = self.at(item.get("at"), scene, t0 + 0.4 + 0.9 * i)
                dur = float(item.get("dur", 0.9))
                tag = f'<span class="bar-tag" id="{rid}-g">{esc(item["tag"])}</span>' if item.get("tag") else ""
                rows.append(f'<div class="bar-row" id="{rid}"><div class="bar-top"><span>{esc(item["label"])}</span>{tag}</div>'
                            f'<div class="bar-track"><span class="bar-fill" id="{rid}-f"></span></div></div>')
                self.pop_in(f"#{rid}", ti - 0.15)
                self.tween(f"#{rid}-f", {"scaleX": 0}, {"scaleX": float(item.get("value", 1)), "duration": dur, "ease": "power2.out"}, ti)
                if item.get("tag"):
                    tg = self.at(item.get("tag_at"), scene, ti + dur)
                    self.tween(f"#{rid}-g", {"opacity": 0, "scale": 2}, {"opacity": 1, "scale": 1, "duration": 0.28, "ease": "back.out(2.4)"}, tg)
                    self.cue(tg, "pop")
            return f'<div class="w-bars">{"".join(rows)}</div>'

        if kind == "chat":
            avatar = self.brand_file(w.get("avatar") or self.brand.get("avatar") or self.brand.get("logo"), "brand")
            av_cls = "av" if (w.get("avatar") or self.brand.get("avatar")) else "av logo"
            parts = []
            if w.get("header"):
                parts.append(f'<div class="chat-head" id="{wid}-h"><span class="{av_cls}"><img src="{avatar}" alt=""></span><div>'
                             f'<div class="chat-h1">{esc(w["header"].get("title", ""))}</div><div class="chat-h2">{esc(w["header"].get("sub", ""))}</div></div></div>')
                self.pop_in(f"#{wid}-h", t0 + 0.05, "down")
            times = self.spread(w["items"], scene)
            for i, (item, ti) in enumerate(zip(w["items"], times)):
                mid = f"{wid}-{i}"
                if item.get("from", "user") == "user":
                    parts.append(f'<div class="msg user" id="{mid}"><div class="bub-u">{esc(item["text"])}</div></div>')
                    self.cue(ti, "pop")
                else:
                    plats = "".join(self.platform(p) for p in item.get("platforms", []))
                    parts.append(f'<div class="msg bot" id="{mid}"><span class="{av_cls}"><img src="{avatar}" alt=""></span>'
                                 f'<div class="bub-b">{esc(item["text"])}{plats}</div></div>')
                    self.cue(ti, "tick")
                self.tween(f"#{mid}", {"opacity": 0, "y": 30, "scale": 0.92}, {"opacity": 1, "y": 0, "scale": 1, "duration": 0.3, "ease": "back.out(1.6)"}, ti)
            if w.get("mic", True):
                parts.append(f'<div class="mic-wrap" id="{wid}-m"><span class="mic-ring" id="{wid}-r"></span><span class="mic">{self.icon("mic")}</span></div>')
                if w.get("mic_label"):
                    parts.append(f'<div class="mic-label">{esc(w["mic_label"])}</div>')
                self.pop_in(f"#{wid}-m", t0 + 0.1, "pop")
                self.tween(f"#{wid}-r", {"rotation": 0}, {"rotation": 120, "duration": scene["_end"] - t0, "ease": "none"}, t0)
            return f'<div class="w-chat">{"".join(parts)}</div>'

        if kind == "counter":
            ti = self.at(w.get("at"), scene, t0 + 0.3)
            dur = float(w.get("dur", 1.0))
            start_val, end_val = float(w.get("from", 0)), float(w["value"])
            fmt = f'{json.dumps(w.get("prefix", ""))} + Math.round(o.v).toLocaleString("vi-VN") + {json.dumps(w.get("suffix", ""))}'
            self.tl.append(f'(function(){{var o={{v:{start_val}}},el=document.getElementById("{wid}-n");'
                           f'tl.fromTo(o,{{v:{start_val}}},{{v:{end_val},duration:{dur},ease:"power2.out",immediateRender:false,onUpdate:function(){{el.textContent={fmt};}}}},{num(ti)});}})();')
            self.pop_in(f"#{wid}", ti - 0.1, "zoom")
            self.cue(ti + dur, "thud")
            initial = f'{w.get("prefix", "")}{int(start_val):,}{w.get("suffix", "")}'.replace(",", ".")
            return (f'<div class="w-counter" id="{wid}"><div class="num" id="{wid}-n">{esc(initial)}</div>'
                    + (f'<div class="num-label">{esc(w["label"])}</div>' if w.get("label") else "")
                    + (f'<div class="num-sub">{esc(w["sub"])}</div>' if w.get("sub") else "") + "</div>")

        if kind == "hub":
            items = w["items"]
            if len(items) != 3:
                die(f"cảnh {scene['id']}: hub cần đúng 3 mục (trái, dưới, phải)")
            center = self.brand_file(w.get("center") or self.brand.get("avatar") or self.brand.get("logo"), "brand")
            center_cls = "" if (w.get("center") or self.brand.get("avatar")) else " logo"
            pos = [("left:0;top:40px", ""), ("left:136px;top:340px", " wide"), ("left:692px;top:40px", "")]
            tiles = []
            for i, (item, (style, extra)) in enumerate(zip(items, pos)):
                tiles.append(f'<div class="hub-t{extra}" id="{wid}-{i}" style="{style}"><span class="hub-n">{i + 1}</span>'
                             f'<span class="hub-i">{self.icon(item.get("icon", "sparkles"))}</span><span class="hub-h">{esc(item["title"])}</span>'
                             + (f'<span class="hub-s">{esc(item["sub"])}</span>' if item.get("sub") else "")
                             + (f'<span class="sticker" id="{wid}-{i}-g" style="position:relative;left:0;top:0;--size:30px">{esc(item["badge"])}</span>'
                                if item.get("badge") else "") + "</div>")
            html_ = (f'<div class="w-hub" id="{wid}"><span class="hub-link" style="left:300px;width:81px"></span>'
                     f'<span class="hub-link" style="left:611px;width:81px"></span>'
                     f'<div class="hub-c{center_cls}" id="{wid}-c"><img src="{center}" alt=""></div>{"".join(tiles)}</div>')
            self.pop_in(f"#{wid}-c", t0 + 0.05, "pop")
            for i in range(3):
                self.pop_in(f"#{wid}-{i}", t0 + 0.15 + 0.08 * i, "zoom")
            if w.get("active") is not None:
                # Chờ các ô vào xong (t0 + 0.15 + 0.16 + 0.34) rồi mới làm sáng ô đang nói, để hai tween không chồng nhau.
                ta = max(self.at(w.get("active_at"), scene, t0 + 0.7), t0 + 0.68)
                active = int(w["active"])
                for i in range(3):
                    if i == active:
                        self.tween(f"#{wid}-{i}", None, {"scale": 1.05, "borderColor": self.brand["accent_light"],
                                                         "backgroundColor": f"rgba({rgb(self.brand['accent'])},0.24)",
                                                         "boxShadow": f"0 0 50px rgba({rgb(self.brand['accent'])},0.85)",
                                                         "duration": 0.3, "ease": "power2.out"}, ta)
                    else:
                        self.tween(f"#{wid}-{i}", None, {"opacity": 0.32, "duration": 0.3}, ta)
                self.cue(ta, "switch")
                badge = items[active].get("badge")
                if badge:
                    tb = self.at(items[active].get("badge_at"), scene, ta + 0.5)
                    self.tween(f"#{wid}-{active}-g", {"opacity": 0, "scale": 2, "rotation": -18},
                               {"opacity": 1, "scale": 1, "rotation": -4, "duration": 0.3, "ease": "back.out(2.2)"}, tb)
                    self.cue(tb, "pop")
            for i, item in enumerate(items):
                if item.get("badge") and i != w.get("active"):
                    self.setp(f"#{wid}-{i}-g", {"opacity": 0}, t0)
            return html_

        if kind == "cross":
            tc = self.at(w.get("cross_at"), scene, t0 + 0.8)
            parts = (f'<div class="cross-t" id="{wid}-t"><span class="cross-i">{self.icon(w.get("icon", "keyboard"))}</span>'
                     f'<span class="cross-l">{esc(w.get("label", ""))}</span><span class="cross-x" id="{wid}-x1"></span>'
                     f'<span class="cross-x" id="{wid}-x2"></span></div>')
            self.pop_in(f"#{wid}-t", t0 + 0.1, "zoom")
            self.tween(f"#{wid}-x1", {"scaleX": 0, "rotation": 38}, {"scaleX": 1, "rotation": 38, "duration": 0.22, "ease": "power3.out"}, tc)
            self.tween(f"#{wid}-x2", {"scaleX": 0, "rotation": -38}, {"scaleX": 1, "rotation": -38, "duration": 0.22, "ease": "power3.out"}, tc + 0.12)
            self.cue(tc, "error")
            then = ""
            if w.get("then"):
                tt = self.at(w["then"].get("at"), scene, tc + 0.8)
                then = (f'<div class="cross-then" id="{wid}-n"><div class="mic-wrap"><span class="mic-ring"></span><span class="mic">'
                        f'{self.icon(w["then"].get("icon", "mic"))}</span></div><div class="cross-l">{esc(w["then"].get("label", ""))}</div></div>')
                self.tween(f"#{wid}-t", None, {"opacity": 0, "scale": 0.85, "duration": 0.25}, tt)
                self.tween(f"#{wid}-n", {"opacity": 0, "scale": 0.7}, {"opacity": 1, "scale": 1, "duration": 0.35, "ease": "back.out(1.8)"}, tt + 0.1)
                self.cue(tt + 0.1, "pop")
            return f'<div class="w-cross">{parts}{then}</div>'

        if kind == "menu":
            rows = []
            for i, item in enumerate(w["items"]):
                rid = f"{wid}-{i}"
                value = item.get("value", "")
                ti = self.at(item.get("at"), scene, t0 + 0.6 + 0.12 * i)
                if isinstance(value, (int, float)):
                    self.tl.append(f'(function(){{var o={{v:0}},el=document.getElementById("{rid}-v");'
                                   f'tl.fromTo(o,{{v:0}},{{v:{value},duration:{float(item.get("dur", 0.8))},ease:"power2.out",immediateRender:false,'
                                   f'onUpdate:function(){{el.textContent=Math.round(o.v).toLocaleString("vi-VN");}}}},{num(ti)});}})();')
                    shown = "0"
                    self.cue(ti, "tick")
                else:
                    shown = esc(value)
                rows.append(f'<div class="mr"><span class="mr-i">{self.icon(item.get("icon", "chart-column"))}</span>'
                            f'<span class="mr-l">{esc(item["label"])}</span><span class="mr-v" id="{rid}-v">{shown}</span></div>')
            head = (f'<div class="menu-h">{esc(w.get("title", "Menu"))}' + (f'<span>{esc(w["action"])}</span>' if w.get("action") else "") + "</div>")
            self.pop_in(f"#{wid}", t0 + 0.08, "up")
            return f'<div class="w-menu" id="{wid}">{head}{"".join(rows)}</div>'

        if kind == "grid":
            cols = int(w.get("cols", 4))
            thumbs = list(w.get("thumbs", []))
            if w.get("thumbs_from"):
                thumbs = self.thumbs(w["thumbs_from"], scene["id"], int(w.get("count", cols * 3)))
            cells = []
            for i, path in enumerate(thumbs):
                rel = self.brand_file(path, "thumbs") if not str(path).startswith("assets/") else path
                cells.append(f'<div class="cell" id="{wid}-{i}"><img src="{rel}" alt=""><span class="cell-on" id="{wid}-{i}-o"></span>'
                             f'<span class="cell-n" id="{wid}-{i}-n"></span></div>')
                self.pop_in(f"#{wid}-{i}", t0 + 0.05 + 0.025 * i, "zoom")
            picks = w.get("picks", [])
            times = self.spread(picks, scene)
            for order, (pick, tp) in enumerate(zip(picks, times), start=1):
                cell = int(pick["cell"])
                cells[cell] = cells[cell].replace(f'id="{wid}-{cell}-n"></span>', f'id="{wid}-{cell}-n">{order}</span>')
                self.tween(f"#{wid}-{cell}-o", {"opacity": 0}, {"opacity": 1, "duration": 0.15}, tp)
                self.tween(f"#{wid}-{cell}-n", {"opacity": 0, "scale": 0.4}, {"opacity": 1, "scale": 1, "duration": 0.25, "ease": "back.out(2.4)"}, tp)
                self.cue(tp, "tick")
            foot = ""
            if w.get("footer"):
                f = w["footer"]
                counts = "".join(f'tl.set("#{wid}-fc", {{textContent: {json.dumps(f.get("label", "{n} video").replace("{n}", str(k)))}}}, {num(tp)});'
                                 for k, tp in enumerate(times, start=1))
                self.tl.append(counts)
                foot = (f'<div class="grid-foot" id="{wid}-f"><span class="grid-n" id="{wid}-fc">{esc(f.get("label", "{n} video").replace("{n}", "0"))}</span>'
                        f'<span class="grid-sub">{esc(f.get("sub", ""))}</span><span class="grid-btn" id="{wid}-b">{self.icon("send", "ic")}{esc(f.get("button", "Gửi"))}</span></div>')
                if f.get("button_at") is not None:
                    tb = self.at(f["button_at"], scene)
                    self.tween(f"#{wid}-b", None, {"backgroundColor": self.brand["warm_strong"], "scale": 1.08, "duration": 0.2, "ease": "power2.out"}, tb)
                    self.cue(tb, "click-btn")
            return f'<div class="w-grid" style="--cols:{cols}">{"".join(cells)}</div>{foot}'

        if kind == "image":
            rel = self.brand_file(w["src"], "stills")
            ti = self.at(w.get("at"), scene, t0 + 0.1)
            self.pop_in(f"#{wid}", ti, "zoom")
            return f'<div class="w-image" id="{wid}"><div class="frame"><img src="{rel}" alt=""></div></div>'

        if kind == "quote":
            ti = self.at(w.get("at"), scene, t0 + 0.15)
            self.pop_in(f"#{wid}", ti, "zoom")
            return f'<div class="w-quote" id="{wid}">“{esc(w["text"])}”' + (f'<span class="who">{esc(w["who"])}</span>' if w.get("who") else "") + "</div>"

        if kind == "custom":
            return f'<div id="{wid}">{self.custom(w, scene, wid)}</div>'

        die(f"cảnh {scene['id']}: widget '{kind}' không có. Có: list, steps, bars, chat, counter, hub, cross, menu, grid, image, quote, custom")
        return ""

    def custom(self, spec: dict, scene: dict, root_id: str) -> str:
        fragment = (self.root / spec["html"]).read_text(encoding="utf-8")
        anchors = {k: self.at(v, scene) for k, v in (spec.get("anchors") or {}).items()}
        if spec.get("js"):
            code = (self.root / spec["js"]).read_text(encoding="utf-8")
            # Hàm tuỳ biến nhận tl, mốc đầu cảnh, các mốc đã đổi ra giây, và id gốc.
            self.tl.append(f"(function(tl, T0, A, ROOT){{\n{code}\n}})(tl, {num(scene['_start'])}, {json.dumps(anchors)}, {json.dumps(root_id)});")
        # SFX của đồ hoạ tuỳ biến: [{"at": "~cụm từ" | "ten_moc" | "+0.4", "sfx": "pop"}]
        for cue in spec.get("sfx", []):
            at = cue["at"]
            self.cue(anchors[at] if at in anchors else self.at(at, scene), cue["sfx"])
        return fragment

    def thumbs(self, spec: dict, sid: str, count: int) -> list[str]:
        inv = load_inventory(self.root)
        clip = inv["clips"].get(spec["clip"]) or die(f"thumbs_from: không có clip {spec['clip']}")
        start, end = float(spec.get("from", 0)), float(spec.get("to", clip["duration"]))
        out_dir = self.assets / "thumbs"
        out_dir.mkdir(parents=True, exist_ok=True)
        paths = []
        for i in range(count):
            t = start + (end - start) * (i + 0.5) / count
            out = out_dir / f"{sid}_{i:02d}.jpg"
            run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", str(self.root / clip["file"]), "-frames:v", "1",
                 "-vf", "scale=260:376:force_original_aspect_ratio=increase,crop=260:376", "-q:v", "4", str(out)])
            paths.append(f"assets/thumbs/{out.name}")
        return paths

    # ------------------------------------------------------------ âm thanh

    def music(self, total: float) -> None:
        cfg = self.board.get("music")
        if not cfg:
            return
        src = self.root / cfg["src"]
        if not src.exists():
            die(f"không có file nhạc {cfg['src']}")
        out = self.root / "media" / "music.m4a"
        fade = float(cfg.get("fade_out", 1.5))
        run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-stream_loop", "-1", "-ss", f"{float(cfg.get('offset', 0)):.3f}",
             "-i", str(src), "-t", f"{total:.3f}", "-af", f"afade=t=in:d=0.4,afade=t=out:st={max(0, total - fade):.3f}:d={fade:.3f}",
             "-vn", "-ac", "2", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", str(out)])
        full, duck = float(cfg.get("volume", 0.5)), float(cfg.get("duck", 0.13))
        islands: list[list[float]] = []
        for word in self.words:
            if islands and word["start"] - islands[-1][1] < 0.7:
                islands[-1][1] = word["end"]
            else:
                islands.append([word["start"], word["end"]])
        points = [{"t": 0, "v": duck if islands and islands[0][0] < 0.3 else full}]
        for a, b in islands:
            down, up = max(0.0, a - 0.2), b + 0.15
            if down > points[-1]["t"] + 0.01:
                points.append({"t": round(down, 3), "v": points[-1]["v"]})
            points.append({"t": round(max(down, a - 0.02), 3), "v": duck})
            points.append({"t": round(up, 3), "v": duck})
            points.append({"t": round(up + 0.35, 3), "v": full})
        clean = []
        for p in points:
            if p["t"] <= total and (not clean or p["t"] > clean[-1]["t"]):
                clean.append(p)
        lane = json.dumps({"version": 1, "lanes": [{"target": "volume", "points": clean}]})
        self.media.append(f"<audio id=\"music\" src=\"media/music.m4a\" data-start=\"0\" data-duration=\"{num(total)}\" data-track-index=\"20\" "
                          f"data-volume=\"1\" data-automation='{lane}'></audio>")

    def place_sfx(self) -> list[dict]:
        placed: list[dict] = []
        sfx_dir = self.assets / "sfx"
        last = -9.0
        lanes = [0.0, 0.0, 0.0]  # mỗi tiếng vào track rảnh đầu tiên (21, 22, 23) để không đè nhau trên một track
        for t, name in sorted(self.sfx):
            if t - last < 0.28:
                continue
            last = t
            lane = next((i for i, busy in enumerate(lanes) if busy <= t), None)
            if lane is None:
                continue
            lanes[lane] = t + SFX_LEN[name]
            src = SKILL / "assets" / "sfx" / f"{name}.ogg"
            if not src.exists():
                die(f"thiếu SFX {name}")
            sfx_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, sfx_dir / src.name)
            sid = f"sfx{len(placed):03d}"
            self.media.append(f'<audio id="{sid}" src="assets/sfx/{src.name}" data-start="{num(max(0, t))}" data-duration="{SFX_LEN[name]}" '
                              f'data-track-index="{21 + lane}" data-volume="{SFX_VOLUME[name] * float(self.board.get("sfx_gain", 1.0)):.3f}"></audio>')
            placed.append({"t": round(t, 3), "sfx": name})
        return placed

    # ------------------------------------------------------------ ráp

    def build(self) -> Path:
        for sub in ("fonts", "brand", "sfx"):
            (self.assets / sub).mkdir(parents=True, exist_ok=True)
        cut = self.root / "media" / "cut.mp4"
        if not cut.exists():
            die("chưa có media/cut.mp4: chạy lệnh cut trước")
        scenes = self.prepare()
        total = scenes[-1]["_end"]
        cut_len = self.cut_map["duration"]
        css = self.css()
        gsap_src = self.gsap()
        prev = None
        sections = []
        for i, scene in enumerate(scenes):
            scene["_prev_view"] = prev
            view = scene.get("view", "source")
            z = 10 + i
            if view == "source":
                sections.append(self.scene_source(scene, z))
            elif view == "broll":
                sections.append(self.scene_broll(scene, z))
            elif view == "card":
                sections.append(self.scene_card(scene, z))
            elif view == "end":
                sections.append(self.scene_end(scene, z))
            else:
                die(f"cảnh {scene['id']}: view '{view}' không có. Có: source, broll, card, end")
            prev = view
            self.report.append({"id": scene["id"], "view": view, "start": scene["_start"], "end": scene["_end"],
                                "dur": round(scene["_end"] - scene["_start"], 2),
                                "words": " ".join(w["text"] for w in self.words if scene["_start"] <= w["start"] < scene["_end"])[:160]})
        # Lớp phủ toàn bài (tiêu đề hook đứng yên kiểu reel POV): chạy từ 0 tới lúc vào thẻ kết, nằm trên mọi cảnh.
        if self.board.get("global_overlays"):
            until = next((s["_start"] for s in scenes if s.get("view") == "end" or s.get("global") is False), total)
            g = {"id": "global", "view": "source", "_start": 0.0, "_end": until, "overlays": self.board["global_overlays"]}
            sections.append(self.overlay_section(g, 55, ""))
        # Phụ đề: bỏ ở cảnh tắt phụ đề và cảnh kết.
        caps = []
        hidden = [(s["_start"], s["_end"]) for s in scenes if s.get("captions") is False or s.get("view") == "end"]
        if self.board.get("captions", True):
            for cap in read_json(self.root / "work" / "captions.json", []):
                if any(a - 0.05 <= cap["start"] < b for a, b in hidden):
                    continue
                start, end = cap["start"], min(cap["end"], total)
                for a, b in hidden:
                    if start < a < end:
                        end = a
                if end - start < 0.15:
                    continue
                y = next((s.get("cap_y") for s in scenes if s["_start"] <= start < s["_end"] and s.get("cap_y")), None)
                style = f' style="--cap-y:{int(y)}px"' if y else ""
                caps.append(f'<div class="clip cap" id="{cap["id"]}-w" data-start="{num(start)}" data-duration="{num(end - start)}" data-track-index="30"{style}>'
                            f'<span class="cap-t" id="{cap["id"]}">{esc(cap["text"])}</span></div>')
                self.tween(f"#{cap['id']}", {"scale": 0.94, "opacity": 0.6}, {"scale": 1, "opacity": 1, "duration": 0.1, "ease": "power2.out"}, start)
        self.music(total)
        sfx = self.place_sfx()
        watermark = self.brand.get("watermark")
        wm = (f'<div class="clip wm" id="watermark" data-start="0" data-duration="{num(total)}" data-track-index="31">{esc(watermark)}</div>' if watermark else "")
        title = html.escape(self.project["name"])
        doc = f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<title>{title}</title>
<script src="{gsap_src}"></script>
<link rel="stylesheet" href="assets/blocks.css" />
<style>
{css}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{num(total)}">
<div class="arw" id="arw" style="z-index:1"><div class="arw-in" id="arw-in" data-layout-allow-overflow><video id="aroll" class="clip" src="media/cut.mp4" data-start="0" data-duration="{num(cut_len)}" data-track-index="0" data-has-audio="true" playsinline></video></div><div class="dim" id="dim"></div><div class="vignette"></div></div>
{chr(10).join(self.parts)}
{chr(10).join(sections)}
{chr(10).join(caps)}
{wm}
{chr(10).join(self.media)}
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(self.tl)}
window.__timelines["main"] = tl;
</script>
</body>
</html>
"""
        out = self.root / "index.html"
        out.write_text(doc, encoding="utf-8")
        write_json(self.root / "work" / "compose_report.json", {"duration": total, "cut_duration": cut_len, "fps": FPS,
                                                                "scenes": self.report, "sfx": sfx, "captions": len(caps)})
        return out


def main() -> None:
    parser = argparse.ArgumentParser(description="storyboard.json → index.html (HyperFrames)")
    parser.add_argument("--project", required=True)
    args = parser.parse_args()
    root, project = load_project(args.project)
    composer = Composer(root, project, load_settings())
    out = composer.build()
    report = read_json(root / "work" / "compose_report.json")
    views: dict[str, float] = {}
    for scene in report["scenes"]:
        views[scene["view"]] = views.get(scene["view"], 0) + scene["dur"]
    share = ", ".join(f"{k} {v / report['duration'] * 100:.0f}%" for k, v in sorted(views.items()))
    print(f"{out} · {report['duration']:.2f}s · {len(report['scenes'])} cảnh ({share}) · {report['captions']} phụ đề · {len(report['sfx'])} SFX")
    longest = max(report["scenes"], key=lambda s: s["dur"])
    if longest["dur"] > 9:
        print(f"CẢNH BÁO: cảnh {longest['id']} dài {longest['dur']}s; video mẫu không để một hình đứng quá ~8s.")


if __name__ == "__main__":
    main()
