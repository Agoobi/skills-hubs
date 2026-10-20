# -*- coding: utf-8 -*-
"""Thu giọng TỪNG CÂU trong story.py bằng giọng của kênh (VieNeu, kể cả giọng clone), qua synthesize() của skill.

  VIENEU_API_KEY=... python vo.py --channel aiagentvn          # thu các câu mới hoặc đã đổi lời
  python vo.py --channel aiagentvn h-0 g1-2                     # chỉ thu vài câu

Cache theo nội dung câu trong audio/manifest.json: sửa một câu thì chỉ câu đó bị tính phí lại.
Giọng clone chỉ dùng được với đúng key của tài khoản đã clone; key khác báo "Cloned voice ... was not found".
Không in key ra màn hình.
"""
import argparse
import hashlib
import importlib.util
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL = next(p for p in ROOT.parents if (p / "scripts" / "video.py").exists())
sys.path.insert(0, str(ROOT))
from story import STORY  # noqa: E402

spec = importlib.util.spec_from_file_location("video_skill", SKILL / "scripts" / "video.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)

ap = argparse.ArgumentParser()
ap.add_argument("--channel", required=True)
ap.add_argument("--workers", type=int, default=3)
ap.add_argument("only", nargs="*", help="chỉ thu các câu này (id-cảnh-số-câu, ví dụ h-0)")
args = ap.parse_args()

settings = V.load_settings()
_, cfg = V.channel(settings, args.channel)
VOICE = cfg["voice"]
OUT = ROOT / "audio"
OUT.mkdir(exist_ok=True)
MAN = OUT / "manifest.json"
man = json.loads(MAN.read_text(encoding="utf-8")) if MAN.exists() else {}

jobs = []
for s in STORY:
    for i, t in enumerate(s.get("beats", [])):
        h = hashlib.sha256(json.dumps([t, VOICE], ensure_ascii=False).encode()).hexdigest()[:16]
        k = f"{s['id']}-{i}"
        if man.get(k, {}).get("hash") == h and (OUT / man[k]["file"]).exists():
            continue
        jobs.append((k, t, h))
if args.only:
    jobs = [j for j in jobs if j[0] in args.only]


def run(j):
    k, t, h = j
    r = V.synthesize(settings, cfg, t, OUT / k, voice=VOICE)
    return k, dict(file=Path(r["file"]).name, duration=r["duration"], hash=h, text=t)


print("cần thu:", len(jobs), "câu,", sum(len(j[1]) for j in jobs), "ký tự", flush=True)
with ThreadPoolExecutor(max_workers=args.workers) as ex:
    for k, e in ex.map(run, jobs):
        man[k] = e
        MAN.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
        print(k, e["duration"], flush=True)
print("xong,", len(man), "câu trong manifest")
