"""Tighten single-take VieNeu voiceover, compute exact scene beat timings (timings.json),
and mix broadcast-ready audio (voice + sidechain-ducked BGM + rotating transition SFX)
normalized to -15 LUFS / -1.0 dBTP.

Usage:
  py -3.13 -X utf8 scripts/prep_audio.py <project.json>
"""
import argparse
import json
import pathlib
import re
import subprocess


def probe_dur(path):
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)]
        ).decode().strip()
    )


def detect_sentence_segments(raw_audio, expected_count, min_gap=0.42, noise_db=-32):
    """Find major sentence breaks (from newline pauses in VieNeu single-take TTS)."""
    dur = probe_dur(raw_audio)
    stderr = subprocess.run(
        ["ffmpeg", "-i", str(raw_audio), "-af", f"silencedetect=noise={noise_db}dB:d={min_gap}", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", stderr)]
    segs = []
    cur = 0.0
    for i, s in enumerate(starts):
        if s > cur + 0.08:
            segs.append((cur, s))
        cur = ends[i] if i < len(ends) else dur
    if cur < dur - 0.08:
        segs.append((cur, dur))
    if len(segs) != expected_count:
        raise RuntimeError(
            f"Detected {len(segs)} speech segments in {raw_audio}, expected {expected_count}. "
            f"Adjust audio.min_gap_detect or provide audio.raw_segs explicitly in project.json. Found: {segs}"
        )
    return segs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project", help="Path to project.json")
    args = ap.parse_args()

    proj_path = pathlib.Path(args.project).resolve()
    proj = json.loads(proj_path.read_text(encoding="utf-8"))
    base_dir = proj_path.parent
    aud_cfg = proj["audio"]
    aud_dir = base_dir / "audio"
    aud_dir.mkdir(parents=True, exist_ok=True)

    raw_voice = base_dir / aud_cfg["voice_raw"]
    expected = len(proj["beats"])
    raw_segs = aud_cfg.get("raw_segs")
    if not raw_segs:
        raw_segs = detect_sentence_segments(
            raw_voice, expected,
            min_gap=float(aud_cfg.get("min_gap_detect", 0.44)),
            noise_db=int(aud_cfg.get("silence_db", -32)),
        )

    tempo = float(aud_cfg.get("tempo", 1.05))
    gap = float(aud_cfg.get("gap", 0.21))
    lead = float(aud_cfg.get("lead_in", 0.18))
    cta_hold = float(aud_cfg.get("cta_hold", 1.75))

    seg_wavs = []
    scenes = []
    t_cursor = lead

    for idx, (s, e) in enumerate(raw_segs, 1):
        seg_out = aud_dir / f"_seg_{idx}.wav"
        af = f"atrim=start={s:.4f}:end={e:.4f},asetpts=PTS-STARTPTS,atempo={tempo:.4f},highpass=f=75,afade=t=in:st=0:d=0.015"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_voice), "-af", af, "-ar", "48000", "-ac", "2", str(seg_out)], check=True)
        seg_dur = probe_dur(seg_out)
        seg_clean = aud_dir / f"_seg_{idx}_clean.wav"
        fo_st = max(0.0, seg_dur - 0.025)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(seg_out), "-af", f"afade=t=out:st={fo_st:.4f}:d=0.025", "-ar", "48000", "-ac", "2", str(seg_clean)], check=True)
        seg_wavs.append((t_cursor, seg_clean))
        scenes.append({
            "scene": idx,
            "speech_start": round(t_cursor, 3),
            "speech_end": round(t_cursor + seg_dur, 3),
            "speech_dur": round(seg_dur, 3),
        })
        t_cursor = t_cursor + seg_dur + gap

    total_dur = round(scenes[-1]["speech_end"] + cta_hold, 2)
    for i, sc in enumerate(scenes):
        sc["start"] = 0.0 if i == 0 else round((scenes[i - 1]["speech_end"] + sc["speech_start"]) / 2.0, 3)
        sc["end"] = total_dur if i == len(scenes) - 1 else round((sc["speech_end"] + scenes[i + 1]["speech_start"]) / 2.0, 3)
        sc["duration"] = round(sc["end"] - sc["start"], 3)

    # Assemble continuous voice_clean.wav
    voice_clean = aud_dir / "voice_clean.wav"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", f"{total_dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    for _, w in seg_wavs:
        cmd += ["-i", str(w)]
    filters = []
    mix_inputs = ["[0:a]"]
    for i, (t_start, _) in enumerate(seg_wavs, 1):
        ms = int(round(t_start * 1000))
        filters.append(f"[{i}:a]adelay={ms}|{ms}[v{i}]")
        mix_inputs.append(f"[v{i}]")
    filters.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:normalize=0:duration=first,acompressor=threshold=-18dB:ratio=2.5:attack=8:release=120:makeup=2,alimiter=limit=0.92[vout]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "[vout]", "-ar", "48000", "-ac", "2", str(voice_clean)]
    subprocess.run(cmd, check=True)

    # Mix continuous BGM (sidechain-ducked under speech) + optional SFX
    bgm_rel = aud_cfg.get("bgm")
    sfx_events = []
    for ev in aud_cfg.get("sfx", []):
        sc_idx = int(ev["scene"]) - 1
        sf_path = pathlib.Path(ev["file"])
        if not sf_path.is_absolute():
            sf_path = base_dir / sf_path
        if sf_path.exists():
            t_ev = scenes[sc_idx]["start"] + float(ev.get("offset", 0.03))
            sfx_events.append((t_ev, sf_path, float(ev.get("vol", 0.15))))

    mix_raw = aud_dir / "_mix_raw.wav"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice_clean)]
    f_parts = []
    mix_labels = []
    next_in = 1

    if bgm_rel:
        bgm_path = pathlib.Path(bgm_rel)
        if not bgm_path.is_absolute():
            bgm_path = base_dir / bgm_path
        bgm_start = float(aud_cfg.get("bgm_start", 8.0))
        bgm_vol = float(aud_cfg.get("bgm_vol", 0.14))
        cmd += ["-ss", f"{bgm_start:.2f}", "-stream_loop", "-1", "-i", str(bgm_path)]
        fo_bgm = max(0.5, total_dur - 1.1)
        f_parts += [
            "[0:a]asplit=2[voice_main][voice_sc]",
            f"[1:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,volume={bgm_vol:.3f},afade=t=in:st=0:d=0.35,afade=t=out:st={fo_bgm:.3f}:d=1.05[bgm_base]",
            "[bgm_base][voice_sc]sidechaincompress=threshold=0.04:ratio=3.5:attack=25:release=320[bgm_ducked]",
        ]
        mix_labels += ["[voice_main]", "[bgm_ducked]"]
        next_in = 2
    else:
        mix_labels.append("[0:a]")

    for _, sf, _ in sfx_events:
        cmd += ["-i", str(sf)]
    for idx_s, (t_ev, _, vol) in enumerate(sfx_events, next_in):
        ms = int(round(t_ev * 1000))
        f_parts.append(f"[{idx_s}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:1.2,afade=t=out:st=0.85:d=0.35,volume={vol:.3f},adelay={ms}|{ms}[sfx{idx_s}]")
        mix_labels.append(f"[sfx{idx_s}]")

    if len(mix_labels) > 1:
        f_parts.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:normalize=0:duration=first[premix]")
        cmd += ["-filter_complex", ";".join(f_parts), "-map", "[premix]", "-t", f"{total_dur:.3f}", "-ar", "48000", "-ac", "2", str(mix_raw)]
    else:
        cmd += ["-t", f"{total_dur:.3f}", "-ar", "48000", "-ac", "2", str(mix_raw)]
    subprocess.run(cmd, check=True)

    mix_final = aud_dir / "mix_final.m4a"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mix_raw), "-af", "loudnorm=I=-15:TP=-1.0:LRA=8", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(mix_final)],
        check=True,
    )

    for p in aud_dir.glob("_*.wav"):
        p.unlink(missing_ok=True)

    timings = {
        "video_id": proj["id"],
        "total_duration": total_dur,
        "fps": 30,
        "total_frames": int(round(total_dur * 30)),
        "scenes": scenes,
    }
    (base_dir / "timings.json").write_text(json.dumps(timings, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[AUDIO OK] {proj['id']}: total={total_dur:.2f}s ({timings['total_frames']} frames)")
    for sc in scenes:
        print(f"  Scene {sc['scene']}: [{sc['start']:5.2f}s -> {sc['end']:5.2f}s] dur={sc['duration']:.2f}s")


if __name__ == "__main__":
    main()
