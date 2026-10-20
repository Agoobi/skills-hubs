#!/usr/bin/env bash
# Render trên VPS để máy Khang không lag. Chạy từ thư mục dự án:  bash render_vps.sh
# - tmux: lệnh render chết theo phiên SSH nếu chỉ dùng nohup/& ("render_cancelled_parent_exited").
# - HF_CAPTURE_PARALLEL_STREAM=true: nhiều worker mà KHÔNG ghi từng khung ra đĩa (7 phút ~ 27 GB nếu ghi đĩa).
# - Video 7 phút mất ~28 phút với 3 worker trên VPS 3 nhân.
set -euo pipefail
VPS=${VPS:-root@103.78.1.33}
NAME=$(basename "$PWD")
python pack.py
scp -o BatchMode=yes "../$NAME-pack.tgz" "$VPS:/root/"
ssh -o BatchMode=yes "$VPS" "rm -rf /root/hfv/$NAME && mkdir -p /root/hfv/$NAME && tar xzf /root/$NAME-pack.tgz -C /root/hfv/$NAME && tmux kill-session -t hfr 2>/dev/null; tmux new-session -d -s hfr 'cd /root/hfv/$NAME && HF_CAPTURE_PARALLEL_STREAM=true npx --yes hyperframes render -o renders/$NAME.mp4 --workers 3 2>&1 | tee render.log'"
echo "đang render trong tmux 'hfr' trên $VPS. Xong thì: bash qc_vps.sh"
