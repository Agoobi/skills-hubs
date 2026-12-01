"""Điều khiển bản demo BizClaw dùng để quay. Key GitHub và mật khẩu demo không bao giờ in ra.

    python -I scripts/bizclaw.py up       # lần đầu: kéo source bằng key GitHub, cài, seed tiệm hoa, build, chạy
    python -I scripts/bizclaw.py reset    # trước MỖI lần quay: dữ liệu về đúng bản seed
    python -I scripts/bizclaw.py tunnel   # chỉ khi run.mode = "ssh": mở cổng web về máy (chạy nền, giữ suốt lúc quay)
    python -I scripts/bizclaw.py login    # đăng nhập bằng Playwright, lưu tmp/state.json cho script quay
    python -I scripts/bizclaw.py status | stop

run.mode = "local": chạy ngay trên máy (cần docker, pnpm), source ở run.local_dir (mặc định ~/bizclaw-video, giữ đường dẫn ngắn). run.mode = "ssh": chạy trên VPS run.ssh_host (VPS cần git, node 22, docker).
run.reset_cmd (tuỳ chọn, chỉ ssh): lệnh reset riêng của một server demo có sẵn, thay cho `bizclaw.sh reset`.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SKILL_DIR, TMP, deploy_key, github_token, load_settings  # noqa: E402

SCRIPT = Path(__file__).resolve().parent / "bizclaw.sh"


def die(msg: str) -> None:
    print(msg, file=sys.stderr)
    sys.exit(1)


def bash() -> str:
    exe = shutil.which("bash")
    if not exe:
        die("Cần bash (Linux/macOS có sẵn; Windows dùng Git Bash).")
    return exe


def config() -> tuple[dict, dict]:
    s = load_settings()
    run = {"mode": "local", "local_dir": "~/bizclaw-video", "remote_dir": "~/bizclaw-video", "port": 3210, **s.get("run", {})}
    env = {"BZ_REPO": s.get("github_repo", "Agoobi/9bizclaw"), "BZ_BRANCH": s.get("branch", "main"),
           "BZ_PORT": str(run["port"]), "BZ_EMAIL": s.get("login_email", "demo@hoatuoisaigon.vn"),
           # Đường dẫn ngắn: Next.js build trên Windows lỗi khi đường dẫn file vượt 260 ký tự.
           "BZ_DIR": str(Path(run["local_dir"]).expanduser()) if run["mode"] == "local" else run["remote_dir"]}
    return run, env


def run_script(cmd: str, need_token: bool) -> None:
    run, env = config()
    if need_token:
        key, _ = deploy_key()
        token, _ = ("", "") if key else github_token()
        if key:
            env["BZ_SSH_KEY"] = key.strip()
        elif token:
            env["BZ_TOKEN"] = token
        else:
            die("Thiếu key GitHub (BIZCLAW_DEPLOY_KEY, GITHUB_TOKEN hoặc `gh auth login`). Chạy check_env.py để xem chi tiết.")
    if run["mode"] == "local":
        TMP.mkdir(exist_ok=True)
        code = subprocess.run([bash(), str(SCRIPT), cmd], env={**os.environ, **env}).returncode
    else:
        host = run.get("ssh_host") or die('Chưa điền run.ssh_host trong settings.json.')
        if cmd == "reset" and run.get("reset_cmd"):
            code = subprocess.run(["ssh", "-o", "BatchMode=yes", host, run["reset_cmd"]]).returncode
            sys.exit(code)
        # Biến (kể cả key) đi qua stdin của ssh, không nằm trên dòng lệnh của máy nào.
        head = "".join(f"export {k}={sh_quote(v)}\n" for k, v in env.items())
        body = SCRIPT.read_text(encoding="utf-8").replace(chr(13), "").replace('CMD="${1:-status}"', f'CMD={sh_quote(cmd)}')
        code = subprocess.run(["ssh", "-o", "BatchMode=yes", host, "bash -s"], input=(head + body).encode("utf-8")).returncode
    sys.exit(code)


def sh_quote(v: str) -> str:
    return "'" + v.replace("'", "'\"'\"'") + "'"


def password() -> str:
    run, env = config()
    if run["mode"] == "local":
        text = (Path(env["BZ_DIR"]) / ".env").read_text(encoding="utf-8")
    else:
        text = subprocess.run(["ssh", "-o", "BatchMode=yes", run["ssh_host"], f"cat {run['remote_dir']}/.env"],
                              capture_output=True, text=True, check=True).stdout
    for line in text.splitlines():
        if line.startswith("SEED_ADMIN_PASSWORD="):
            return line.split("=", 1)[1].strip()
    die("Không thấy SEED_ADMIN_PASSWORD trong .env của bản demo. Chạy `bizclaw.py up` trước.")
    return ""


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    run, env = config()
    if cmd in ("up",):
        run_script(cmd, need_token=True)
    elif cmd in ("reset", "start", "stop", "status"):
        run_script(cmd, need_token=False)
    elif cmd == "tunnel":
        if run["mode"] != "ssh":
            die("Chỉ cần tunnel khi run.mode = \"ssh\".")
        p = env["BZ_PORT"]
        os.execvp("ssh", ["ssh", "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes", "-N", "-L", f"{p}:127.0.0.1:{p}", run["ssh_host"]])
    elif cmd == "login":
        rec = SKILL_DIR / "scripts" / "rec"
        env2 = {**os.environ, "REC_BASE": f"http://127.0.0.1:{env['BZ_PORT']}", "REC_EMAIL": env["BZ_EMAIL"],
                "REC_PASSWORD": password(), "REC_STATE": str(TMP / "state.json")}
        sys.exit(subprocess.run(["node", str(rec / "login.mjs")], env=env2, cwd=rec).returncode)
    else:
        die(__doc__)


if __name__ == "__main__":
    main()
