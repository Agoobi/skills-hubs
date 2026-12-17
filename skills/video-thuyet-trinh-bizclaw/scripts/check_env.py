"""Kiểm tra mọi thứ skill cần trước khi làm video: key GitHub kéo được source BizClaw, key VieNeu đọc được giọng,
công cụ trên máy, và skill dựng `dung-video-tho-nhan-vat-dan`.

    python -I scripts/check_env.py              # chỉ gọi API miễn phí
    python -I scripts/check_env.py --probe-tts  # đọc thử một câu ngắn để chắc gói VieNeu còn hạn (tốn ~50 ký tự)

In JSON: `ok`, `problems` (phải sửa trước khi làm), `warnings`. Không bao giờ in key.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SKILL_DIR, deploy_key, engine_dir, git_ssh_env, github_token, load_settings, vieneu_key  # noqa: E402

VIENEU_BASE = "https://api.vieneu.io/api/v1"


def http(url: str, *, method: str = "GET", headers: dict | None = None, body: bytes | None = None,
         timeout: int = 60) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except (urllib.error.URLError, TimeoutError) as error:
        return 0, str(error).encode()


def version(cmd: list[str]) -> str | None:
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        out = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, timeout=30)
        return (out.stdout or out.stderr).strip().splitlines()[0] if (out.stdout or out.stderr) else "?"
    except (OSError, subprocess.TimeoutExpired):
        return None


def check_github(settings: dict, report: dict) -> None:
    repo = settings.get("github_repo", "Agoobi/9bizclaw")
    key, key_source = deploy_key()
    if key:
        env, path = git_ssh_env(key)
        try:
            out = subprocess.run(["git", "ls-remote", f"git@github.com:{repo}.git", "HEAD"], env=env,
                                 capture_output=True, text=True, timeout=60)
        finally:
            path.unlink(missing_ok=True)
        if out.returncode == 0 and out.stdout.strip():
            report["github"] = {"repo": repo, "via": "deploy key", "key_from": key_source, "head": out.stdout.split()[0][:7]}
            return
        report["problems"].append(
            f"Deploy key ({key_source}) không kéo được {repo}: {out.stderr.strip()[:200]} "
            "Kiểm tra khoá đã được thêm vào repo (Settings → Deploy keys) và đúng file khoá riêng.")
        return
    token, source = github_token()
    if not token:
        report["problems"].append(
            "Thiếu key GitHub. Đặt BIZCLAW_DEPLOY_KEY (đường dẫn file deploy key chỉ đọc của repo "
            f"{repo}), hoặc GITHUB_TOKEN có quyền đọc repo, hoặc đăng nhập `gh auth login`.")
        return
    status, body = http(f"https://api.github.com/repos/{repo}",
                        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                 "User-Agent": "video-thuyet-trinh-bizclaw"})
    if status == 200:
        info = json.loads(body)
        report["github"] = {"repo": repo, "token_from": source, "default_branch": info.get("default_branch"),
                            "private": info.get("private")}
    elif status in (401, 403):
        report["problems"].append(f"Key GitHub ({source}) bị từ chối (HTTP {status}). Tạo token mới có quyền đọc {repo}.")
    elif status == 404:
        report["problems"].append(f"Key GitHub ({source}) không thấy repo {repo}: token chưa được cấp quyền repo này.")
    else:
        report["problems"].append(f"Không gọi được GitHub (HTTP {status}): {body[:120].decode('utf-8', 'replace')}")


def check_vieneu(settings: dict, report: dict, probe: bool) -> None:
    key, source = vieneu_key(settings)
    voice = str(settings.get("voice", ""))
    if not key:
        report["problems"].append(
            "Thiếu key VieNeu. Đặt biến VIENEU_API_KEY (key của tài khoản sở hữu giọng đọc), "
            "hoặc điền `vieneu.api_key` trong settings.json.")
        return
    if not voice.startswith("vieneu:"):
        report["problems"].append('settings.json > voice phải có dạng "vieneu:<voiceId>", ví dụ "vieneu:Chí Khang" hoặc "vieneu:clone_…".')
        return
    voice_id = voice.split(":", 1)[1]
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    status, body = http(f"{VIENEU_BASE}/voices", headers=headers)
    if status in (401, 403):
        report["problems"].append(f"Key VieNeu ({source}) bị từ chối khi đọc danh sách giọng (HTTP {status}): key sai hoặc đã thu hồi.")
        return
    if status != 200:
        report["problems"].append(f"Không gọi được VieNeu (HTTP {status}).")
        return
    data = json.loads(body)
    items = data if isinstance(data, list) else (data.get("data") or data.get("voices") or data.get("items") or [])
    ids = {str(v.get("id") or v.get("voiceId") or "") for v in items if isinstance(v, dict)}
    report["vieneu"] = {"key_from": source, "voice": voice_id, "voices_listed": len(ids)}
    if voice_id not in ids:
        msg = (f"Giọng \"{voice_id}\" không có trong danh sách giọng của key này. Giọng clone chỉ dùng được với key "
               "của đúng tài khoản đã clone.")
        (report["warnings"] if voice_id.startswith("clone_") else report["problems"]).append(msg)
    if not probe:
        report["warnings"].append("Chưa đọc thử. Chạy lại với --probe-tts để chắc gói VieNeu còn hạn (lỗi GRANT_INACTIVE chỉ lộ khi đọc).")
        return
    text = "Xin chào, đây là câu đọc thử để kiểm tra giọng."
    status, body = http(f"{VIENEU_BASE}/tts", method="POST", headers=headers,
                        body=json.dumps({"text": text, "voiceId": voice_id}).encode("utf-8"))
    if status not in (200, 201):
        detail = body[:300].decode("utf-8", "replace")
        hint = " Gói Developer của tài khoản VieNeu hết hạn: gia hạn rồi chạy lại." if "GRANT_INACTIVE" in detail else ""
        report["problems"].append(f"VieNeu từ chối đọc thử (HTTP {status}).{hint} Chi tiết: {detail}")
        return
    job = json.loads(body).get("jobId")
    for _ in range(60):
        time.sleep(2)
        status, body = http(f"{VIENEU_BASE}/tts/{job}", headers=headers)
        if status == 200 and json.loads(body).get("status") == "completed":
            report["vieneu"]["probe"] = "ok"
            return
        if status == 200 and json.loads(body).get("status") in ("failed", "error"):
            break
    report["problems"].append(f"VieNeu nhận yêu cầu đọc thử nhưng không trả âm thanh (job {job}).")


def check_tools(settings: dict, report: dict) -> None:
    tools = {"git": ["git", "--version"], "node": ["node", "--version"], "ffmpeg": ["ffmpeg", "-version"],
             "ffprobe": ["ffprobe", "-version"], "npx": ["npx", "--version"]}
    mode = settings.get("run", {}).get("mode", "local")
    if mode == "local":
        tools["docker"] = ["docker", "--version"]
        tools["pnpm"] = ["pnpm", "--version"]
    else:
        tools["ssh"] = ["ssh", "-V"]
    found = {}
    for name, cmd in tools.items():
        v = version(cmd)
        found[name] = v
        if v is None:
            report["problems"].append(f"Thiếu `{name}` trên máy.")
    report["tools"] = found
    node = found.get("node") or ""
    if node.startswith("v") and int(node[1:].split(".")[0]) < 22:
        report["problems"].append(f"Cần Node 22 trở lên (đang có {node}).")
    if mode == "ssh" and not settings.get("run", {}).get("ssh_host"):
        report["problems"].append('run.mode = "ssh" nhưng chưa điền run.ssh_host (ví dụ "root@1.2.3.4").')
    if not (SKILL_DIR / "scripts" / "rec" / "node_modules" / "playwright").exists():
        report["warnings"].append("Chưa cài Playwright để quay: chạy `npm i` trong scripts/rec rồi `npx playwright install chromium`.")


def check_engine(report: dict) -> None:
    eng = engine_dir()
    if eng is None:
        report["problems"].append(
            "Không thấy skill dựng `dung-video-tho-nhan-vat-dan` (bản 0.2.0 trở lên, có thân vest). Cài skill đó cạnh skill này, "
            "hoặc đặt biến DUNG_VIDEO_SKILL trỏ tới thư mục của nó.")
        return
    report["engine"] = str(eng)
    if not (eng / "scripts" / "suit.mjs").exists():
        report["problems"].append(f"Skill dựng ở {eng} là bản cũ, chưa có nhân vật vest (scripts/suit.mjs). Cập nhật lên 0.2.0.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe-tts", action="store_true", help="đọc thử một câu ngắn (tính phí VieNeu)")
    args = parser.parse_args()
    settings = load_settings()
    report: dict = {"problems": [], "warnings": []}
    if not (SKILL_DIR / "settings.json").exists():
        report["warnings"].append("Chưa có settings.json, đang dùng settings.example.json. Copy ra settings.json rồi sửa.")
    check_github(settings, report)
    check_vieneu(settings, report, args.probe_tts)
    check_tools(settings, report)
    check_engine(report)
    report["ok"] = not report["problems"]
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
