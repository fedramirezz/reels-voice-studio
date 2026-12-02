"""Pilot pipeline built on github.com/Anil-matcha/zack-d-films-ai-video-generator (MuAPI):
character sheets (nano-banana-2) -> keyframes (nano-banana-2, sheets as references) -> motion clips
(veo3.1-fast-image-to-video) -> our edit: clips trimmed to the voiceover's line timing, ElevenLabs
Ryan voiceover, SFX, music bed and captions (compose.py).  ElevenLabs is used for the voice only.

    export MUAPI_API_KEY=...        # or a Network secret for api.muapi.ai (header x-api-key)
    python zackd/run.py pilot1_sneeze                 # all stages; finished files are skipped
    python zackd/run.py pilot1_sneeze --stage keyframes   # stop after keyframes to review the look
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
ANIM = HERE.parent
sys.path.insert(0, str(ANIM))
BASE = "https://api.muapi.ai/api/v1"
STYLE = ("in Zack D 3D stylized animation render style, smooth plasticine clay shader with subsurface scattering, "
         "glossy specular highlights, dramatic studio key light, vibrant rim light, soft ambient occlusion, "
         "extreme close-up 85mm lens, shallow depth of field, dark clean studio background. "
         "Not photorealistic, not 2D, no text, no captions, no watermark.")


def headers(json_body=True):
    h = {"Content-Type": "application/json"} if json_body else {}
    key = os.environ.get("MUAPI_API_KEY") or os.environ.get("MUAPI_KEY")
    if key:
        h["x-api-key"] = key  # otherwise the environment's network secret adds it
    return h


def submit(endpoint, payload, max_wait=900):
    r = requests.post(f"{BASE}/{endpoint}", headers=headers(), json=payload, timeout=60)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(f"{endpoint}: HTTP {r.status_code} {r.text[:300]}")
    d = r.json()
    rid = d.get("request_id") or d.get("id")
    deadline = time.time() + max_wait
    while rid and time.time() < deadline:
        time.sleep(5)
        p = requests.get(f"{BASE}/predictions/{rid}/result", headers=headers(False), timeout=30)
        if p.status_code != 200:
            continue
        d = p.json()
        st = d.get("status")
        if st in ("completed", "succeeded"):
            break
        if st == "failed":
            raise RuntimeError(f"{endpoint} failed: {d.get('error')}")
    out = d.get("outputs") or d.get("output") or d.get("url")
    out = out[0] if isinstance(out, list) else out
    if not out or not str(out).startswith("http"):
        raise RuntimeError(f"{endpoint}: no output ({str(d)[:300]})")
    return str(out)


def upload(path: Path):
    with open(path, "rb") as f:
        r = requests.post(f"{BASE}/upload_file", headers=headers(False), files={"file": (path.name, f)}, timeout=180)
    r.raise_for_status()
    d = r.json()
    return d.get("url") or d.get("file_url") or d.get("output")


def download(url, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=300) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for c in r.iter_content(1 << 16):
                f.write(c)


def image(prompt, aspect, refs=()):
    if refs:  # reference-guided generation; fall back to text-only if the edit endpoint refuses
        try:
            return submit("nano-banana-2-edit", {"prompt": prompt, "images_list": list(refs), "aspect_ratio": aspect})
        except RuntimeError as e:
            print("  ! reference edit failed, text-only:", e)
    try:
        return submit("nano-banana-2", {"prompt": prompt, "aspect_ratio": aspect})
    except RuntimeError as e:
        print("  ! nano-banana-2 failed, flux-dev:", e)
        return submit("flux-dev", {"prompt": prompt, "aspect_ratio": aspect})


def stage_sheets(proj, data):
    urls = {}
    for name, prompt in data["character_sheet_prompts"].items():
        out = proj / "characters" / f"{name}.png"
        if not out.exists():
            print("[sheet]", name)
            download(image(prompt, "16:9"), out)
        urls[name] = upload(out)
    return urls


def stage_keyframes(proj, data, sheet_urls):
    for b in data["beats"]:
        for s in b["shots"]:
            out = proj / "keyframes" / f"{s['shot_id']}.png"
            if out.exists():
                continue
            print("[keyframe]", s["shot_id"])
            refs = [sheet_urls[r] for r in s.get("character_refs", []) if r in sheet_urls]
            download(image(f"{s['scene_description']}, {STYLE}", data["aspect_ratio"], refs), out)


def stage_clips(proj, data):
    for b in data["beats"]:
        for s in b["shots"]:
            out = proj / "clips" / f"{s['shot_id']}.mp4"
            if out.exists():
                continue
            print("[clip]", s["shot_id"])
            payload = {"image_url": upload(proj / "keyframes" / f"{s['shot_id']}.png"),
                       "prompt": f"Smooth stylized 3D animation, camera {s['camera_move'].replace('_', ' ')}. "
                                 f"{s['motion_prompt']}. Keep the clay 3D render style. No speech, no text.",
                       "aspect_ratio": "9:16", "resolution": "720p"}
            try:
                url = submit("veo3.1-fast-image-to-video", payload)
            except RuntimeError as e:
                print("  ! fast model failed, veo3.1-image-to-video:", e)
                url = submit("veo3.1-image-to-video", payload)
            download(url, out)


def stage_assemble(proj, data, episode):
    import compose  # noqa: E402  (our edit: voice, SFX, bed, captions)
    W, H, FPS = compose.W, compose.H, compose.FPS
    parts = []
    for i, b in enumerate(data["beats"]):
        s = b["shots"][0]
        clip = proj / "clips" / f"{s['shot_id']}.mp4"
        frames = round(s["duration_sec"] * FPS)
        part = proj / "edit" / f"{i + 1:02d}.mp4"
        part.parent.mkdir(exist_ok=True)
        # repo's impact zoom: a slow push to 110% on zoom_impact shots; otherwise just cover-fit to 9:16
        z = f"zoompan=z='1+0.10*on/{frames}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={W}x{H}:fps={FPS}," if s["zoom_impact"] else ""
        vf = (f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},{z}"
              f"tpad=stop_mode=clone:stop_duration=10,format=yuv420p")
        compose.run(["ffmpeg", "-v", "error", "-y", "-i", clip, "-an", "-vf", vf, "-frames:v", frames,
                     "-c:v", "libx264", "-crf", "16", "-preset", "medium", part])
        parts.append(part)
    lst = proj / "edit" / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    pic = proj / "edit" / "_picture.mp4"
    compose.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", pic])
    compose.finish(episode, pic, proj)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--stage", choices=["sheets", "keyframes", "clips", "assemble"], default="assemble",
                    help="run up to and including this stage")
    a = ap.parse_args()
    proj = HERE / a.episode
    data = json.loads((proj / "beats.json").read_text())
    order = ["sheets", "keyframes", "clips", "assemble"]
    last = order.index(a.stage)
    have_clips = all((proj / "clips" / f"{b['shots'][0]['shot_id']}.mp4").exists() for b in data["beats"])
    if not have_clips:
        urls = stage_sheets(proj, data)
        if last >= 1:
            stage_keyframes(proj, data, urls)
        if last >= 2:
            stage_clips(proj, data)
    if last >= 3:
        stage_assemble(proj, data, a.episode)


if __name__ == "__main__":
    main()
