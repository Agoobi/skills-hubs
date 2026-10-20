"""Phụ đề cho bản lồng giọng: lấy đúng chữ trong vo_plan.json (không dùng chữ whisper nghe),
chia mỗi câu thành cụm 2–5 chữ, mốc chia theo tỷ lệ số ký tự trong thời lượng câu đọc.
Emoji: vo_plan.json > beats[].emoji = {"cụm chữ": "🔥"} gắn vào cuối cụm chứa cụm chữ đó.
Dùng: python -I scripts/vo_captions.py <dự án>
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
root = Path(sys.argv[1]).resolve()
plan = json.loads((root / "work" / "vo_plan.json").read_text(encoding="utf-8"))
gap = float(plan.get("gap", 0.12))


def dur(p: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout.strip())


def chunks(text: str) -> list[str]:
    out = []
    for clause in re.split(r"(?<=[,.:!?])\s+", text.strip()):
        words = clause.split()
        while len(words) > 5:
            take = 4 if len(words) != 6 else 3
            out.append(" ".join(words[:take]))
            words = words[take:]
        if words:
            out.append(" ".join(words))
    return [c.rstrip(",.:") if not c.endswith(("!", "?")) else c for c in out]


caps, t, n = [], 0.0, 0
for b in plan["beats"]:
    speech = dur(root / "audio" / "vo" / f"{b['id']}.wav")
    lead = float(b.get("lead", 0.05))
    parts = chunks(b.get("caption", b["text"]))
    total = sum(len(p) for p in parts)
    s = t + lead
    for p in parts:
        d = (speech - lead - 0.1) * len(p) / total
        text = p
        for key, emo in (b.get("emoji") or {}).items():
            if key.lower() in p.lower():
                text = p + " " + emo
        caps.append({"id": f"cap{n:03d}", "start": round(s, 3), "end": round(s + d, 3), "text": text, "words": []})
        s += d
        n += 1
    t += speech + gap
(root / "work" / "captions.json").write_text(json.dumps(caps, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"{len(caps)} cụm · hết lời {t:.2f}s")
for c in caps:
    print(f"{c['start']:6.2f} {c['text']}")
