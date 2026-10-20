#!/usr/bin/env bash
# Kiểm video đã render trên VPS rồi tải về output/:  khung đen, độ dài, âm lượng, đoạn lặng dài.
set -euo pipefail
VPS=${VPS:-root@103.78.1.33}
NAME=$(basename "$PWD")
ssh -o BatchMode=yes "$VPS" "cd /root/hfv/$NAME && grep -aE 'Render complete|Render failed' render.log | tail -1 && f=renders/$NAME.mp4 &&
 ffprobe -v error -show_entries stream=codec_type,width,height,r_frame_rate,duration -of csv=p=0 \$f &&
 echo '--- khung đen (>=0.1s):' && ffmpeg -hide_banner -nostats -i \$f -vf blackdetect=d=0.1:pix_th=0.12 -an -f null - 2>&1 | grep -a black_start || echo 'không có' ;
 echo '--- âm lượng:' && ffmpeg -hide_banner -nostats -i \$f -af volumedetect -vn -f null - 2>&1 | grep -aE 'mean_volume|max_volume' ;
 echo '--- lặng > 3s (thẻ chương, đoạn kết là bình thường):' && ffmpeg -hide_banner -nostats -i \$f -af silencedetect=n=-45dB:d=3 -vn -f null - 2>&1 | grep -aE 'silence_start' || true"
mkdir -p output && scp -o BatchMode=yes "$VPS:/root/hfv/$NAME/renders/$NAME.mp4" "output/$NAME.mp4" && ls -la "output/$NAME.mp4"
