"""Bản lồng giọng VieNeu: mỗi nhịp một câu đọc, footage tắt tiếng cắt đúng độ dài câu, ghép thành source/pov-vo.mp4.

work/vo_plan.json: {"source": "...mp4", "intro": "...mp4", "voice": "Đăng Quân", "speed": 1.1,
                    "beats": [{"id", "clip": "src"|"intro", "from": giây, "text"}]}
Câu đã tạo (audio/vo/<id>.wav) không tạo lại, để khỏi tốn token.
Dùng: python -I scripts/vo_build.py <dự án>
"""
import json
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SKILL = Path(__file__).resolve().parent.parent
root = Path(sys.argv[1]).resolve()
plan = json.loads((root / "work" / "vo_plan.json").read_text(encoding="utf-8"))
voice, speed = plan.get("voice", "Đăng Quân"), str(plan.get("speed", 1.1))
gap = float(plan.get("gap", 0.12))
seg_dir = root / "work" / "vo_segments"
seg_dir.mkdir(parents=True, exist_ok=True)


def run(cmd: list[str]) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"lỗi: {' '.join(cmd[:6])}…\n{r.stderr[-800:]}")
    return r.stdout


def dur(p: Path) -> float:
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]).strip())


vids, auds, report = [], [], []
for b in plan["beats"]:
    wav = root / "audio" / "vo" / f"{b['id']}.wav"
    if not wav.exists():
        print(run([sys.executable, "-I", str(SKILL / "scripts" / "footage.py"), "voice", "tts", "--project", str(root),
                   "--voice", voice, "--speed", speed, "--text", b["text"], "--out", f"audio/vo/{b['id']}.wav"]).strip())
    d = dur(wav) + gap
    src = (root / plan["source"]) if b["clip"] == "src" else (root / plan["intro"])
    have = dur(src) - float(b["from"])
    # Footage ngắn hơn câu đọc thì chạy chậm lại (tối đa 1,6 lần), không lặp hình.
    slow = max(1.0, min(1.6, d / max(have, 0.5)))
    out = seg_dir / f"{b['id']}.mp4"
    vf = (f"setpts={slow:.3f}*PTS,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p")
    run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{float(b['from']):.3f}", "-i", str(src), "-i", str(wav),
         "-filter_complex", f"[0:v]{vf}[v];[1:a]aresample=48000,aformat=channel_layouts=stereo,apad[a]",
         "-map", "[v]", "-map", "[a]", "-t", f"{d:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(out)])
    vids.append(out)
    report.append(f"{b['id']}: {d:.2f}s (chậm {slow:.2f}x) {b['text'][:60]}")
listing = seg_dir / "list.txt"
listing.write_text("".join(f"file '{v.as_posix()}'\n" for v in vids), encoding="utf-8")
final = root / "source" / "pov-vo.mp4"
final.parent.mkdir(exist_ok=True)
run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(final)])
print("\n".join(report))
print(f"{final} · {dur(final):.2f}s")
