# -*- coding: utf-8 -*-
# VÍ DỤ cảnh (h): một ý lớn mỗi câu. Mọi id/class trong file này mang tiền tố của cảnh (h-) để không rò sang cảnh khác.
sc = S["h"]
t0, L = sc["start"], sc["dur"]
body = '<div class="h-big" id="h-a"><b>1</b><span>câu lệnh</span></div><div class="h-dot tdot" id="h-d"></div>'
section("sc-h", t0, L, body, cls="scn", z=20)
rise("#h-a", t0 + 0.2, y=40, d=0.6)
setp("#h-d", {"x": 1200, "y": 540, "opacity": 0})
fade("#h-d", A("h", 1, "AI agent"), 0.3)
to("#h-d", {"x": 1700}, A("h", 1, "quy trình"), 0.8, "power2.inOut")
out("#sc-h", t0 + L - 0.3, 0.3)
subtitles(sc)
