# -*- coding: utf-8 -*-
"""Gói đúng những file index.html tham chiếu (không kèm bản quay thô) thành ../<tên-dự-án>-pack.tgz để đưa lên VPS."""
import re
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
h = (ROOT / "index.html").read_text(encoding="utf-8")
refs = set(re.findall(r'(?:src|href)="([^"#?]+)"', h)) | set(re.findall(r"url\(['\"]?([^'\")]+)['\"]?\)", h))
local = [r for r in refs if not r.startswith(("http", "data:"))]
missing = sorted(r for r in local if not (ROOT / r).is_file())
if missing:
    raise SystemExit(f"thiếu file: {missing}")
out = ROOT.parent / f"{ROOT.name}-pack.tgz"
with tarfile.open(out, "w:gz") as t:
    for f in ["index.html", "project.json", *sorted(local)]:
        if (ROOT / f).is_file():
            t.add(ROOT / f, arcname=f)
print(out, len(local), "file")
