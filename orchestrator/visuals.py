"""Magic Hour visuals: ingest what the producer generated through the Magic Hour MCP.

The MCP calls happen in the Claude session (they are not reachable from Python). The
producer records every call in assets/magic_hour/requests.json; this module downloads,
verifies and normalises the results, enforces the credit budget, wires them into the
storyboard and writes the project's asset manifest. Nothing here invents a visual: a
media_card without a verified Magic Hour image fails the stage.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import requests
from PIL import Image

from .core import (Manifest, PipelineError, ffprobe_json, load_config, media_duration, now_iso, read_json,
                   retry, run, sha256, write_json)

W, H = 1600, 900          # media card frame (16:9)


def _download(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        return

    def go():
        with requests.get(url, stream=True, timeout=120) as r:
            r.raise_for_status()
            tmp = dest.with_suffix(dest.suffix + ".part")
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(1 << 16):
                    f.write(chunk)
            tmp.replace(dest)
    retry(go, load_config()["retries"]["network"], f"download {dest.name}")


def _cover(im: Image.Image) -> Image.Image:
    im = im.convert("RGB")
    r = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((x, y, x + W, y + H))


def _check_image(p: Path) -> dict:
    with Image.open(p) as im:
        w, h = im.size
        a = np.asarray(im.convert("L"), dtype=np.float32)
    if w < 512 or h < 288:
        raise PipelineError(f"{p.name}: image too small ({w}x{h})")
    if a.std() < 10:
        raise PipelineError(f"{p.name}: image is blank or nearly flat (std {a.std():.1f})")
    return {"width": w, "height": h, "luma_std": round(float(a.std()), 1)}


def _check_video(p: Path) -> dict:
    info = ffprobe_json(p)
    vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    if not vs:
        raise PipelineError(f"{p.name}: no video stream")
    dur = float(info.get("format", {}).get("duration") or 0)
    if dur < 1.5:
        raise PipelineError(f"{p.name}: clip too short ({dur:.1f}s)")
    r = run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "null", "-"], check=False)
    if r.returncode != 0 or (r.stderr or "").strip():
        raise PipelineError(f"{p.name}: decode errors: {(r.stderr or '')[:300]}")
    return {"width": vs[0].get("width"), "height": vs[0].get("height"), "duration": round(dur, 2),
            "codec": vs[0].get("codec_name")}


def _normalise_video(src: Path, dst: Path) -> None:
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps=30,format=yuv420p"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-an", "-vf", vf, "-c:v", "libx264", "-preset", "slow",
         "-crf", "17", "-movflags", "+faststart", str(dst)])


def _frame(src: Path, dst: Path, last: bool) -> None:
    args = ["ffmpeg", "-y", "-v", "error"] + (["-sseof", "-0.12"] if last else []) + ["-i", str(src), "-frames:v", "1", str(dst)]
    run(args)


def ingest(m: Manifest) -> dict:
    m.require("storyboard")
    cfg = load_config()["magic_hour"]
    d = m.dir
    mh = d / "assets" / "magic_hour"
    req_p = mh / "requests.json"
    if not req_p.exists():
        raise PipelineError("assets/magic_hour/requests.json missing: record every Magic Hour generation there first")
    req = read_json(req_p)
    items = req.get("items", [])
    sb_p = d / "storyboard" / "storyboard.json"
    sb = read_json(sb_p)
    cards = [s for s in sb["scenes"] if s.get("type") == "media_card"]
    if not cards:
        raise PipelineError("storyboard has no media_card scenes")

    spent = sum(float(it.get("credits_charged") or 0) for it in items)
    if spent > cfg["max_credits_per_video"]:
        raise PipelineError(f"Magic Hour credits {spent} exceed the per-video cap {cfg['max_credits_per_video']}")
    before, after = (req.get("account_before") or {}).get("credits"), (req.get("account_after") or {}).get("credits")
    warnings = []
    if before is not None and after is not None and abs((before - after) - spent) > 0.5:
        warnings.append(f"account delta {before - after} differs from recorded credits_charged {spent}")

    hf_assets = d / "hf" / "assets"
    hf_assets.mkdir(parents=True, exist_ok=True)
    records = []
    for s in cards:
        sid = s["id"]
        imgs = [it for it in items if it.get("scene_id") == sid and it.get("kind") == "image" and it.get("download_url")]
        vids = [it for it in items if it.get("scene_id") == sid and it.get("kind") == "video" and it.get("download_url")]
        chosen = [it for it in imgs if it.get("selected")] or imgs[-1:]
        if not chosen:
            raise PipelineError(f"{sid}: no Magic Hour image recorded for this media_card")
        it = chosen[0]
        raw = mh / f"raw_{sid}_image{Path(it['download_url'].split('?')[0]).suffix or '.png'}"
        _download(it["download_url"], raw)
        meta_raw = _check_image(raw)
        img = mh / f"mh_{sid}.png"
        with Image.open(raw) as im:
            _cover(im).save(img, optimize=True)
        media = {"image": f"assets/mh_{sid}.png"}
        rec = {"scene_id": sid, "kind": "image", "file": str(img.relative_to(d)), "sha256": sha256(img),
               "source": "Magic Hour MCP generate_image", "project_id": it.get("project_id"), "model": it.get("model"),
               "prompt": it.get("prompt"), "credits_charged": it.get("credits_charged"), "raw": meta_raw,
               "licence": "Magic Hour output; commercial use requires a paid Magic Hour plan or credit pack"}
        records.append(rec)
        shutil.copy2(img, hf_assets / img.name)
        if vids:
            v = vids[-1]
            vraw = mh / f"raw_{sid}_video.mp4"
            _download(v["download_url"], vraw)
            meta_v = _check_video(vraw)
            vid = mh / f"mh_{sid}.mp4"
            _normalise_video(vraw, vid)
            first, last = mh / f"mh_{sid}_first.png", mh / f"mh_{sid}_last.png"
            _frame(vid, first, last=False)
            _frame(vid, last, last=True)
            for p in (vid, first, last):
                shutil.copy2(p, hf_assets / p.name)
            media.update({"video": f"assets/{vid.name}", "first": f"assets/{first.name}", "last": f"assets/{last.name}",
                          "video_duration": round(media_duration(vid), 3)})
            records.append({"scene_id": sid, "kind": "video", "file": str(vid.relative_to(d)), "sha256": sha256(vid),
                            "source": "Magic Hour MCP create_video_from_image", "project_id": v.get("project_id"),
                            "model": v.get("model"), "prompt": v.get("prompt"), "credits_charged": v.get("credits_charged"),
                            "raw": meta_v, "licence": rec["licence"]})
        s.setdefault("params", {})["media"] = media
    write_json(sb_p, sb)
    manifest = {"generated_at": now_iso(), "engine": "magic_hour_mcp", "credits_spent": spent,
                "account_before": req.get("account_before"), "account_after": req.get("account_after"),
                "assets": records, "warnings": warnings,
                "brand": {"logo_original": "assets/images/Logo/skills scholar.jpeg",
                          "logo_derived": "assets/images/Logo/derived/skillscholar_logo_3x.png"}}
    write_json(d / "assets" / "asset_manifest.json", manifest)
    return manifest
