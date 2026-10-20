# -*- coding: utf-8 -*-
"""Lời đọc của video, chia theo câu ("beat"), và dòng thời gian suy ra từ đó.

Đây là NGUỒN DUY NHẤT cho lời đọc. Mỗi câu là một nhịp: phụ đề, giọng đọc và mọi chuyển động đều bám vào nó.
- Chưa có giọng: mỗi câu được cấp thời gian theo tốc độ đọc tự nhiên (WPS).
- Đã có giọng (`python vo.py` ghi audio/manifest.json): câu dài ra nếu giọng cần, không bao giờ ngắn hơn đoạn quay đã cắt cho nó.
`at(scene, beat, "từ khoá")` trả về lúc từ đó được nói, để hình xuất hiện đúng chữ.
"""
import json
import math
import re
from pathlib import Path

TITLE = "Tên video"
WPS = 2.9          # số "từ nói" mỗi giây, khoảng 175 từ/phút
PAD = 0.3          # khoảng thở cuối mỗi câu
CHAPTER = 2.6      # thẻ chương không lời
TAIL = 5.0

# ch: số chương (0 = mở đầu). kind "chapter" là thẻ chương; "tail" là khung kết không lời.
# Mọi cảnh khác có file scenes/<id>.py (+ .css) dựng riêng, làm từng cảnh một.
STORY = [
 dict(id="h", kind="hook", ch=0, beats=[
  "Một câu lệnh bằng tiếng Việt.",
  "Một AI agent làm xong cả quy trình của tuần."]),
 dict(id="c1", kind="chapter", ch=1, title="Tên chương một"),
 dict(id="e2", kind="tail", ch=9, dur=TAIL),
]


def spoken_words(text: str) -> float:
    n = 0.0
    for tok in re.findall(r"\S+", text):
        if re.search(r"\d", tok):
            n += max(2.0, math.ceil(len(re.sub(r"\D", "", tok)) / 2.0))   # số đọc dài hơn một từ
        else:
            n += 1
    return n


def beat_dur(text: str, floor: float = 2.0) -> float:
    return round(max(floor, spoken_words(text) / WPS + PAD), 2)


def _voice():
    p = Path(__file__).resolve().parent / "audio" / "manifest.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def build():
    """-> danh sách cảnh có start/dur tuyệt đối và start/dur từng câu."""
    t, out, vo = 0.0, [], _voice()
    for sc in STORY:
        s = dict(sc)
        s["start"] = round(t, 3)
        if sc["kind"] == "chapter":
            s["dur"], s["bt"] = CHAPTER, []
        elif sc["kind"] == "tail":
            s["dur"], s["bt"] = sc["dur"], []
        else:
            bt, c = [], t
            for i, text in enumerate(sc["beats"]):
                d = beat_dur(text)
                m = vo.get(f"{sc['id']}-{i}")
                v = m["duration"] if m and m.get("text") == text else None
                if v:
                    d = max(d, round(v + PAD, 2))
                bt.append(dict(text=text, start=round(c, 3), dur=d, voice=v, file=m["file"] if v else None))
                c += d
            s["bt"], s["dur"] = bt, round(c - t, 3)
        t += s["dur"]
        out.append(s)
    return out, round(t, 3)


def at(scene, i, keyword, lead=0.0):
    """Lúc `keyword` được nói trong câu i (theo vị trí ký tự). Từ khoá ở cuối câu thì cho lead âm (-0.3)."""
    b = scene["bt"][i]
    k = b["text"].lower().find(keyword.lower())
    if k < 0:
        raise KeyError(f"{scene['id']}[{i}]: '{keyword}' không có trong '{b['text']}'")
    frac = k / max(1, len(b["text"]))
    span = (b["voice"] + 0.05) if b.get("voice") else (b["dur"] - PAD)
    return round(b["start"] + frac * span + lead, 3)


if __name__ == "__main__":
    sc, total = build()
    words = sum(len(b["text"].split()) for s in sc for b in s["bt"])
    print("tổng", total, "giây =", round(total / 60, 2), "phút |", words, "từ |", len(sc), "cảnh")
    for s in sc:
        print(f"{s['id']:4} {s['kind']:9} {s['start']:7.1f} +{s['dur']:5.1f}", [round(b['dur'], 1) for b in s["bt"]])
