"""Automated quality gate. Every check must pass; nothing is skipped. The upload stage refuses to run
unless qc_report.json passed for the exact file hash being uploaded."""
from __future__ import annotations

import re
from pathlib import Path

from PIL import Image

from .core import (Manifest, PipelineError, load_config, now_iso, read_json, run, sha256, video_cfg, write_json,
                   ffprobe_json)
from .render import layout_check
from .validate import validate_metadata, validate_research, validate_script, validate_storyboard


def _ck(checks: list, name: str, ok: bool, detail: str = "") -> None:
    checks.append({"check": name, "pass": bool(ok), "detail": detail})


def _filter_log(path: Path, vf: str | None = None, af: str | None = None) -> str:
    args = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path)]
    if vf:
        args += ["-vf", vf, "-an"]
    if af:
        args += ["-af", af, "-vn"]
    return run(args + ["-f", "null", "-"], timeout=3600).stderr


def contact_sheet(frames: list[Path], dest: Path, cols: int = 4) -> None:
    if not frames:
        return
    ims = [Image.open(f).convert("RGB").resize((480, 270)) for f in frames]
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 480, rows * 270), "white")
    for k, im in enumerate(ims):
        sheet.paste(im, ((k % cols) * 480, (k // cols) * 270))
    sheet.save(dest, quality=88)


def run_qc(m: Manifest) -> dict:
    cfg = load_config()
    d = m.dir
    final = d / "render" / "final.mp4"
    checks: list[dict] = []
    tl = read_json(d / "audio" / "timeline.json")

    # --- content gates (re-validated against the final files)
    for name, (e, _w) in {
        "research": validate_research(d / "research" / "research.json"),
        "script": validate_script(d / "script" / "script.json", d / "research" / "research.json"),
        "storyboard": validate_storyboard(d / "storyboard" / "storyboard.json", d / "script" / "script.json"),
        "metadata": validate_metadata(d / "metadata" / "metadata.json"),
    }.items():
        _ck(checks, f"{name}_valid", not e, "; ".join(e)[:800])

    if not final.exists():
        _ck(checks, "final_exists", False, str(final))
        return _finish(m, checks, None)

    # --- technical
    pr = ffprobe_json(final)
    v = next((s for s in pr["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in pr["streams"] if s["codec_type"] == "audio"), {})
    dur = float(pr["format"]["duration"])
    _ck(checks, "video_codec_h264", v.get("codec_name") == "h264", v.get("codec_name", "none"))
    _ck(checks, "resolution_1080p", (v.get("width"), v.get("height")) == (1920, 1080), f"{v.get('width')}x{v.get('height')}")
    fr = v.get("r_frame_rate", "0/1").split("/")
    fps = float(fr[0]) / float(fr[1] or 1)
    _ck(checks, "fps_30", abs(fps - 30) < 0.01, f"{fps:.3f}")
    _ck(checks, "pix_fmt_yuv420p", v.get("pix_fmt") == "yuv420p", v.get("pix_fmt", ""))
    _ck(checks, "audio_aac_48k_stereo", a.get("codec_name") == "aac" and a.get("sample_rate") == "48000" and a.get("channels") == 2,
        f"{a.get('codec_name')} {a.get('sample_rate')} {a.get('channels')}ch")
    _ck(checks, "duration_matches_timeline", abs(dur - tl["total"]) <= 0.5, f"{dur:.2f}s vs {tl['total']:.2f}s")
    vc = video_cfg(m.dir)
    _ck(checks, "duration_in_target_range", vc["min_seconds"] <= dur <= vc["max_seconds"], f"{dur:.1f}s")

    # --- loudness
    log = _filter_log(final, af="ebur128=peak=true")
    summ = log[log.rfind("Summary:"):]
    mi = re.search(r"I:\s+(-?[\d.]+) LUFS", summ)
    mp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ)
    lufs = float(mi.group(1)) if mi else -99
    peak = float(mp.group(1)) if mp else 0
    _ck(checks, "loudness_lufs", abs(lufs - cfg["audio"]["target_lufs"]) <= 1.0, f"{lufs:.1f} LUFS")
    _ck(checks, "true_peak", peak <= -1.0, f"{peak:.1f} dBTP")

    # --- black frames / freezes
    log = _filter_log(final, vf="blackdetect=d=0.3:pix_th=0.08")
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)
    _ck(checks, "no_black_segments", not blacks, str(blacks[:5]))
    log = _filter_log(final, vf="freezedetect=n=-62dB:d=6")
    freezes = re.findall(r"freeze_start: ([\d.]+)", log)
    _ck(checks, "no_static_over_6s", not freezes, str(freezes[:5]))

    # --- narration gaps (dead air)
    log = _filter_log(d / "audio" / "narration.wav", af="silencedetect=noise=-45dB:d=2.2")
    sil = [(float(s), float(e)) for s, e in re.findall(r"silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)", log)]
    end_start = tl["scenes"][-1]["start"]
    bad = [x for x in sil if x[0] < end_start - 0.5]
    _ck(checks, "no_dead_air", not bad, str(bad[:5]))

    # --- sync: every scene's VO sits inside its scene
    off = [s["id"] for s in tl["scenes"] if s["words"] and s["words"][-1]["end"] > s["start"] + s["duration"] + 0.05]
    _ck(checks, "vo_within_scenes", not off, str(off))
    _ck(checks, "pivot_reveal_4_to_7s", 4.0 <= tl["scenes"][1]["start"] <= 7.0, f"{tl['scenes'][1]['start']:.2f}s")

    # --- captions
    srt = d / "captions" / "captions.en.srt"
    cues = srt.read_text(encoding="utf-8").strip().split("\n\n") if srt.exists() else []
    _ck(checks, "captions_present", len(cues) >= 20, f"{len(cues)} cues")

    # --- thumbnail
    th = d / "thumbnail" / "thumbnail.jpg"
    if th.exists():
        im = Image.open(th)
        _ck(checks, "thumbnail_1280x720_under_2mb", im.size == (1280, 720) and th.stat().st_size < 2_000_000,
            f"{im.size} {th.stat().st_size} bytes")
    else:
        _ck(checks, "thumbnail_1280x720_under_2mb", False, "missing")

    # --- text clipping: layout inspection of the composition that was rendered
    try:
        lay = layout_check(m)
        bad = lay["clipped_text"]
        _ck(checks, "no_clipped_text", not bad,
            "; ".join(f"{c['time']}s '{c['text']}'" for c in bad[:8]) or f"{lay['samples']} samples")
    except PipelineError as ex:
        _ck(checks, "no_clipped_text", False, f"layout check failed: {str(ex)[:300]}")

    # --- frames for visual review
    fdir = d / "reports" / "qc_frames"
    fdir.mkdir(parents=True, exist_ok=True)
    for f in fdir.glob("*.jpg"):
        f.unlink()
    times = []
    for s in tl["scenes"]:
        times += [s["start"] + 0.45, s["start"] + s["duration"] * 0.6]
    frames = []
    for k, t in enumerate(times):
        out = fdir / f"f{k:03d}_{t:07.2f}s.jpg"
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(final), "-frames:v", "1", "-vf", "scale=960:-2", str(out)])
        frames.append(out)
    contact_sheet(frames, d / "reports" / "qc_contact_sheet.jpg")
    _ck(checks, "review_frames_extracted", len(frames) == len(times), f"{len(frames)} frames")
    return _finish(m, checks, final)


def _finish(m: Manifest, checks: list, final: Path | None) -> dict:
    rep = {
        "at": now_iso(),
        "passed": all(c["pass"] for c in checks),
        "file": str(final) if final else None,
        "sha256": sha256(final) if final and final.exists() else None,
        "checks": checks,
    }
    write_json(m.dir / "reports" / "qc_report.json", rep)
    return rep


def record_visual_review(m: Manifest, passed: bool, notes: str, frames_viewed: int) -> dict:
    final = m.dir / "render" / "final.mp4"
    qc = read_json(m.dir / "reports" / "qc_report.json")
    rec = {"at": now_iso(), "passed": passed, "notes": notes, "frames_viewed": frames_viewed,
           "sha256": sha256(final), "qc_sha256": qc.get("sha256")}
    write_json(m.dir / "reports" / "visual_review.json", rec)
    return rec
