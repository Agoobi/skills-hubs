#!/usr/bin/env python3
"""Công cụ dòng lệnh của skill lam-video-kieu-khanh-hung: từ footage thô tới bản cắt có phụ đề.

Chạy từ thư mục skill: python -I scripts/footage.py <lệnh> ...
Chỉ dùng thư viện chuẩn. Phần chép lời chạy trong venv riêng có faster-whisper (lệnh setup-asr).
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import unicodedata
import urllib.request
from datetime import datetime
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SETTINGS = SKILL / "settings.json"
TMP = SKILL / "tmp"
ASR_VENV = SKILL / ".venv-asr"
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mts"}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg"}
W, H, FPS = 1080, 1920, 30
# Tiếng ngập ngừng gần như luôn bỏ được. "nè", "nha", "á", "kiểu" là giọng nói của người quay, không tự bỏ.
FILLERS = {"ờ", "ừ", "ừm", "ưm", "ơ", "à", "ơi", "hừm", "um", "uh", "ah", "eh", "hmm"}

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")


def die(message: str, code: int = 1) -> "None":
    print(f"LỖI: {message}", file=sys.stderr)
    raise SystemExit(code)


def emit(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def read_json(path: Path, default: object = None) -> object:
    if not path.exists():
        if default is not None:
            return default
        die(f"thiếu file {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_settings() -> dict:
    if not SETTINGS.exists():
        die("chưa có settings.json. Copy settings.example.json thành settings.json rồi điền.")
    return json.loads(SETTINGS.read_text(encoding="utf-8"))


def channel(settings: dict, alias: str | None) -> tuple[str, dict]:
    alias = alias or settings.get("default_channel")
    channels = settings.get("channels") or {}
    if alias not in channels:
        die(f"không có kênh '{alias}'. Kênh đang có: {', '.join(channels) or '(trống)'}")
    return alias, channels[alias]


def run(command: list[str], *, check: bool = True, capture: bool = True, stdin: bytes | None = None,
        timeout: float | None = None) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(command, input=stdin, capture_output=capture, timeout=timeout)
    except FileNotFoundError:
        die(f"không tìm thấy lệnh {command[0]}")
    if check and result.returncode != 0:
        tail = (result.stderr or b"").decode("utf-8", "replace")[-1500:]
        die(f"lệnh lỗi ({result.returncode}): {' '.join(command[:6])} ...\n{tail}")
    return result


def text_of(result: subprocess.CompletedProcess) -> str:
    return (result.stdout or b"").decode("utf-8", "replace")


def slugify(value: str) -> str:
    value = value.replace("đ", "d").replace("Đ", "D")
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:60] or "video"


def norm_word(text: str) -> str:
    return re.sub(r"[^\w]+", "", text.lower())


def clock(seconds: float) -> str:
    return f"{int(seconds // 60)}:{seconds % 60:05.2f}"


# ---------------------------------------------------------------- dự án

def load_project(path: str) -> tuple[Path, dict]:
    root = Path(path).resolve()
    meta = root / "project.json"
    if not meta.exists():
        die(f"{root} không phải thư mục dự án (thiếu project.json)")
    return root, json.loads(meta.read_text(encoding="utf-8"))


def ledger(root: Path, entry: dict) -> None:
    path = root / "assets" / "ledger.json"
    data = read_json(path, [])
    data = [item for item in data if item.get("file") != entry.get("file")]
    data.append({**entry, "added": datetime.now().isoformat(timespec="seconds")})
    write_json(path, data)


def cmd_channels(args: argparse.Namespace) -> None:
    settings = load_settings()
    default = settings.get("default_channel")
    for alias, cfg in (settings.get("channels") or {}).items():
        mark = " (mặc định)" if alias == default else ""
        print(f"- {alias}{mark}: {cfg.get('label', alias)} | {', '.join(cfg.get('platforms', []))} | {cfg.get('brand', {}).get('watermark', '')}")


def cmd_init(args: argparse.Namespace) -> None:
    settings = load_settings()
    alias, cfg = channel(settings, args.channel)
    slug = slugify(args.name)
    root = TMP / alias / slug
    if root.exists() and (root / "project.json").exists():
        die(f"dự án đã có: {root}")
    for sub in ("source", "ref", "work", "media", "audio", "assets", "output"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    write_json(root / "project.json", {
        "name": args.name,
        "slug": slug,
        "channel": alias,
        "created": datetime.now().isoformat(timespec="seconds"),
        "width": W,
        "height": H,
        "fps": FPS,
        "output": f"output/{slug}.mp4",
        "autopilot": bool(args.autopilot),
    })
    (root / "project.md").write_text(f"# {args.name}\n\nKênh: {alias}. Tạo {datetime.now():%d/%m/%Y %H:%M}.\n\n", encoding="utf-8")
    print(root)


def cmd_fetch(args: argparse.Namespace) -> None:
    root, _ = load_project(args.project)
    target = root / ("ref" if args.ref else "source")
    name = slugify(args.name) if args.name else "%(id)s"
    command = ["yt-dlp", "--no-playlist", "-f", "bv*+ba/b", "--merge-output-format", "mp4", "--write-info-json",
               "--no-progress", "-o", str(target / f"{name}.%(ext)s"), args.url]
    run(command, capture=False)
    newest = max((p for p in target.iterdir() if p.suffix.lower() in VIDEO_EXT), key=lambda p: p.stat().st_mtime)
    info_file = newest.with_suffix(".info.json")
    info = read_json(info_file, {}) if info_file.exists() else {}
    ledger(root, {"file": str(newest.relative_to(root)).replace("\\", "/"), "kind": "ref" if args.ref else "source",
                  "url": args.url, "uploader": info.get("uploader"), "title": (info.get("title") or "")[:120]})
    print(newest)


def cmd_add(args: argparse.Namespace) -> None:
    root, _ = load_project(args.project)
    target = root / ("ref" if args.ref else "source")
    for item in args.files:
        src = Path(item)
        files = sorted(p for p in src.iterdir() if p.suffix.lower() in VIDEO_EXT) if src.is_dir() else [src]
        for file in files:
            if not file.exists():
                die(f"không có file {file}")
            dest = target / file.name
            if not dest.exists():
                shutil.copy2(file, dest)
            ledger(root, {"file": str(dest.relative_to(root)).replace("\\", "/"), "kind": "ref" if args.ref else "source",
                          "from": str(file)})
            print(dest)


# ---------------------------------------------------------------- đo nguồn

def ffprobe(path: Path) -> dict:
    out = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)])
    return json.loads(text_of(out))


def loudness(path: Path, start: float | None = None, duration: float | None = None) -> dict:
    command = ["ffmpeg", "-nostdin", "-hide_banner"]
    if start is not None:
        command += ["-ss", f"{start:.3f}"]
    if duration is not None:
        command += ["-t", f"{duration:.3f}"]
    command += ["-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"]
    err = (run(command, check=False).stderr or b"").decode("utf-8", "replace")
    summary = err[err.rfind("Summary:"):] if "Summary:" in err else ""
    integrated = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    peak = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary)
    return {"lufs": float(integrated.group(1)) if integrated else None, "peak": float(peak.group(1)) if peak else None}


def probe_clip(path: Path) -> dict:
    info = ffprobe(path)
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    audio = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    width, height = (video or {}).get("width", 0), (video or {}).get("height", 0)
    rotation = 0
    for side in (video or {}).get("side_data_list", []):
        if "rotation" in side:
            rotation = int(side["rotation"])
    rotation = rotation or int(((video or {}).get("tags") or {}).get("rotate", 0) or 0)
    if abs(rotation) in (90, 270):
        width, height = height, width
    rate = (video or {}).get("avg_frame_rate", "0/1").split("/")
    fps = round(float(rate[0]) / float(rate[1]), 3) if len(rate) == 2 and float(rate[1] or 0) else 0
    entry = {
        "duration": round(float(info.get("format", {}).get("duration", 0)), 3),
        "width": width,
        "height": height,
        "fps": fps,
        "codec": (video or {}).get("codec_name"),
        "has_video": video is not None,
        "has_audio": audio is not None,
        "orientation": "doc" if height > width else "ngang" if width > height else "vuong",
    }
    if audio is not None:
        entry.update(loudness(path))
    return entry


def inventory_path(root: Path) -> Path:
    return root / "work" / "inventory.json"


def cmd_probe(args: argparse.Namespace) -> None:
    root, _ = load_project(args.project)
    inv = read_json(inventory_path(root), {"clips": {}})
    known = {c["file"]: cid for cid, c in inv["clips"].items()}
    files = sorted(p for p in (root / "source").iterdir() if p.suffix.lower() in VIDEO_EXT | AUDIO_EXT)
    if not files:
        die("thư mục source/ trống. Dùng lệnh fetch hoặc add trước.")
    next_id = len(inv["clips"]) + 1
    for file in files:
        rel = str(file.relative_to(root)).replace("\\", "/")
        cid = known.get(rel)
        if cid is None:
            cid = f"c{next_id:02d}"
            next_id += 1
        inv["clips"][cid] = {"file": rel, **probe_clip(file)}
        print(f"{cid} {rel}: {inv['clips'][cid]['duration']}s {inv['clips'][cid]['width']}x{inv['clips'][cid]['height']}"
              f" tiếng={inv['clips'][cid]['has_audio']} {inv['clips'][cid].get('lufs')} LUFS")
    write_json(inventory_path(root), inv)


def load_inventory(root: Path) -> dict:
    inv = read_json(inventory_path(root), {"clips": {}})
    if not inv["clips"]:
        die("chưa có work/inventory.json. Chạy probe trước.")
    return inv


# ---------------------------------------------------------------- chép lời

def asr_python(settings: dict) -> Path:
    configured = (settings.get("asr") or {}).get("python")
    if configured:
        return Path(configured)
    candidate = ASR_VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return candidate


def cmd_setup_asr(args: argparse.Namespace) -> None:
    base = args.python or sys.executable
    if "msys" in base.lower() or "ucrt64" in base.lower():
        die("Python MSYS/Ruby không cài được faster-whisper. Truyền --python <đường dẫn python.exe của python.org 3.10–3.13>.")
    if not ASR_VENV.exists():
        run([base, "-m", "venv", str(ASR_VENV)], capture=False)
    python = ASR_VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run([str(python), "-m", "pip", "install", "-q", "--upgrade", "pip"], capture=False)
    run([str(python), "-m", "pip", "install", "-q", "faster-whisper", "numpy"], capture=False)
    print(text_of(run([str(python), "-c", "import faster_whisper;print('faster-whisper', faster_whisper.__version__)"])).strip())
    print(f"venv: {ASR_VENV}")


def glossary(settings: dict, root: Path | None, alias: str | None) -> dict[str, str]:
    """Bảng sửa chữ nghe sai: kênh (settings) + dự án (work/corrections.json). Khoá là cụm viết thường."""
    table: dict[str, str] = {}
    if alias:
        table.update({k.lower(): v for k, v in ((settings.get("channels") or {}).get(alias, {}).get("glossary") or {}).items()})
    if root is not None:
        table.update({k.lower(): v for k, v in read_json(root / "work" / "corrections.json", {}).items()})
    return table


def apply_glossary(words: list[dict], table: dict[str, str]) -> list[dict]:
    """Thay cụm 1–4 từ theo bảng sửa; giữ mốc thời gian (từ đầu lấy start, từ cuối lấy end)."""
    if not table:
        return words
    keys = {tuple(norm_word(t) for t in k.split()): v for k, v in table.items()}
    longest = max(len(k) for k in keys)
    out, i = [], 0
    while i < len(words):
        for size in range(min(longest, len(words) - i), 0, -1):
            key = tuple(norm_word(w["text"]) for w in words[i:i + size])
            if key in keys:
                punct = re.search(r"[.,!?…]+$", words[i + size - 1]["text"])
                merged = dict(words[i])
                merged["text"] = keys[key] + (punct.group(0) if punct else "")
                merged["end"] = words[i + size - 1]["end"]
                merged["fixed"] = True
                out.append(merged)
                i += size
                break
        else:
            out.append(words[i])
            i += 1
    return out


def cache_key(path: Path, model: str) -> str:
    stat = path.stat()
    return hashlib.sha1(f"{path.name}|{stat.st_size}|{int(stat.st_mtime)}|{model}".encode()).hexdigest()[:12]


def transcribe_file(settings: dict, media: Path, out_json: Path, *, start: float | None = None,
                    duration: float | None = None, prompt: str = "") -> dict:
    asr = settings.get("asr") or {}
    python = asr_python(settings)
    if not python.exists():
        die(f"chưa có Python ASR ({python}). Chạy: python -I scripts/footage.py setup-asr --python <python.exe>")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    wav = out_json.with_suffix(".16k.wav")
    command = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y"]
    if start is not None:
        command += ["-ss", f"{start:.3f}"]
    if duration is not None:
        command += ["-t", f"{duration:.3f}"]
    command += ["-i", str(media), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)]
    run(command)
    env = {**os.environ, "HF_HUB_DISABLE_SYMLINKS_WARNING": "1", "PYTHONIOENCODING": "utf-8"}
    worker = [str(python), "-I", str(SKILL / "scripts" / "asr_worker.py"), str(wav), str(out_json),
              asr.get("model", "large-v3-turbo"), asr.get("device", "cpu"), asr.get("compute_type", "int8"),
              asr.get("language", "vi"), prompt]
    result = subprocess.run(worker, capture_output=True, env=env)
    wav.unlink(missing_ok=True)
    if result.returncode != 0:
        die("chép lời lỗi:\n" + result.stderr.decode("utf-8", "replace")[-1500:])
    return json.loads(out_json.read_text(encoding="utf-8"))


def model_name(settings: dict) -> str:
    name = (settings.get("asr") or {}).get("model", "large-v3-turbo")
    return "mobiuslabsgmbh/faster-whisper-large-v3-turbo" if name == "large-v3-turbo" else name


def cmd_transcribe(args: argparse.Namespace) -> None:
    settings = load_settings()
    root, project = load_project(args.project)
    settings.setdefault("asr", {})["model"] = model_name(settings)
    inv = load_inventory(root)
    only = set(args.clips.split(",")) if args.clips else None
    prompt = ", ".join(sorted(set(glossary(settings, root, project["channel"]).values())))[:400]
    for cid, clip in inv["clips"].items():
        if only and cid not in only:
            continue
        if not clip.get("has_audio"):
            print(f"{cid}: không có tiếng, bỏ qua")
            continue
        media = root / clip["file"]
        key = cache_key(media, settings["asr"]["model"])
        out_json = root / "work" / "asr" / f"{cid}.json"
        if out_json.exists() and read_json(out_json).get("key") == key and not args.force:
            print(f"{cid}: đã có (cache)")
            continue
        print(f"{cid}: đang chép lời {clip['file']} ({clip['duration']}s)...", flush=True)
        data = transcribe_file(settings, media, out_json, prompt=prompt)
        for index, word in enumerate(data["words"]):
            word["id"] = f"{cid}w{index}"
        data["key"] = key
        data["clip"] = cid
        write_json(out_json, data)
        low = sum(1 for w in data["words"] if w["p"] < 0.4)
        print(f"{cid}: {len(data['words'])} từ, {low} từ độ tin thấp")


def clip_words(root: Path, cid: str) -> list[dict]:
    path = root / "work" / "asr" / f"{cid}.json"
    return read_json(path, {"words": []})["words"] if path.exists() else []


def phrases(words: list[dict], gap: float = 0.5, longest: float = 7.0) -> list[list[dict]]:
    """Ngắt câu ở khoảng lặng ≥ gap. Footage đã nói liền (ít khoảng lặng) thì câu dài quá `longest` giây
    được ngắt thêm ở dấu câu hoặc chỗ nghỉ ≥ 0,2s, để mỗi dòng của takes.md là một ý chọn được."""
    groups: list[list[dict]] = []
    for word in words:
        if groups:
            last = groups[-1]
            pause = word["start"] - last[-1]["end"]
            too_long = word["start"] - last[0]["start"] > longest
            soft_break = re.search(r"[.,!?…]$", last[-1]["text"]) or pause >= 0.2
            if pause < gap and not (too_long and soft_break) and word["start"] - last[0]["start"] < longest * 2:
                last.append(word)
                continue
        groups.append([word])
    return groups


def stutters(words: list[dict]) -> set[str]:
    """Id của các từ nằm trong cụm 1–3 từ bị nói lặp liền nhau ('tôi sẽ tôi sẽ'): bỏ lần đầu."""
    marked: set[str] = set()
    keys = [norm_word(w["text"]) for w in words]
    for size in (3, 2, 1):
        for i in range(len(words) - 2 * size + 1):
            a, b = keys[i:i + size], keys[i + size:i + 2 * size]
            if a == b and all(a) and (size > 1 or len(a[0]) > 1):
                marked.update(w["id"] for w in words[i:i + size])
    return marked


def cmd_takes(args: argparse.Namespace) -> None:
    """Gói toàn bộ lời của mọi clip thành work/takes.md để agent đọc và chọn đoạn."""
    settings = load_settings()
    root, project = load_project(args.project)
    inv = load_inventory(root)
    table = glossary(settings, root, project["channel"])
    lines = [f"# Lời trong footage: {project['name']}", "",
             "Ký hiệu: `[clip giây-đầu–giây-cuối] (từ-đầu…từ-cuối)`; `⟲` câu này có thể là lần nói lại của câu sau;",
             "`~từ` độ tin thấp (nghe lại hoặc xem sheet); `{từ}` tiếng ngập ngừng; `«…»` cụm nói lặp. Đã áp bảng sửa chữ.", ""]
    for cid, clip in inv["clips"].items():
        words = apply_glossary(clip_words(root, cid), table)
        lines.append(f"## {cid} · {clip['file']} · {clip['duration']}s · {clip['width']}x{clip['height']} {clip['orientation']}"
                     + ("" if clip.get("has_audio") else " · KHÔNG CÓ TIẾNG (b-roll câm)"))
        if not words:
            lines += ["(không có lời)", ""]
            continue
        repeated = stutters(words)
        groups = phrases(words, args.gap)
        for gi, group in enumerate(groups):
            rendered = []
            for w in group:
                token = w["text"]
                if norm_word(token) in FILLERS:
                    token = "{" + token + "}"
                elif w.get("p", 1) < 0.4 and not w.get("fixed"):
                    token = "~" + token
                if w["id"] in repeated:
                    token = "«" + token + "»"
                rendered.append(token)
            retake = ""
            if gi + 1 < len(groups):
                here = " ".join(norm_word(w["text"]) for w in group[:6])
                after = " ".join(norm_word(w["text"]) for w in groups[gi + 1][:6])
                if len(here) > 8 and difflib.SequenceMatcher(None, here, after).ratio() > 0.6:
                    retake = " ⟲"
            gap_after = groups[gi + 1][0]["start"] - group[-1]["end"] if gi + 1 < len(groups) else 0
            pause = f" ‖{gap_after:.1f}s" if gap_after >= 1.0 else ""
            lines.append(f"[{cid} {group[0]['start']:.2f}–{group[-1]['end']:.2f}] ({group[0]['id']}…{group[-1]['id']}) "
                         f"{' '.join(rendered)}{retake}{pause}")
        lines.append("")
    out = root / "work" / "takes.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(out)


# ---------------------------------------------------------------- xem hình

def cmd_sheet(args: argparse.Namespace) -> None:
    """Ghép n khung hình đều nhau của một đoạn thành một ảnh để xem (lời nói không đủ để chọn hình)."""
    root, _ = load_project(args.project)
    if args.cut:
        media = root / "media" / "cut.mp4"
    elif args.file:
        media = root / args.file
    else:
        clip = load_inventory(root)["clips"].get(args.clip) or die(f"không có clip {args.clip}")
        media = root / clip["file"]
    duration = float(ffprobe(media)["format"]["duration"])
    start = max(0.0, args.start or 0.0)
    end = min(duration, args.end if args.end is not None else duration)
    count = max(1, args.n)
    step = (end - start) / count
    times = [round(start + step * (i + 0.5), 2) for i in range(count)]
    cols = min(count, args.cols)
    out = Path(args.out) if args.out else root / "work" / "sheets" / f"{media.stem}_{start:.1f}-{end:.1f}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    inputs: list[str] = []
    for t in times:
        inputs += ["-ss", f"{t:.3f}", "-i", str(media)]
    chains = [f"[{i}:v]scale={args.width}:-2,setsar=1[f{i}]" for i in range(count)]
    pads = "".join(f"[f{i}]" for i in range(count))
    # xstack: ô thứ i nằm ở cột i%cols, hàng i//cols; toạ độ viết bằng tổng w0/h0 của ô đầu.
    cells = "|".join(f"{'+'.join(['w0'] * (i % cols)) or '0'}_{'+'.join(['h0'] * (i // cols)) or '0'}" for i in range(count))
    grid = f"{pads}xstack=inputs={count}:layout={cells}:fill=black[out]" if count > 1 else "[f0]copy[out]"
    run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(chains + [grid]),
         "-map", "[out]", "-frames:v", "1", str(out)])
    print(out)
    print("mốc (trái→phải, trên→dưới): " + ", ".join(f"{t:.2f}" for t in times))


def cmd_study(args: argparse.Namespace) -> None:
    """Mổ video mẫu trong ref/: tấm khung hình mỗi giây, điểm cắt cảnh, lời, độ to."""
    settings = load_settings()
    root, _ = load_project(args.project)
    refs = sorted(p for p in (root / "ref").iterdir() if p.suffix.lower() in VIDEO_EXT)
    if not refs:
        die("ref/ trống. Tải video mẫu bằng: fetch <url> --project <dự án> --ref")
    settings.setdefault("asr", {})["model"] = model_name(settings)
    for ref in refs:
        out = root / "work" / "ref" / ref.stem
        out.mkdir(parents=True, exist_ok=True)
        run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(ref), "-vf", "fps=1,scale=270:-2,tile=6x4",
             str(out / "sheet_%02d.png")])
        err = (run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(ref), "-filter:v", "scale=270:-2,select='gt(scene,0.12)',showinfo",
                    "-an", "-f", "null", "-"], check=False).stderr or b"").decode("utf-8", "replace")
        cuts = [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", err)]
        info = probe_clip(ref)
        data = transcribe_file(settings, ref, out / "words.json") if info["has_audio"] and not args.no_asr else {"words": []}
        words = data["words"]
        gaps = [b["start"] - a["end"] for a, b in zip(words, words[1:])]
        summary = {
            "file": ref.name,
            **info,
            "scene_cuts": cuts,
            "shots": len(cuts) + 1,
            "avg_shot": round(info["duration"] / (len(cuts) + 1), 2),
            "words": len(words),
            "words_per_second": round(len(words) / info["duration"], 2) if info["duration"] else 0,
            "pauses_over_0_5s": sum(1 for g in gaps if g > 0.5),
            "sheets": sorted(p.name for p in out.glob("sheet_*.png")),
        }
        write_json(out / "summary.json", summary)
        text = []
        for group in phrases(words, 0.35):
            text.append(f"[{group[0]['start']:.2f}-{group[-1]['end']:.2f}] {' '.join(w['text'] for w in group)}")
        (out / "transcript.md").write_text("\n".join(text) + "\n", encoding="utf-8")
        print(f"{ref.name}: {summary['shots']} cảnh, trung bình {summary['avg_shot']}s/cảnh, "
              f"{summary['words_per_second']} từ/giây → {out}")


# ---------------------------------------------------------------- cắt

def frames(seconds: float) -> float:
    return round(round(seconds * FPS) / FPS, 6)


def video_filter(clip: dict, crop: object) -> str:
    """Đưa mọi nguồn về 1080x1920. crop: 'fill' (cắt đầy khung, mặc định), {'x':0..1,'y':0..1} chỉnh tâm cắt,
    'fit' (giữ nguyên khung ngang, nền mờ phía sau), {'zoom':1.2,...} phóng thêm."""
    base = f"fps={FPS}"
    if crop == "fit":
        return (f"{base},split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=40:2,"
                f"eq=brightness=-0.12[bg];[b]scale={W}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,format=yuv420p")
    opts = crop if isinstance(crop, dict) else {}
    zoom = float(opts.get("zoom", 1.0))
    cx, cy = float(opts.get("x", 0.5)), float(opts.get("y", 0.5))
    return (f"{base},scale={int(W * zoom)}:{int(H * zoom)}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H}:(iw-{W})*{cx}:(ih-{H})*{cy},setsar=1,format=yuv420p")


def resolve_range(rng: dict, inv: dict, words_by_clip: dict, pad: dict) -> tuple[float, float]:
    cid = rng["clip"]
    clip = inv["clips"][cid]
    words = words_by_clip.get(cid, [])
    index = {w["id"]: i for i, w in enumerate(words)}
    if "from" in rng:
        if rng["from"] not in index or rng["to"] not in index:
            die(f"không thấy từ {rng['from']} hoặc {rng['to']} trong {cid}")
        i, j = index[rng["from"]], index[rng["to"]]
        # Id từ đổi khi chép lời lại, nên EDL ghi kèm lời định giữ ("say"); lệch nhiều là id đã cũ, dừng thay vì cắt nhầm.
        if rng.get("say"):
            actual = " ".join(norm_word(w["text"]) for w in words[i:j + 1])
            wanted = " ".join(norm_word(t) for t in rng["say"].split())
            if difflib.SequenceMatcher(None, wanted, actual).ratio() < 0.7:
                die(f"đoạn {rng['from']}…{rng['to']}: lời thật là '{' '.join(w['text'] for w in words[i:j + 1])}' "
                    f"nhưng EDL ghi '{rng['say']}'. Id từ đã đổi (chép lời lại?): dò lại id trong takes.md.")
        start = words[i]["start"] - float(rng.get("pad_in", pad["in"]))
        end = words[j]["end"] + float(rng.get("pad_out", pad["out"]))
        # Không để đệm ăn sang từ ngay trước/sau đoạn: cắt giữa một từ là lỗi nặng nhất.
        if i > 0:
            start = max(start, (words[i - 1]["end"] + words[i]["start"]) / 2)
        if j + 1 < len(words):
            end = min(end, (words[j]["end"] + words[j + 1]["start"]) / 2)
    else:
        start, end = float(rng["start"]), float(rng["end"])
    start = max(0.0, start)
    end = min(clip["duration"], end)
    if end - start < 0.2:
        die(f"đoạn {rng} quá ngắn ({end - start:.2f}s)")
    return start, end


def cmd_cut(args: argparse.Namespace) -> None:
    """Dựng media/cut.mp4 theo work/edl.json: mỗi đoạn mã hoá riêng, fade 30ms ở mỗi mối nối, rồi nối không mã hoá lại."""
    settings = load_settings()
    root, project = load_project(args.project)
    inv = load_inventory(root)
    edl = read_json(root / (args.edl or "work/edl.json"))
    pad = {"in": 0.06, "out": 0.10, **(edl.get("pad") or {})}
    target = float(edl.get("speech_lufs", -16))
    words_by_clip = {cid: clip_words(root, cid) for cid in inv["clips"]}
    seg_dir = root / "work" / "segments"
    if seg_dir.exists():
        shutil.rmtree(seg_dir)
    seg_dir.mkdir(parents=True)
    segments, cursor = [], 0.0
    for n, rng in enumerate(edl["ranges"]):
        out = seg_dir / f"s{n:03d}.mp4"
        if "tts" in rng:
            audio = root / rng["tts"]
            duration = frames(float(ffprobe(audio)["format"]["duration"]) + float(rng.get("tail", 0.15)))
            run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={FPS}",
                 "-i", str(audio), "-t", f"{duration:.3f}", "-af", "aresample=48000,aformat=channel_layouts=stereo,apad",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                 "-ar", "48000", str(out)])
            segments.append({"i": n, "kind": "tts", "file": rng["tts"], "out_start": round(cursor, 3),
                             "out_end": round(cursor + duration, 3), "beat": rng.get("beat", "")})
            cursor += duration
            continue
        clip = inv["clips"].get(rng["clip"]) or die(f"EDL nhắc clip {rng['clip']} không có trong inventory")
        start, end = resolve_range(rng, inv, words_by_clip, pad)
        duration = frames(end - start)
        gain = rng.get("gain_db")
        if gain is None:
            gain = max(-12.0, min(12.0, target - clip["lufs"])) if clip.get("lufs") is not None else 0.0
        fade = min(0.03, duration / 4)
        command = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{start:.3f}", "-i", str(root / clip["file"])]
        if not clip.get("has_audio") or rng.get("mute"):
            command += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
            amap = "1:a"
            afilter = "anull"
        else:
            amap = "0:a:0"
            afilter = (f"aresample=48000,aformat=channel_layouts=stereo,volume={gain:.2f}dB,"
                       f"afade=t=in:d={fade:.3f},afade=t=out:st={duration - fade:.3f}:d={fade:.3f},apad")
        command += ["-t", f"{duration:.3f}", "-map", "0:v:0", "-map", amap, "-vf", video_filter(clip, rng.get("crop", edl.get("crop", "fill"))),
                    "-af", afilter, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-g", str(FPS),
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(out)]
        run(command)
        segments.append({"i": n, "kind": "clip", "clip": rng["clip"], "src_start": round(start, 3), "src_end": round(start + duration, 3),
                         "out_start": round(cursor, 3), "out_end": round(cursor + duration, 3), "gain_db": round(gain, 2),
                         "beat": rng.get("beat", "")})
        cursor += duration
        print(f"  {n:02d} {rng['clip']} {start:7.2f}–{start + duration:7.2f} → {segments[-1]['out_start']:7.2f} {rng.get('beat', '')}")
    listing = seg_dir / "list.txt"
    listing.write_text("".join(f"file '{seg_dir.joinpath(f's{s['i']:03d}.mp4').as_posix()}'\n" for s in segments), encoding="utf-8")
    cut = root / "media" / "cut.mp4"
    cut.parent.mkdir(exist_ok=True)
    run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy",
         "-movflags", "+faststart", str(cut)])
    real = float(ffprobe(cut)["format"]["duration"])
    table = glossary(settings, root, project["channel"])
    remapped = []
    for seg in segments:
        if seg["kind"] != "clip":
            continue
        for word in apply_glossary(words_by_clip.get(seg["clip"], []), table):
            mid = (word["start"] + word["end"]) / 2
            if seg["src_start"] <= mid <= seg["src_end"]:
                shift = seg["out_start"] - seg["src_start"]
                remapped.append({**word, "start": round(max(seg["out_start"], word["start"] + shift), 3),
                                 "end": round(min(seg["out_end"], word["end"] + shift), 3), "seg": seg["i"]})
    write_json(root / "work" / "cut_map.json", {"duration": round(real, 3), "segments": segments})
    write_json(root / "work" / "words_cut.json", remapped)
    print(f"{cut} · {real:.2f}s · {len(segments)} đoạn · {len(remapped)} từ")
    if abs(real - cursor) > 0.1:
        print(f"CẢNH BÁO: độ dài thật {real:.2f}s lệch tính toán {cursor:.2f}s")


# ---------------------------------------------------------------- phụ đề

def cmd_captions(args: argparse.Namespace) -> None:
    """Chia lời bản cắt thành cụm phụ đề 2–6 từ, ngắt ở dấu câu, khoảng nghỉ và mối nối."""
    root, _ = load_project(args.project)
    words = read_json(root / "work" / "words_cut.json")
    if not args.keep_fillers:
        words = [w for w in words if norm_word(w["text"]) not in FILLERS]
    # Hư từ không đứng cuối cụm ("nhận lệnh của / mình"), liên từ thì mở cụm mới ("… đăng bài / hoặc là …").
    weak_end = {"của", "trong", "để", "và", "mà", "là", "thì", "cho", "với", "những", "các", "cái", "có", "bị", "được", "từ", "ở", "như", "này"}
    openers = {"hoặc", "và", "nhưng", "mà", "thì", "rồi", "tại", "vì", "nên", "còn", "chứ"}
    chunks: list[list[dict]] = []
    for word in words:
        current = chunks[-1] if chunks else None
        if current:
            text = " ".join(w["text"] for w in current + [word])
            gap = word["start"] - current[-1]["end"]
            ends_clause = re.search(r"[.,!?…:;]$", current[-1]["text"])
            new_sentence = word["text"][:1].isupper() and len(current) >= 2
            opener = norm_word(word["text"]) in openers and len(current) >= 3
            if (len(current) < args.max_words and len(text) <= args.max_chars and gap < 0.3 and not ends_clause
                    and not new_sentence and not opener and word.get("seg") == current[-1].get("seg")):
                current.append(word)
                continue
            # Sắp ngắt mà cụm đang kết bằng hư từ: chuyển hư từ sang cụm mới.
            if len(current) > 2 and norm_word(current[-1]["text"]) in weak_end and not ends_clause:
                chunks.append([current.pop(), word])
                continue
        chunks.append([word])
    # Cụm một từ đứng lẻ thì nhập vào cụm trước nếu còn chỗ.
    merged: list[list[dict]] = []
    for chunk in chunks:
        if (merged and len(chunk) == 1 and len(merged[-1]) < args.max_words + 1 and chunk[0]["start"] - merged[-1][-1]["end"] < 0.3
                and chunk[0].get("seg") == merged[-1][-1].get("seg")):
            merged[-1].extend(chunk)
        else:
            merged.append(chunk)
    out = []
    for i, chunk in enumerate(merged):
        start = chunk[0]["start"]
        end = max(chunk[-1]["end"] + 0.12, start + 0.4)
        if i + 1 < len(merged):
            nxt = merged[i + 1][0]["start"]
            end = nxt if nxt - chunk[-1]["end"] < 0.6 else min(chunk[-1]["end"] + 0.32, nxt)
            end = min(max(end, start + 0.4), nxt)
        text = " ".join(w["text"] for w in chunk)
        text = re.sub(r"[.,;:…]+$", "", text).strip()
        text = text[:1].upper() + text[1:] if args.sentence_case else text
        out.append({"id": f"cap{i:03d}", "start": round(start, 3), "end": round(end, 3), "text": text,
                    "words": [w["id"] for w in chunk]})
    write_json(root / "work" / "captions.json", out)
    print(f"{root / 'work' / 'captions.json'} · {len(out)} cụm")


# ---------------------------------------------------------------- VieNeu

def vieneu_keys(settings: dict) -> list[tuple[str, str]]:
    cfg = settings.get("vieneu") or {}
    names = cfg.get("key_names") or ["VIENEU", "VIENEU2"]
    values: dict[str, str] = {}
    keys_file = cfg.get("keys_file")
    if keys_file and Path(keys_file).exists():
        for line in Path(keys_file).read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(\S+)\s*$", line)
            if m:
                values[m.group(1)] = m.group(2)
    keys = [(n, os.environ.get(n) or values.get(n, "")) for n in names]
    keys = [(n, k) for n, k in keys if k]
    if not keys:
        die("không thấy key VieNeu. Đặt vieneu.keys_file trong settings.json hoặc biến môi trường VIENEU.")
    return keys


def mcp_call(url: str, key: str, tool: str, arguments: dict) -> dict:
    """Gọi một tool MCP qua HTTP (streamable). Trả về result.structuredContent nếu có, không thì text."""
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json",
               "Accept": "application/json, text/event-stream"}
    def post(payload: dict, session: str | None = None) -> tuple[dict | None, str | None]:
        h = dict(headers)
        if session:
            h["Mcp-Session-Id"] = session
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=h, method="POST")
        with urllib.request.urlopen(req, timeout=300) as resp:
            sid = resp.headers.get("Mcp-Session-Id") or session
            body = resp.read().decode("utf-8", "replace")
        if not body.strip():
            return None, sid
        if body.lstrip().startswith("{"):
            return json.loads(body), sid
        data = [line[5:].strip() for line in body.splitlines() if line.startswith("data:")]
        return (json.loads(data[-1]) if data else None), sid
    init, sid = post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "lam-video-kieu-khanh-hung", "version": "0.1"}}})
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    reply, _ = post({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}, sid)
    if not reply or "error" in reply:
        die(f"VieNeu {tool} lỗi: {(reply or {}).get('error')}")
    result = reply["result"]
    if result.get("structuredContent"):
        return result["structuredContent"]
    return {"text": "\n".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")}


def vieneu_balance(settings: dict, key: str) -> int:
    url = (settings.get("vieneu") or {}).get("mcp_url", "https://api.vieneu.io/mcp")
    reply = mcp_call(url, key, "get_token_balance", {})
    if "spendable_tokens" in reply:
        return int(reply["spendable_tokens"])
    m = re.search(r"Có thể dùng ngay:\s*([\d.]+)", reply.get("text", ""))
    return int(m.group(1).replace(".", "")) if m else 0


def cmd_voice(args: argparse.Namespace) -> None:
    settings = load_settings()
    cfg = settings.get("vieneu") or {}
    url = cfg.get("mcp_url", "https://api.vieneu.io/mcp")
    keys = vieneu_keys(settings)
    if args.action == "balance":
        for name, key in keys:
            print(f"{name}: {vieneu_balance(settings, key):,} token dùng được ngay".replace(",", "."))
        return
    if args.action == "list":
        reply = mcp_call(url, keys[0][1], "list_voices", {"search": args.search, "limit": args.limit})
        for v in reply.get("voices", []):
            cloned = " · NHÂN BẢN" if v.get("cloned") else ""
            print(f"{v['id']} ({v.get('gender')}, {v.get('region')}){cloned}: {v.get('description', '')}")
        print(f"({len(reply.get('voices', []))}/{reply.get('total_matches', '?')} giọng khớp)" if "voices" in reply else reply.get("text", ""))
        return
    if not args.text or not args.out:
        die("voice tts cần --text và --out")
    root = Path(args.project).resolve() if args.project else Path.cwd()
    _, ch = channel(settings, args.channel)
    voice = args.voice or ch.get("voice") or cfg.get("voice") or None
    need = max(50, len(args.text)) * 4
    chosen = None
    for name, key in keys:
        balance = vieneu_balance(settings, key)
        if balance >= need:
            chosen = (name, key)
            break
    if chosen is None:
        die(f"cả {len(keys)} key VieNeu đều không đủ {need} token cho câu này. Báo người dùng.")
    reply = mcp_call(url, chosen[1], "text_to_speech", {"text": args.text, "voice": voice, "speed": args.speed or cfg.get("speed", 1.0)})
    if reply.get("status") != "completed" or not reply.get("audio_url"):
        die(f"VieNeu chưa trả file (status={reply.get('status')}). Gọi lại bằng get_speech_status, đừng tạo lại: {reply}")
    out = (root / args.out) if not Path(args.out).is_absolute() else Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = out.with_suffix(".src")
    urllib.request.urlretrieve(reply["audio_url"], raw)
    run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(raw), "-af",
         "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000", "-ac", "1", str(out)])
    raw.unlink(missing_ok=True)
    print(f"{out} · {reply.get('duration_seconds')}s · key {chosen[0]} · còn {reply.get('remaining_tokens')} token")
    if args.project:
        ledger(root, {"file": str(out.relative_to(root)).replace("\\", "/"), "kind": "vieneu", "voice": voice, "text": args.text})


# ---------------------------------------------------------------- VPS

def vps_cfg(settings: dict) -> dict:
    cfg = settings.get("vps") or {}
    if not cfg.get("host"):
        die("settings.json chưa có vps.host")
    return {"dir": "/root/video/khanh-hung", "hyperframes": "hyperframes@0.8.163", "min_free_gb": 3, **cfg}


def remote_dir(cfg: dict, project: dict) -> str:
    return f"{cfg['dir'].rstrip('/')}/{project['channel']}/{project['slug']}"


RENDER_SET = ("index.html", "hyperframes.json", "assets", "media", "audio")


def cmd_vps(args: argparse.Namespace) -> None:
    settings = load_settings()
    cfg = vps_cfg(settings)
    root, project = load_project(args.project)
    target = remote_dir(cfg, project)
    ssh = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", cfg["host"]]
    if args.action == "push":
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz", compresslevel=3) as tar:
            for name in RENDER_SET:
                path = root / name
                if path.exists():
                    tar.add(path, arcname=name)
        size = buffer.tell() / 1e6
        free = text_of(run(ssh + [f"df -BG --output=avail {cfg['dir'].rsplit('/', 1)[0] or '/'} | tail -1"])).strip().rstrip("G")
        if free.isdigit() and int(free) < cfg["min_free_gb"]:
            die(f"VPS chỉ còn {free} GB trống (cần ≥ {cfg['min_free_gb']} GB). Báo người dùng dọn bớt trước khi đẩy.")
        run(ssh + [f"mkdir -p {target} && tar xzf - -C {target}"], stdin=buffer.getvalue(), capture=True)
        print(f"đã đẩy {size:.1f} MB → {cfg['host']}:{target}")
    elif args.action == "run":
        command = " ".join(args.command).replace("npx hyperframes", f"npx -y {cfg['hyperframes']}")
        result = run(ssh + [f"cd {target} && {command}"], check=False, capture=False)
        raise SystemExit(result.returncode)
    elif args.action == "pull":
        for rel in args.paths:
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = run(ssh + [f"cat {target}/{rel}"]).stdout
            dest.write_bytes(data)
            print(f"{dest} ({len(data) / 1e6:.1f} MB)")


# ---------------------------------------------------------------- kiểm và xuất

def cmd_loudness(args: argparse.Namespace) -> None:
    src = Path(args.input)
    before = loudness(src)
    print(f"trước: {before['lufs']} LUFS, đỉnh {before['peak']} dBFS")
    if before["lufs"] is None:
        die("không đo được độ to")
    if args.out:
        gain = args.target - before["lufs"]
        if before["peak"] is not None and before["peak"] + gain > -1.0:
            limiter = ",alimiter=limit=0.89:level=false"
        else:
            limiter = ""
        run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(src), "-c:v", "copy", "-af",
             f"volume={gain:.2f}dB{limiter}", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", args.out])
        after = loudness(Path(args.out))
        print(f"sau: {after['lufs']} LUFS, đỉnh {after['peak']} dBFS → {args.out}")


def cmd_verify(args: argparse.Namespace) -> None:
    """Chép lời bản đã render, so với lời bản cắt; ghép khung hình quanh từng mối nối để xem bằng mắt."""
    settings = load_settings()
    settings.setdefault("asr", {})["model"] = model_name(settings)
    root, project = load_project(args.project)
    video = root / (args.video or project["output"])
    if not video.exists():
        die(f"không có {video}")
    info = ffprobe(video)
    duration = float(info["format"]["duration"])
    cut_map = read_json(root / "work" / "cut_map.json")
    table = glossary(settings, root, project["channel"])

    def syllables(words: list[dict]) -> list[str]:
        # So theo từng âm tiết: từ đã qua bảng sửa ("việc mạng xã hội") phải tách ra như whisper nghe lại.
        return [norm_word(part) for w in words for part in w["text"].split() if norm_word(part)]

    expected = syllables(read_json(root / "work" / "words_cut.json"))
    heard = transcribe_file(settings, video, root / "work" / "verify" / "words.json")
    # Sau lời cuối chỉ còn nhạc ở thẻ kết; whisper hay bịa câu ("cảm ơn các bạn đã theo dõi") ở đó, nên bỏ.
    spoken = [w for w in heard["words"] if w["start"] < cut_map["duration"] + 0.3]
    got = syllables(apply_glossary(spoken, table))
    ratio = difflib.SequenceMatcher(None, expected, got, autojunk=False).ratio()
    diff = [d for d in difflib.ndiff(expected, got) if d[:1] in "+-"]
    cuts = [s["out_start"] for s in cut_map["segments"][1:]]
    sheet_dir = root / "work" / "verify"
    shots = []
    for t in cuts[: args.max_cuts]:
        out = sheet_dir / f"cut_{t:07.2f}.png"
        run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{max(0, t - 0.2):.3f}", "-i", str(video), "-vf",
             "fps=10,scale=180:-2,tile=4x1", "-frames:v", "1", str(out)])
        shots.append(out.name)
    level = loudness(video)
    report = {
        "video": str(video.relative_to(root)),
        "duration": round(duration, 2),
        "width": next((s["width"] for s in info["streams"] if s.get("codec_type") == "video"), None),
        "height": next((s["height"] for s in info["streams"] if s.get("codec_type") == "video"), None),
        "lufs": level["lufs"],
        "peak": level["peak"],
        "word_match": round(ratio, 3),
        "diff_sample": diff[:40],
        "cut_sheets": shots,
    }
    write_json(sheet_dir / "report.json", report)
    emit(report)
    if ratio < 0.85:
        print("CẢNH BÁO: lời nghe lại khớp dưới 85%: mở diff_sample và các tấm cut_*.png để tìm chỗ mất chữ.")


def cmd_metadata(args: argparse.Namespace) -> None:
    settings = load_settings()
    root, project = load_project(args.project)
    _, cfg = channel(settings, project["channel"])
    path = root / "output" / "metadata.json"
    limits = {"facebook-reels": {"title": 255, "caption": 2200}, "tiktok": {"title": 0, "caption": 2200},
              "youtube-shorts": {"title": 100, "caption": 5000}, "instagram-reels": {"title": 0, "caption": 2200}}
    if args.action == "init":
        if path.exists():
            die(f"{path} đã có; sửa trực tiếp hoặc xoá đi rồi init lại")
        write_json(path, {"video": project["output"], "channel": project["channel"], "platforms": {
            p: {"title": "", "caption": "", "hashtags": [], "first_comment": ""} for p in cfg.get("platforms", [])}})
        print(path)
        return
    data = read_json(path)
    problems = []
    for name, block in data.get("platforms", {}).items():
        limit = limits.get(name, {"title": 100, "caption": 2200})
        if limit["title"] and not block.get("title"):
            problems.append(f"{name}: thiếu title")
        if limit["title"] and len(block.get("title", "")) > limit["title"]:
            problems.append(f"{name}: title dài quá {limit['title']} ký tự")
        if len(block.get("caption", "")) < 120:
            problems.append(f"{name}: caption ngắn quá (cần ≥ 120 ký tự, có tóm tắt + kêu gọi)")
        if len(block.get("caption", "")) > limit["caption"]:
            problems.append(f"{name}: caption dài quá {limit['caption']} ký tự")
        if not 3 <= len(block.get("hashtags", [])) <= 8:
            problems.append(f"{name}: cần 3–8 hashtag")
        for word in cfg.get("avoid", []):
            if word.lower() in json.dumps(block, ensure_ascii=False).lower():
                problems.append(f"{name}: có từ cấm '{word}'")
    emit({"problems": problems})


def tool_version(command: list[str]) -> str | None:
    try:
        result = subprocess.run(command, capture_output=True, timeout=30)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    text = (result.stdout or result.stderr).decode("utf-8", "replace").strip().splitlines()
    return text[0][:80] if text and result.returncode == 0 else None


def cmd_check(args: argparse.Namespace) -> None:
    problems, report = [], {}
    try:
        settings = load_settings()
    except SystemExit:
        settings = {}
        problems.append("thiếu settings.json")
    for name, command in {"ffmpeg": ["ffmpeg", "-version"], "ffprobe": ["ffprobe", "-version"], "node": ["node", "--version"],
                          "yt-dlp": ["yt-dlp", "--version"], "ssh": ["ssh", "-V"]}.items():
        report[name] = tool_version(command)
        if report[name] is None and name != "ssh":
            problems.append(f"thiếu {name}")
    python = asr_python(settings)
    report["asr_python"] = str(python) if python.exists() else None
    if python.exists():
        report["faster_whisper"] = tool_version([str(python), "-c", "import faster_whisper;print(faster_whisper.__version__)"])
        if not report["faster_whisper"]:
            problems.append("venv ASR thiếu faster-whisper: chạy setup-asr")
    else:
        problems.append("chưa có venv ASR: chạy setup-asr --python <python.exe 3.10–3.13>")
    for font in ("lexend-vietnamese.woff2", "lexend-latin.woff2"):
        if not (SKILL / "assets" / "fonts" / font).exists():
            problems.append(f"thiếu font {font}")
    if settings:
        for alias, cfg in (settings.get("channels") or {}).items():
            for key in ("label", "brand", "cta"):
                if not cfg.get(key):
                    problems.append(f"kênh {alias}: thiếu {key}")
            logo = (cfg.get("brand") or {}).get("logo")
            if logo and not (SKILL / logo).exists() and not Path(logo).exists():
                problems.append(f"kênh {alias}: không thấy logo {logo}")
    if args.online and settings:
        try:
            report["vieneu"] = {name: vieneu_balance(settings, key) for name, key in vieneu_keys(settings)}
        except SystemExit:
            problems.append("không gọi được VieNeu")
        cfg = settings.get("vps") or {}
        if cfg.get("host"):
            res = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", cfg["host"],
                                  "node --version; ffmpeg -version | head -1; df -BG --output=avail / | tail -1"],
                                 capture_output=True, timeout=40)
            lines = res.stdout.decode("utf-8", "replace").split()
            report["vps"] = " ".join(lines) if res.returncode == 0 else None
            if res.returncode != 0:
                problems.append("không SSH được VPS (sẽ render trên máy này)")
            elif lines and lines[-1].rstrip("G").isdigit() and int(lines[-1].rstrip("G")) < (cfg.get("min_free_gb") or 3):
                problems.append(f"VPS sắp đầy ổ: còn {lines[-1]}")
    emit({"report": report, "problems": problems})


def main() -> None:
    parser = argparse.ArgumentParser(description="Footage thô → video kiểu Khánh Hùng")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check")
    p.add_argument("--online", action="store_true")
    p.set_defaults(run=cmd_check)
    sub.add_parser("channels").set_defaults(run=cmd_channels)
    p = sub.add_parser("setup-asr")
    p.add_argument("--python")
    p.set_defaults(run=cmd_setup_asr)

    p = sub.add_parser("init")
    p.add_argument("name")
    p.add_argument("--channel")
    p.add_argument("--autopilot", action="store_true")
    p.set_defaults(run=cmd_init)
    p = sub.add_parser("fetch")
    p.add_argument("url")
    p.add_argument("--project", required=True)
    p.add_argument("--ref", action="store_true", help="video mẫu (vào ref/) thay vì footage nguồn")
    p.add_argument("--name")
    p.set_defaults(run=cmd_fetch)
    p = sub.add_parser("add")
    p.add_argument("files", nargs="+")
    p.add_argument("--project", required=True)
    p.add_argument("--ref", action="store_true")
    p.set_defaults(run=cmd_add)
    p = sub.add_parser("probe")
    p.add_argument("--project", required=True)
    p.set_defaults(run=cmd_probe)
    p = sub.add_parser("study")
    p.add_argument("--project", required=True)
    p.add_argument("--no-asr", action="store_true")
    p.set_defaults(run=cmd_study)

    p = sub.add_parser("transcribe")
    p.add_argument("--project", required=True)
    p.add_argument("--clips")
    p.add_argument("--force", action="store_true")
    p.set_defaults(run=cmd_transcribe)
    p = sub.add_parser("takes")
    p.add_argument("--project", required=True)
    p.add_argument("--gap", type=float, default=0.5)
    p.set_defaults(run=cmd_takes)
    p = sub.add_parser("sheet")
    p.add_argument("--project", required=True)
    p.add_argument("--clip")
    p.add_argument("--file")
    p.add_argument("--cut", action="store_true")
    p.add_argument("--start", type=float)
    p.add_argument("--end", type=float)
    p.add_argument("--n", type=int, default=8)
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--width", type=int, default=270)
    p.add_argument("--out")
    p.set_defaults(run=cmd_sheet)

    p = sub.add_parser("cut")
    p.add_argument("--project", required=True)
    p.add_argument("--edl")
    p.set_defaults(run=cmd_cut)
    p = sub.add_parser("captions")
    p.add_argument("--project", required=True)
    p.add_argument("--max-words", type=int, default=6)
    p.add_argument("--max-chars", type=int, default=28)
    p.add_argument("--keep-fillers", action="store_true", help="giữ {ờ}/{à} trong phụ đề (mặc định bỏ)")
    p.add_argument("--sentence-case", action="store_true", help="viết hoa chữ đầu mỗi cụm")
    p.set_defaults(run=cmd_captions)

    p = sub.add_parser("voice")
    p.add_argument("action", choices=["balance", "list", "tts"])
    p.add_argument("--project")
    p.add_argument("--channel")
    p.add_argument("--text")
    p.add_argument("--out")
    p.add_argument("--voice")
    p.add_argument("--speed", type=float)
    p.add_argument("--search")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(run=cmd_voice)

    p = sub.add_parser("vps")
    p.add_argument("action", choices=["push", "run", "pull"])
    p.add_argument("--project", required=True)
    p.add_argument("command", nargs="*", help="run: lệnh chạy trong thư mục dự án trên VPS; pull: các đường dẫn tương đối")
    p.set_defaults(run=lambda a: cmd_vps(argparse.Namespace(**{**vars(a), "paths": a.command})))

    p = sub.add_parser("loudness")
    p.add_argument("input")
    p.add_argument("--out")
    p.add_argument("--target", type=float, default=-14.0)
    p.set_defaults(run=cmd_loudness)
    p = sub.add_parser("verify")
    p.add_argument("--project", required=True)
    p.add_argument("--video")
    p.add_argument("--max-cuts", type=int, default=40)
    p.set_defaults(run=cmd_verify)
    p = sub.add_parser("metadata")
    p.add_argument("action", choices=["init", "check"])
    p.add_argument("--project", required=True)
    p.set_defaults(run=cmd_metadata)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
