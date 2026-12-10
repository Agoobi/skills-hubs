"""Muse AI Gateway HTTP client for OmniReel 9:16 assets.

Environment variables (required — never hardcode keys in scripts or commits):
  MUSE_API_BASE  Base URL, e.g. http://localhost:8080/v1
  MUSE_API_KEY   Bearer token, e.g. mk_live_...
"""
import base64
import json
import mimetypes
import os
import pathlib
import subprocess
import time
import urllib.error
import urllib.request


def get_config():
    base = os.environ.get("MUSE_API_BASE", "http://localhost:8080/v1").rstrip("/")
    key = os.environ.get("MUSE_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Missing MUSE_API_KEY environment variable. Set MUSE_API_KEY before calling Muse API.")
    return base, key


def api_request(method, path, body=None, idempotency_key=None, timeout=180):
    base, key = get_config()
    url = f"{base}{path}"
    headers = {"Authorization": f"Bearer {key}"}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    req = urllib.request.Request(url, data=data, headers=headers, method=method)

    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                if "application/json" in ctype:
                    return resp.status, json.loads(raw.decode("utf-8")), dict(resp.headers)
                return resp.status, raw, dict(resp.headers)
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            if e.code in (429, 502, 503, 504):
                retry_after = float(e.headers.get("Retry-After") or (5 * (attempt + 1)))
                wait_s = min(max(retry_after, 3.0), 45.0)
                print(f"  [retry {attempt + 1}] HTTP {e.code} on {path} -> waiting {wait_s:.1f}s", flush=True)
                time.sleep(wait_s)
                continue
            raise RuntimeError(f"HTTP {e.code} on {method} {path}: {err_body[:400]}") from e
        except Exception as e:
            if attempt < 5:
                wait_s = 4.0 * (attempt + 1)
                print(f"  [retry {attempt + 1}] {type(e).__name__} on {path}: {e} -> waiting {wait_s:.1f}s", flush=True)
                time.sleep(wait_s)
                continue
            raise
    raise RuntimeError(f"Exhausted retries for {method} {path}")


def check_health():
    base, _ = get_config()
    root = base[:-3] if base.endswith("/v1") else base
    with urllib.request.urlopen(f"{root}/health/ready", timeout=15) as r:
        ready = json.loads(r.read().decode("utf-8"))
    _, usage, _ = api_request("GET", "/usage", timeout=15)
    return ready, usage


def poll_job(job_id, label="", max_wait=600):
    t0 = time.time()
    while time.time() - t0 < max_wait:
        _, job, headers = api_request("GET", f"/jobs/{job_id}", timeout=60)
        st = job.get("status")
        prog = job.get("progress", 0)
        if st == "succeeded":
            return job
        if st in ("failed", "canceled"):
            raise RuntimeError(f"Job {job_id} ({label}) {st}: {job.get('error')}")
        retry_after = float(headers.get("Retry-After") or 5)
        wait_s = min(max(retry_after, 4.0), 10.0)
        print(f"  [{label}] {job_id} status={st} progress={prog}%", flush=True)
        time.sleep(wait_s)
    raise RuntimeError(f"Timeout waiting for job {job_id} ({label})")


def download_file(file_id, dst_path, convert_to_png=False):
    dst = pathlib.Path(dst_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    _, raw, headers = api_request("GET", f"/files/{file_id}/content", timeout=180)
    ctype = headers.get("Content-Type", "")
    if convert_to_png and "png" not in ctype:
        tmp = dst.with_suffix(".raw_dl")
        tmp.write_bytes(raw)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), str(dst)], check=True)
        tmp.unlink(missing_ok=True)
    else:
        dst.write_bytes(raw)
    return dst.stat().st_size, ctype


def generate_image(prompt, dst_png, reference_image=None, aspect_ratio="9:16", label=""):
    body = {"prompt": prompt, "aspect_ratio": aspect_ratio}
    if reference_image:
        body["reference_image"] = reference_image
    status, res, _ = api_request("POST", "/images/generations", body=body, timeout=240)
    if status == 202:
        job = poll_job(res["id"], label=label or str(dst_png))
        file_id = job["output"]["file_id"]
        job_id = job["id"]
    else:
        file_id = res["data"][0]["file_id"]
        job_id = res.get("job_id")
    nbytes, ctype = download_file(file_id, dst_png, convert_to_png=True)
    print(f"[IMG OK] {label or dst_png} -> {dst_png} ({nbytes:,} B, file_id={file_id})", flush=True)
    return {"file_id": file_id, "job_id": job_id, "path": str(dst_png), "mime_type": ctype, "bytes": nbytes}


def generate_video(prompt, dst_mp4, reference_image=None, reference_video=None, aspect_ratio="9:16", duration=5, label=""):
    body = {"prompt": prompt, "aspect_ratio": aspect_ratio, "duration": int(duration), "async": True}
    if reference_image:
        body["reference_image"] = reference_image
    if reference_video:
        body["reference_video"] = reference_video
    _, res, _ = api_request("POST", "/videos/generations", body=body, timeout=120)
    job_id = res["id"]
    job = res if res.get("status") == "succeeded" else poll_job(job_id, label=label or str(dst_mp4), max_wait=600)
    file_id = job["output"]["file_id"]
    nbytes, ctype = download_file(file_id, dst_mp4, convert_to_png=False)
    print(f"[VID OK] {label or dst_mp4} -> {dst_mp4} ({nbytes:,} B, file_id={file_id})", flush=True)
    return {"file_id": file_id, "job_id": job_id, "path": str(dst_mp4), "mime_type": ctype, "bytes": nbytes}


def upload_file(local_path):
    p = pathlib.Path(local_path)
    mime = mimetypes.guess_type(str(p))[0] or "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    _, res, _ = api_request("POST", "/files", body={"data": f"data:{mime};base64,{b64}", "filename": p.name}, timeout=120)
    return res["id"]


if __name__ == "__main__":
    ready, usage = check_health()
    print("READY:", json.dumps(ready, indent=2))
    print("USAGE:", json.dumps(usage, indent=2))
