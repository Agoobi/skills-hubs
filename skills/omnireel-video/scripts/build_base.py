"""Normalize raw AI clips + CTA Ken Burns portrait to 1080x1920@30fps with unified color grade,
cut-on-action head trims, and motivated xfade transitions -> _work/base_seamless.mp4.

Usage:
  py -3.13 -X utf8 scripts/build_base.py <project.json>
"""
import argparse
import json
import pathlib
import subprocess


def probe_duration(path):
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)]
        ).decode().strip()
    )


def prepare_video_clip(src_mp4, dst_mp4, target_dur, grade_vf, trim_head=0.15):
    src_dur = probe_duration(src_mp4)
    usable = src_dur - trim_head
    if usable >= target_dur + 0.05:
        ss = trim_head
        pts_factor = 1.0
    elif src_dur >= target_dur + 0.02:
        ss = max(0.0, (src_dur - target_dur) * 0.35)
        pts_factor = 1.0
    else:
        ss = 0.0
        pts_factor = (target_dur + 0.08) / max(src_dur, 0.5)

    vf = [
        f"setpts={pts_factor:.5f}*PTS",
        "fps=30",
        "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos",
        "crop=1080:1920",
        "setsar=1",
    ]
    if grade_vf:
        vf.append(grade_vf)
    vf.append("format=yuv420p")

    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-ss", f"{ss:.3f}", "-i", str(src_mp4),
        "-t", f"{target_dur:.4f}", "-an",
        "-vf", ",".join(vf),
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", "30",
        str(dst_mp4),
    ], check=True)


def prepare_kenburns_clip(src_png, dst_mp4, target_dur, grade_vf, zoom_start=1.04, zoom_end=1.11, focus_y=0.35):
    frames = int(round(target_dur * 30)) + 2
    z_step = (zoom_end - zoom_start) / max(frames, 1)
    vf = [
        "scale=2160:3840:force_original_aspect_ratio=increase:flags=lanczos",
        "crop=2160:3840",
        f"zoompan=z='{zoom_start:.4f}+{z_step:.7f}*on':x='iw/2-(iw/zoom/2)':y='ih*{focus_y:.2f}-(ih/zoom*{focus_y:.2f})':d={frames}:s=1080x1920:fps=30",
        "setsar=1",
    ]
    if grade_vf:
        vf.append(grade_vf)
    vf.append("format=yuv420p")

    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-i", str(src_png),
        "-t", f"{target_dur:.4f}",
        "-vf", ",".join(vf),
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", "30",
        str(dst_mp4),
    ], check=True)


def stitch_xfade(clip_paths, clip_durs, transitions, out_mp4, total_dur):
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for p in clip_paths:
        cmd += ["-i", str(p)]
    filters = []
    cum_dur = clip_durs[0]
    prev = "[0:v]"
    for i in range(1, len(clip_paths)):
        tr_name, tr_dur = transitions[i - 1]
        offset = max(0.05, cum_dur - tr_dur)
        out_lbl = f"[v{i}]" if i < len(clip_paths) - 1 else "[vout]"
        filters.append(f"{prev}[{i}:v]xfade=transition={tr_name}:duration={tr_dur:.3f}:offset={offset:.3f}{out_lbl}")
        cum_dur = offset + clip_durs[i]
        prev = out_lbl

    cmd += [
        "-filter_complex", ";".join(filters),
        "-map", "[vout]", "-t", f"{total_dur:.4f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", "30",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    print(f"[BASE OK] {out_mp4} (target={total_dur:.2f}s, actual={probe_duration(out_mp4):.2f}s)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project", help="Path to project.json")
    args = ap.parse_args()

    proj_path = pathlib.Path(args.project).resolve()
    proj = json.loads(proj_path.read_text(encoding="utf-8"))
    base_dir = proj_path.parent
    raw_dir = base_dir / "raw-clips"
    work_dir = base_dir / "_work"
    work_dir.mkdir(exist_ok=True)
    timings = json.loads((base_dir / "timings.json").read_text(encoding="utf-8"))
    scenes = timings["scenes"]
    total_dur = timings["total_duration"]

    grades = proj.get("grades", {})
    default_grade = grades.get("main", "eq=contrast=1.03:brightness=0.01:saturation=1.04")
    shots = proj["shots"]

    # Map each shot to its slot duration (supports splitting one scene beat across 2+ rapid match-cut shots via weight)
    beat_groups = {}
    for sh in shots:
        beat_groups.setdefault(int(sh["scene"]), []).append(sh)

    slot_durs = []
    for sh in shots:
        sc = scenes[int(sh["scene"]) - 1]
        grp = beat_groups[int(sh["scene"])]
        total_w = sum(float(x.get("weight", 1.0)) for x in grp)
        slot_durs.append(round(sc["duration"] * float(sh.get("weight", 1.0)) / total_w, 3))

    transitions = []
    for i in range(1, len(shots)):
        tr = shots[i].get("transition_in") or proj.get("default_transition", ["dissolve", 0.24])
        transitions.append((tr[0], float(tr[1])))

    norm_paths = []
    norm_durs = []
    for i, sh in enumerate(shots):
        pad_pre = (transitions[i - 1][1] / 2.0) if i > 0 else 0.0
        pad_post = (transitions[i][1] / 2.0) if i < len(shots) - 1 else 0.10
        clip_len = round(slot_durs[i] + pad_pre + pad_post, 3)
        dst = work_dir / f"norm_{i:02d}.mp4"
        grade_key = sh.get("grade", "hook" if int(sh["scene"]) == 1 else "main")
        grade_vf = grades.get(grade_key, default_grade)
        kind = sh.get("kind", "video")
        if kind == "video":
            src = raw_dir / f"clip_{sh['id']}.mp4"
            prepare_video_clip(src, dst, clip_len, grade_vf, trim_head=float(sh.get("trim_head", 0.15)))
        else:
            src = raw_dir / f"kf_{sh['id']}.png"
            prepare_kenburns_clip(
                src, dst, clip_len, grade_vf,
                zoom_start=float(sh.get("zoom_start", 1.05)),
                zoom_end=float(sh.get("zoom_end", 1.12)),
                focus_y=float(sh.get("focus_y", 0.35)),
            )
        norm_paths.append(dst)
        norm_durs.append(clip_len)

    stitch_xfade(norm_paths, norm_durs, transitions, work_dir / "base_seamless.mp4", total_dur)


if __name__ == "__main__":
    main()
