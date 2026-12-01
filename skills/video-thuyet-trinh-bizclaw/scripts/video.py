"""Gọi skill dựng `dung-video-tho-nhan-vat-dan` với cấu hình của skill này (giọng VieNeu, nhân vật vest, màu, nhạc).

    python -I scripts/video.py init <ten-video> --raw tmp/<ten-video>/rec/raw.mp4
    python -I scripts/video.py analyze <ten-video>
    python -I scripts/video.py frame <ten-video> <giây>
    python -I scripts/video.py tts <ten-video> --dry      # xem số ký tự sẽ tính phí
    python -I scripts/video.py tts <ten-video>
    python -I scripts/video.py cut <ten-video>
    python -I scripts/video.py dir <ten-video>           # in thư mục dự án dựng (để build / check / render)

Dự án dựng nằm trong tmp/ của skill dựng. Key VieNeu lấy từ VIENEU_API_KEY hoặc settings.json, không in ra.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SKILL_DIR, engine_dir, load_settings, vieneu_key  # noqa: E402


def die(msg: str) -> None:
    print(msg, file=sys.stderr)
    sys.exit(1)


def main() -> None:
    if len(sys.argv) < 3:
        die(__doc__)
    cmd, name, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
    eng = engine_dir() or die("Không thấy skill dung-video-tho-nhan-vat-dan. Chạy check_env.py.")
    settings = load_settings()
    project = eng / "tmp" / name
    if cmd == "dir":
        print(project)
        return
    env = dict(os.environ)
    args = [sys.executable, "-I", str(eng / "scripts" / "raw.py"), cmd, name, *rest]
    if cmd == "init":
        args = [sys.executable, "-I", str(eng / "scripts" / "raw.py"), "init", name, *rest, "--format", "16:9"]
    if cmd == "tts":
        key, _ = vieneu_key(settings)
        if not key:
            die("Thiếu key VieNeu (VIENEU_API_KEY hoặc settings.json > vieneu.api_key).")
        env["VIENEU_API_KEY"] = key
        args += ["--voice", settings["voice"]]
    if cmd == "transcribe":
        args[1:2] = []  # transcribe chạy bằng python thường (cần faster-whisper)
    code = subprocess.run(args, env=env).returncode
    if code:
        sys.exit(code)
    if cmd == "init":
        apply_style(project, settings)
        npm = shutil.which("npm") or die("Cần npm để cài HyperFrames cho dự án dựng.")
        subprocess.run([npm, "i", "--silent"], cwd=project, check=True)


def apply_style(project: Path, settings: dict) -> None:
    """Nhân vật vest, màu kênh, nhạc nền: ghi vào project.json / plan.json của dự án dựng vừa tạo."""
    pj = json.loads((project / "project.json").read_text(encoding="utf-8"))
    pj["presenter"] = settings["presenter"]
    pj["theme"] = settings["theme"]
    (project / "project.json").write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")
    plan_path = project / "plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan["labels"] = {"pause": "Tạm dừng", "fast": "Tua nhanh", "sample": "Dữ liệu ví dụ"}
    music = settings.get("music", {})
    if music.get("file") and Path(music["file"]).exists():
        (project / "assets").mkdir(exist_ok=True)
        shutil.copy(music["file"], project / "assets" / "music.mp3")
        plan["music"] = {"file": "assets/music.mp3", "volume": music.get("volume", 0.06)}
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"project": str(project), "presenter": pj["presenter"].get("outfit", "peeps"),
                      "music": bool(plan.get("music"))}, ensure_ascii=False))


if __name__ == "__main__":
    main()
