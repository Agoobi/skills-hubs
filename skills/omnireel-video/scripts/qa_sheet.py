"""Visual & technical QA audit for rendered OmniReel MP4s.
Extracts an 8-frame (4x2) contact sheet spanning all scenes plus ffprobe & ebur128 loudness check.

Usage:
  py -3.13 -X utf8 scripts/qa_sheet.py <final.mp4> <timings.json> [out_sheet.jpg]
"""
import argparse
import json
import pathlib
import re
import subprocess
import tempfile


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video", help="Final rendered MP4")
    ap.add_argument("timings", help="Path to timings.json")
    ap.add_argument("out", nargs="?", help="Output contact sheet JPG path")
    args = ap.parse_args()

    vid = pathlib.Path(args.video).resolve()
    timings = json.loads(pathlib.Path(args.timings).read_text(encoding="utf-8"))
    out_jpg = pathlib.Path(args.out).resolve() if args.out else vid.with_name(f"{vid.stem}_qa.jpg")
    sc = timings["scenes"]

    # Pick 8 representative timestamps covering Hook, Solution, Proof steps, Offer, CTA speech & CTA hold
    times = [
        sc[0]["start"] + sc[0]["duration"] * 0.45,
        sc[1]["start"] + sc[1]["duration"] * 0.45,
        sc[2]["start"] + sc[2]["duration"] * 0.45,
        sc[3]["start"] + sc[3]["duration"] * 0.35,
        sc[3]["start"] + sc[3]["duration"] * 0.72,
        sc[4]["start"] + sc[4]["duration"] * 0.45,
        sc[5]["start"] + sc[5]["duration"] * 0.45,
        sc[6]["end"] - 0.75,
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = pathlib.Path(tmp)
        frames = []
        for i, t in enumerate(times):
            p = tmp_dir / f"f{i}.jpg"
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(vid), "-frames:v", "1", "-vf", "scale=320:568", str(p)],
                check=True,
            )
            frames.append(str(p))
        cmd = ["ffmpeg", "-y", "-loglevel", "error"]
        for f in frames:
            cmd += ["-i", f]
        cmd += ["-filter_complex", "".join(f"[{i}:v]" for i in range(8)) + "concat=n=8:v=1:a=0,tile=4x2[out]", "-map", "[out]", "-frames:v", "1", str(out_jpg)]
        subprocess.run(cmd, check=True)

    info = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate",
        "-of", "compact", str(vid),
    ]).decode().strip()

    eb = subprocess.run(["ffmpeg", "-i", str(vid), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    i_m = re.findall(r"I:\s*([-\d.]+)\s*LUFS", eb)
    tp_m = re.findall(r"Peak:\s*([-\d.]+)\s*dBFS", eb)
    lufs = i_m[-1] if i_m else "?"
    peak = tp_m[-1] if tp_m else "?"

    print(f"=== QA REPORT: {vid.name} ===")
    print(f"Loudness: I={lufs} LUFS | TruePeak={peak} dBTP (target: -16..-14 LUFS, <= -1.0 dBTP)")
    print(info)
    print(f"Contact sheet: {out_jpg}")


if __name__ == "__main__":
    main()
