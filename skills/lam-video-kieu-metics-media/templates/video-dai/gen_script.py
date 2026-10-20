# -*- coding: utf-8 -*-
"""Xuất kich-ban-loi-doc.md từ story.py (mốc thời gian theo giọng thật nếu đã thu). Chạy lại sau mỗi lần đổi lời."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from story import TITLE, build  # noqa: E402

SC, TOTAL = build()


def mmss(x):
    return f"{int(x // 60)}:{int(x % 60):02d}"


md = [f"# {TITLE}\n", f"Tổng thời lượng {mmss(TOTAL)} ({TOTAL:.0f} giây), {len(SC)} cảnh. Mỗi gạch đầu dòng là một câu đọc.\n"]
for n, s in enumerate(SC, 1):
    head = f"**{mmss(s['start'])}–{mmss(s['start'] + s['dur'])} · cảnh {n} · {s['id']}** ({s['kind']})"
    md.append(head + (f": {s['title']}" if s.get("title") else ""))
    md += [f"- {b['text']}" for b in s["bt"]] + [""]
(ROOT / "kich-ban-loi-doc.md").write_text("\n".join(md), encoding="utf-8")
print("kich-ban-loi-doc.md", mmss(TOTAL))
