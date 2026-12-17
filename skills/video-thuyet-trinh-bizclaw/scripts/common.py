"""Phần dùng chung: đường dẫn skill, settings, lấy key (không bao giờ in ra), tìm skill dựng."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
TMP = SKILL_DIR / "tmp"
ENGINE_NAME = "dung-video-tho-nhan-vat-dan"


def load_settings() -> dict:
    path = SKILL_DIR / "settings.json"
    if not path.exists():
        path = SKILL_DIR / "settings.example.json"
    return json.loads(path.read_text(encoding="utf-8"))


def deploy_key() -> tuple[str, str]:
    """(nội dung khoá riêng, nguồn). BIZCLAW_DEPLOY_KEY là đường dẫn tới file khoá, hoặc chính nội dung khoá."""
    raw = os.environ.get("BIZCLAW_DEPLOY_KEY", "").strip()
    if not raw:
        default = Path.home() / ".ssh" / "bizclaw_video_deploy"
        if default.exists():
            return default.read_text(encoding="utf-8"), str(default)
        return "", ""
    if raw.startswith("-----BEGIN"):
        return raw.replace("\\n", "\n").strip() + "\n", "BIZCLAW_DEPLOY_KEY"
    path = Path(raw).expanduser()
    if path.exists():
        return path.read_text(encoding="utf-8"), f"BIZCLAW_DEPLOY_KEY ({path})"
    return "", ""


def git_ssh_env(key: str) -> tuple[dict, Path]:
    """Ghi khoá ra file tạm quyền 600, trả biến môi trường cho git. Gọi xong nhớ xoá file."""
    TMP.mkdir(exist_ok=True)
    path = TMP / ".deploy-key"
    path.write_text(key.replace("\r\n", "\n"), encoding="utf-8", newline="\n")  # CRLF làm ssh báo "error in libcrypto"
    os.chmod(path, 0o600)
    cmd = f'ssh -i "{path.as_posix()}" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o BatchMode=yes'
    return {**os.environ, "GIT_SSH_COMMAND": cmd}, path


def github_token() -> tuple[str, str]:
    """(token, nguồn). Ưu tiên GITHUB_TOKEN, rồi GH_TOKEN, rồi `gh auth token`."""
    for name in ("GITHUB_TOKEN", "GH_TOKEN"):
        if os.environ.get(name, "").strip():
            return os.environ[name].strip(), name
    gh = shutil.which("gh")
    if gh:
        try:
            out = subprocess.run([gh, "auth", "token"], capture_output=True, text=True, timeout=20)
            if out.returncode == 0 and out.stdout.strip():
                return out.stdout.strip(), "gh auth token"
        except (OSError, subprocess.TimeoutExpired):
            pass
    return "", ""


def vieneu_key(settings: dict) -> tuple[str, str]:
    if os.environ.get("VIENEU_API_KEY", "").strip():
        return os.environ["VIENEU_API_KEY"].strip(), "VIENEU_API_KEY"
    key = str(settings.get("vieneu", {}).get("api_key", "")).strip()
    if key and "DAN_" not in key:
        return key, "settings.json"
    return "", ""


def engine_dir() -> Path | None:
    """Thư mục skill dựng `dung-video-tho-nhan-vat-dan`."""
    cands = []
    if os.environ.get("DUNG_VIDEO_SKILL"):
        cands.append(Path(os.environ["DUNG_VIDEO_SKILL"]))
    cands += [SKILL_DIR.parent / ENGINE_NAME, Path.home() / ".claude" / "skills" / ENGINE_NAME,
              Path.home() / ".hermes" / "skills" / ENGINE_NAME]
    for c in cands:
        if (c / "scripts" / "raw.py").exists():
            return c.resolve()
    return None
