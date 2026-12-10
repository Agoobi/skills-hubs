"""Config-driven 2-step seamless asset generator (Anchor -> I2I Keyframes -> I2V Clips).

Usage:
  py -3.13 -X utf8 scripts/gen_assets.py <project.json> --stage anchor
  py -3.13 -X utf8 scripts/gen_assets.py <project.json> --stage keyframes [--workers 4]
  py -3.13 -X utf8 scripts/gen_assets.py <project.json> --stage videos [--workers 2]
  py -3.13 -X utf8 scripts/gen_assets.py <project.json> --stage all

Resume-safe: saves file_ids to <project_dir>/raw-clips/manifest.json after each asset.
"""
import argparse
import concurrent.futures
import json
import pathlib
import sys
import threading

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import muse_client


def load_manifest(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_manifest(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project", help="Path to project.json")
    ap.add_argument("--stage", choices=["anchor", "keyframes", "videos", "all"], default="all")
    ap.add_argument("--workers", type=int, default=0, help="Override concurrent workers (default: 4 images, 2 videos)")
    args = ap.parse_args()

    proj_path = pathlib.Path(args.project).resolve()
    proj = json.loads(proj_path.read_text(encoding="utf-8"))
    out_dir = proj_path.parent / "raw-clips"
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    manifest = load_manifest(manifest_path)
    lock = threading.Lock()
    aspect = proj.get("aspect_ratio", "9:16")

    # 1. Master Anchor Image
    if args.stage in ("anchor", "all"):
        anchor_dst = out_dir / "00_anchor.png"
        if "anchor" in manifest and anchor_dst.exists() and anchor_dst.stat().st_size > 20_000:
            print(f"[SKIP] anchor already exists ({manifest['anchor']['file_id']})")
        else:
            res = muse_client.generate_image(proj["anchor_prompt"], anchor_dst, aspect_ratio=aspect, label="anchor")
            manifest["anchor"] = res
            save_manifest(manifest_path, manifest)

    # 2. Locked-Identity Scene Keyframes (Image-to-Image from anchor)
    if args.stage in ("keyframes", "all"):
        anchor_id = manifest["anchor"]["file_id"]
        lock_prefix = proj.get("lock_prefix", "")
        img_workers = args.workers or 4

        def do_kf(shot):
            key = f"kf_{shot['id']}"
            dst = out_dir / f"{key}.png"
            if key in manifest and dst.exists() and dst.stat().st_size > 20_000:
                print(f"[SKIP] {key} ({manifest[key]['file_id']})", flush=True)
                return
            ref = anchor_id if shot.get("use_anchor", True) else None
            prefix = "" if shot.get("no_lock_prefix") else lock_prefix
            prompt = f"{prefix}{shot['keyframe_prompt']}"
            res = muse_client.generate_image(prompt, dst, reference_image=ref, aspect_ratio=aspect, label=key)
            with lock:
                manifest[key] = res
                save_manifest(manifest_path, manifest)

        with concurrent.futures.ThreadPoolExecutor(max_workers=img_workers) as ex:
            futs = [ex.submit(do_kf, sh) for sh in proj["shots"]]
            for f in concurrent.futures.as_completed(futs):
                f.result()

    # 3. Seamless Motion Clips (Image-to-Video from each shot's locked keyframe)
    if args.stage in ("videos", "all"):
        vid_workers = args.workers or 2
        video_shots = [sh for sh in proj["shots"] if sh.get("kind", "video") == "video"]

        def do_vid(shot):
            key = f"clip_{shot['id']}"
            kf_key = f"kf_{shot['id']}"
            dst = out_dir / f"{key}.mp4"
            if key in manifest and dst.exists() and dst.stat().st_size > 100_000:
                print(f"[SKIP] {key} ({manifest[key]['file_id']})", flush=True)
                return
            ref_id = manifest[kf_key]["file_id"]
            dur = int(shot.get("gen_duration", 5))
            res = muse_client.generate_video(
                prompt=shot["video_prompt"],
                dst_mp4=dst,
                reference_image=ref_id,
                aspect_ratio=aspect,
                duration=dur,
                label=key,
            )
            with lock:
                manifest[key] = res
                save_manifest(manifest_path, manifest)

        with concurrent.futures.ThreadPoolExecutor(max_workers=vid_workers) as ex:
            futs = [ex.submit(do_vid, sh) for sh in video_shots]
            for f in concurrent.futures.as_completed(futs):
                f.result()

    print(f"DONE stage={args.stage}. Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
