"""Hyperframes check + render with retries."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .core import RENDERER, Manifest, PipelineError, load_config, media_duration, read_json, retry, run

HF_BIN = RENDERER / "node_modules" / ".bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes")


def hf(args: list[str], cwd: Path, timeout: int = 3600) -> str:
    env_cmd = [str(HF_BIN), *args]
    p = run(env_cmd, cwd=cwd, timeout=timeout, check=False)
    out = (p.stdout or "") + (p.stderr or "")
    if p.returncode != 0:
        raise PipelineError(f"hyperframes {args[0]} failed ({p.returncode}):\n{out[-4000:]}")
    return out


def lint(m: Manifest) -> dict:
    hfdir = m.dir / "hf"
    p = run([str(HF_BIN), "lint", ".", "--json"], cwd=hfdir, check=False, timeout=600)
    try:
        js = json.loads(p.stdout[p.stdout.index("{"):])
    except (ValueError, json.JSONDecodeError):
        raise PipelineError(f"hyperframes lint produced no JSON:\n{(p.stdout + p.stderr)[-2000:]}")
    (m.dir / "reports" / "hf_lint.json").write_text(json.dumps(js, indent=2), encoding="utf-8")
    if js.get("errorCount", 0):
        msgs = [f.get("message", str(f)) for f in js.get("findings", []) if f.get("severity") == "error"][:15]
        raise PipelineError("hyperframes lint errors:\n  " + "\n  ".join(msgs))
    return js


def snapshot(m: Manifest, times: list[float], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    hf(["snapshot", ".", "--at", ",".join(f"{t:.2f}" for t in times), "-o", str(out_dir), "--no-end", "--keep"],
       m.dir / "hf", timeout=900)
    return sorted(out_dir.glob("*.png"))


def review_snapshots(m: Manifest) -> dict:
    """Hyperframes review set: every scene at start+0.3 s and middle, plus a strip around every cut."""
    out_dir = m.dir / "reports" / "review"
    txt = hf(["snapshot", ".", "--review", "--json", "-o", str(out_dir)], m.dir / "hf", timeout=1800)
    try:
        return json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
    except ValueError:
        return {"raw": txt[-2000:]}


TEXT_CLIP_CODES = {"canvas_overflow", "text_box_overflow", "container_overflow", "escaped_container"}


def layout_check(m: Manifest) -> dict:
    """Hyperframes layout inspection at three points in every scene. Visible text outside the canvas or its
    box is a clipping defect; decorative shapes and cover-cropped media (no text) are ignored."""
    tl = read_json(m.dir / "audio" / "timeline.json")
    times = set()
    for s in tl["scenes"]:
        for t in (s["start"] + 1.5, s["start"] + s["duration"] * 0.55, s["start"] + s["duration"] - 0.4):
            times.add(round(min(max(t, 0.1), tl["total"] - 0.1), 2))
    at = ",".join(f"{t:.2f}" for t in sorted(times))
    p = run([str(HF_BIN), "check", ".", "--json", "--at", at, "--no-contrast", "--no-craft"],
            cwd=m.dir / "hf", check=False, timeout=1800)
    try:
        js = json.loads(p.stdout[p.stdout.index("{"):p.stdout.rindex("}") + 1])
    except ValueError:
        raise PipelineError(f"hyperframes check produced no JSON ({p.returncode}):\n{(p.stdout + p.stderr)[-2000:]}")
    clipped = [{"time": f.get("time"), "code": f.get("code"), "text": f.get("text"), "rect": f.get("rect")}
               for f in js.get("layout", {}).get("findings", [])
               if f.get("code") in TEXT_CLIP_CODES and str(f.get("text") or "").strip()]
    rep = {"samples": len(times), "clipped_text": clipped}
    (m.dir / "reports" / "layout_check.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    return rep


def render(m: Manifest, quality: str = "delivery") -> Path:
    cfg = load_config()
    out = m.dir / "render" / "video_silent.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    tl = read_json(m.dir / "audio" / "timeline.json")

    def go():
        if out.exists():
            out.unlink()
        log = hf(["render", ".", "-o", str(out), "-q", quality, "-f", "30", "-w", os.environ.get("SKILLSCHOLAR_RENDER_WORKERS", "1")], m.dir / "hf", timeout=7200)
        (m.dir / "reports" / "render.log").write_text(log, encoding="utf-8")
        if not out.exists():
            raise PipelineError("render produced no file")
        d = media_duration(out)
        if abs(d - tl["total"]) > 0.6:
            raise PipelineError(f"rendered duration {d:.2f}s != timeline {tl['total']:.2f}s")
        return out

    return retry(go, cfg["retries"]["render"], "hyperframes render", base_delay=10)
