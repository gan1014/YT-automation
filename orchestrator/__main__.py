"""CLI for the deterministic pipeline stages.  Usage: .venv\\Scripts\\python.exe -m orchestrator <command> ..."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
import traceback

from .core import (CREDENTIALS, LOGO_ORIGINAL, PROJECTS, RENDERER, ROOT, STAGES, Manifest, PipelineError,
                   load_config, now_iso, read_json, run, write_json)


def _stage(m: Manifest, name: str, fn, *a, **kw):
    m.mark(name, "running")
    try:
        res = fn(*a, **kw)
    except Exception as e:
        m.mark(name, "failed", error=str(e)[:2000])
        raise
    m.mark(name, "done")
    return res


def cmd_preflight(_a) -> int:
    out = {"root": str(ROOT), "checks": {}}
    c = out["checks"]
    for tool in ("ffmpeg", "ffprobe", "node", "npx", "claude"):
        c[tool] = bool(shutil.which(tool))
    c["hyperframes"] = (RENDERER / "node_modules" / ".bin" / "hyperframes.cmd").exists()
    c["gsap_local"] = (RENDERER / "node_modules" / "gsap" / "dist" / "gsap.min.js").exists()
    c["manrope_font"] = (RENDERER / "node_modules" / "@fontsource" / "manrope").exists()
    c["logo_original"] = LOGO_ORIGINAL.exists()
    c["youtube_client_secret"] = (CREDENTIALS / "youtube_client_secret.json").exists()
    c["youtube_token"] = (CREDENTIALS / "youtube_token.json").exists()
    c["style_skill"] = (ROOT / ".claude" / "skills" / "skillscholar-video" / "SKILL.md").exists()
    c["producer_skill"] = (ROOT / ".claude" / "skills" / "skillscholar-producer" / "SKILL.md").exists()
    try:
        load_config()
        c["config"] = True
    except Exception:  # noqa: BLE001
        c["config"] = False
    try:
        from .youtube import check_channel
        ch = check_channel()
        c["youtube_channel_expected"] = True
        out["channel"] = {"title": ch["title"], "id": ch["channel_id"], "handle": ch.get("custom_url")}
    except Exception as e:  # noqa: BLE001
        c["youtube_channel_expected"] = False
        out["channel_error"] = str(e)[:300]
    out["ok"] = all(c.values())
    print(json.dumps(out, indent=2))
    return 0 if out["ok"] else 2


def cmd_auth(_a) -> int:
    from .youtube import credentials, whoami
    credentials(interactive=True)
    print(json.dumps(whoami(), indent=2))
    return 0


def cmd_whoami(_a) -> int:
    from .youtube import whoami
    print(json.dumps(whoami(), indent=2))
    return 0


def cmd_new(a) -> int:
    if a.aspect != "16:9":
        raise PipelineError(f"aspect {a.aspect} is not supported: every scene layout is designed for 16:9 1920x1080")
    override = {}
    if a.duration:
        if not 60 <= a.duration <= 900:
            raise PipelineError("--duration must be 60-900 seconds")
        override = {"target_seconds": a.duration, "min_seconds": round(a.duration * 0.83), "max_seconds": round(a.duration * 1.2)}
    slug = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    d = PROJECTS / slug
    tmpl = PROJECTS / "_template"
    for sub in ("research", "script", "storyboard", "assets", "audio/tts", "captions", "metadata", "render",
                "reports", "thumbnail", "hf"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    if tmpl.exists():
        for p in tmpl.iterdir():
            if p.is_dir():
                (d / p.name).mkdir(exist_ok=True)
    write_json(d / "manifest.json", {
        "slug": slug, "created_at": now_iso(), "updated_at": now_iso(), "topic": None,
        "topic_hint": a.topic or None, "config": load_config(), "stages": {s: {"status": "pending"} for s in STAGES},
        "aspect": a.aspect, "video_override": override,
    })
    (d / "reports" / "production.log").write_text(f"[{now_iso()}] project created\n", encoding="utf-8")
    print(slug)
    return 0


def cmd_latest(_a) -> int:
    ds = sorted(p.name for p in PROJECTS.iterdir() if p.is_dir() and p.name[0].isdigit())
    print(ds[-1] if ds else "")
    return 0 if ds else 1


def cmd_status(a) -> int:
    m = Manifest(a.slug)
    print(json.dumps({"slug": m.slug, "topic": m.data.get("topic"),
                      "stages": {k: v.get("status") for k, v in m.data["stages"].items()},
                      "youtube": m.data.get("youtube")}, indent=2))
    return 0


def cmd_validate(a) -> int:
    from . import validate as v
    m = Manifest(a.slug)
    d = m.dir
    fn = {
        "research": lambda: v.validate_research(d / "research" / "research.json"),
        "script": lambda: v.validate_script(d / "script" / "script.json", d / "research" / "research.json"),
        "storyboard": lambda: v.validate_storyboard(d / "storyboard" / "storyboard.json", d / "script" / "script.json"),
    }[a.stage]
    if a.stage == "script":
        m.require("research")
    if a.stage == "storyboard":
        m.require("script")
    m.mark(a.stage, "running")
    try:
        errors, warnings = fn()
    except FileNotFoundError as e:
        errors, warnings = [f"missing file: {e.filename}"], []
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        errors, warnings = [f"malformed file: {e}"], []
    rep = {"stage": a.stage, "errors": errors, "warnings": warnings, "at": now_iso()}
    write_json(d / "reports" / f"validate_{a.stage}.json", rep)
    print(json.dumps(rep, indent=2))
    if errors:
        m.mark(a.stage, "failed", errors=errors)
        return 1
    if a.stage == "research":
        m.data["topic"] = read_json(d / "research" / "research.json")["topic"]
    m.mark(a.stage, "done", warnings=warnings)
    return 0


def cmd_visuals(a) -> int:
    m = Manifest(a.slug)
    if a.ingest:
        from .visuals import ingest
        rep = _stage(m, "visuals", ingest, m)
        print(json.dumps({"credits_spent": rep["credits_spent"], "assets": [(r["scene_id"], r["kind"], r["file"]) for r in rep["assets"]],
                          "warnings": rep["warnings"]}, indent=2))
        return 0
    if a.status != "blocked":
        raise PipelineError("visuals can only be completed by `visuals <slug> --ingest` (Magic Hour assets); "
                            "use --status blocked --reason ... when generation is impossible")
    m.mark("visuals", "blocked", reason=a.reason)
    (m.dir / "reports" / "blocked.md").write_text(f"# Blocked: visuals\n\n{a.reason}\n", encoding="utf-8")
    print("visuals marked BLOCKED; the upload gate will refuse this project")
    return 3


def cmd_research_youtube(a) -> int:
    from .ytdata import research
    m = Manifest(a.slug)
    rec = research(m, a.query, days=a.days)
    print(json.dumps({"data_files": rec["data_files"]}, indent=2))
    return 0


def write_storyboard_md(m: Manifest) -> Path:
    """Human-readable storyboard with real durations (after narration timing exists)."""
    from .validate import scene_labels
    sb = read_json(m.dir / "storyboard" / "storyboard.json")
    sc = {s["id"]: s for s in read_json(m.dir / "script" / "script.json")["scenes"]}
    tlp = m.dir / "audio" / "timeline.json"
    tl = {s["id"]: s for s in read_json(tlp)["scenes"]} if tlp.exists() else {}
    lines = [f"# Storyboard: {m.data.get('topic') or m.slug}", ""]
    for n, s in enumerate(sb["scenes"], 1):
        t = tl.get(s["id"], {})
        gen = s.get("generate") or {}
        media = (s.get("params") or {}).get("media") or {}
        assets = [v for k, v in media.items() if k in ("image", "video")] or ["procedural SVG (house style components)"]
        lines += [f"## {n}. {s['id']} - {s['type']} ({s['bg']})",
                  f"- **Time:** {t.get('start', 0):.1f}s, **duration** {t.get('duration', 0):.1f}s" if t else "- **Duration:** set by narration",
                  f"- **Narration:** {sc.get(s['id'], {}).get('vo', '')}",
                  f"- **Visual:** {s.get('visual', '')}",
                  f"- **Generation prompt:** {gen.get('image_prompt', 'n/a (code-drawn)')}"
                  + (f" / motion: {gen['motion_prompt']}" if gen.get("motion_prompt") else ""),
                  f"- **Animation:** {s.get('animation', '')}",
                  f"- **Camera:** {s.get('camera', '')}",
                  f"- **On-screen text:** {'; '.join(scene_labels(s)) or (s.get('params') or {}).get('bold', '') or '-'}",
                  f"- **Transition out:** {s.get('transition_out', 'none')}",
                  f"- **Assets:** {', '.join(assets)}", ""]
    out = m.dir / "storyboard" / "STORYBOARD.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def cmd_narration(a) -> int:
    from .narration import ingest
    m = Manifest(a.slug)
    tl = _stage(m, "narration", ingest, m)
    write_storyboard_md(m)
    print(json.dumps({"total": tl["total"], "scenes": [(s["id"], s["start"], s["duration"]) for s in tl["scenes"]]}))
    return 0


def _compose(m):
    from .composer import compose
    from .render import layout_check, lint
    compose(m)
    js = lint(m)
    lay = layout_check(m)
    if lay["clipped_text"]:
        raise PipelineError("text leaves the frame or its box (see reports/layout_check.json):\n  " + "\n  ".join(
            f"{c['time']}s {c['code']}: '{c['text']}'" for c in lay["clipped_text"][:15]))
    return js


def cmd_compose(a) -> int:
    m = Manifest(a.slug)
    _stage(m, "compose", _compose, m)
    return 0


def cmd_preview(a) -> int:
    from .render import snapshot
    m = Manifest(a.slug)
    times = [float(x) for x in a.at.split(",")]
    for p in snapshot(m, times, m.dir / "reports" / "preview"):
        print(p)
    return 0


def cmd_render(a) -> int:
    from .render import render
    m = Manifest(a.slug)
    m.require("compose")
    _stage(m, "render", render, m, "draft" if a.draft else "delivery")
    return 0


def _mix(m):
    from .audio import build_tracks, mix, mux
    build_tracks(m)
    mix(m)
    return mux(m)


def cmd_mix(a) -> int:
    m = Manifest(a.slug)
    m.require("render")
    _stage(m, "mix", _mix, m)
    return 0


def cmd_thumbnail(a) -> int:
    from .thumbnail import build_thumbnail
    m = Manifest(a.slug)
    print(_stage(m, "thumbnail", build_thumbnail, m))
    return 0


def _metadata(m):
    from .thumbnail import finalize_metadata
    from .validate import validate_metadata
    finalize_metadata(m)
    e, w = validate_metadata(m.dir / "metadata" / "metadata.json")
    write_json(m.dir / "reports" / "validate_metadata.json", {"errors": e, "warnings": w})
    if e:
        raise PipelineError("metadata invalid: " + "; ".join(e))
    return w


def cmd_metadata(a) -> int:
    m = Manifest(a.slug)
    m.require("narration")
    print(_stage(m, "metadata", _metadata, m))
    return 0


def cmd_qc(a) -> int:
    from .qc import run_qc
    m = Manifest(a.slug)
    m.require("mix", "thumbnail", "metadata")
    m.mark("qc", "running")
    rep = run_qc(m)
    failed = [c for c in rep["checks"] if not c["pass"]]
    print(json.dumps({"passed": rep["passed"], "failed": failed,
                      "contact_sheet": str(m.dir / "reports" / "qc_contact_sheet.jpg"),
                      "frames_dir": str(m.dir / "reports" / "qc_frames")}, indent=2))
    if rep["passed"]:
        m.mark("qc", "done")
        m.data["stages"]["visual_review"] = {"status": "pending"}
        m.save()
        return 0
    m.mark("qc", "failed", failed=[c["check"] for c in failed])
    return 1


def cmd_build(a) -> int:
    """compose -> render -> mix -> thumbnail -> metadata -> qc (deterministic chain)."""
    for fn in (cmd_compose, cmd_render, cmd_mix, cmd_thumbnail, cmd_metadata):
        fn(a)
    return cmd_qc(a)


def cmd_review(a) -> int:
    from .qc import record_visual_review
    m = Manifest(a.slug)
    m.require("qc")
    if a.frames < 10:
        print("visual review must cover >= 10 frames", file=sys.stderr)
        return 2
    rec = record_visual_review(m, a.passed, a.notes, a.frames)
    m.mark("visual_review", "done" if a.passed else "failed", notes=a.notes)
    print(json.dumps(rec, indent=2))
    return 0 if a.passed else 1


def cmd_upload(a) -> int:
    from .youtube import upload
    m = Manifest(a.slug)
    rec = _stage(m, "upload", upload, m)
    print(json.dumps(rec, indent=2))
    return 0


def cmd_verify(a) -> int:
    from .youtube import verify
    m = Manifest(a.slug)
    m.require("upload")
    v = _stage(m, "verify", verify, m)
    print(json.dumps(v, indent=2))
    return 0 if v["privacyStatus"] == "private" else 1


def cmd_final_check(a) -> int:
    m = Manifest(a.slug)
    vp = m.dir / "reports" / "youtube_verification.json"
    ok = m.done("verify") and vp.exists() and read_json(vp).get("privacyStatus") == "private"
    summary = {"slug": m.slug, "topic": m.data.get("topic"), "verified_private": ok,
               "youtube": m.data.get("youtube", {}).get("url"),
               "stages": {k: v.get("status") for k, v in m.data["stages"].items()}}
    write_json(m.dir / "reports" / "final_summary.json", summary)
    print(json.dumps(summary, indent=2))
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="orchestrator")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("preflight").set_defaults(fn=cmd_preflight)
    sp.add_parser("auth").set_defaults(fn=cmd_auth)
    sp.add_parser("whoami").set_defaults(fn=cmd_whoami)
    p = sp.add_parser("new"); p.add_argument("--topic", default=""); p.add_argument("--duration", type=int, default=0)
    p.add_argument("--aspect", default="16:9"); p.set_defaults(fn=cmd_new)
    p = sp.add_parser("research-youtube"); p.add_argument("slug"); p.add_argument("--query", required=True)
    p.add_argument("--days", type=int, default=30); p.set_defaults(fn=cmd_research_youtube)
    sp.add_parser("latest").set_defaults(fn=cmd_latest)
    for name, fn in [("status", cmd_status), ("narration", cmd_narration), ("compose", cmd_compose),
                     ("mix", cmd_mix), ("thumbnail", cmd_thumbnail), ("metadata", cmd_metadata), ("qc", cmd_qc),
                     ("upload", cmd_upload), ("verify", cmd_verify), ("final-check", cmd_final_check)]:
        p = sp.add_parser(name); p.add_argument("slug"); p.set_defaults(fn=fn)
    p = sp.add_parser("validate"); p.add_argument("slug"); p.add_argument("stage", choices=["research", "script", "storyboard"]); p.set_defaults(fn=cmd_validate)
    p = sp.add_parser("visuals"); p.add_argument("slug"); p.add_argument("--ingest", action="store_true")
    p.add_argument("--status", choices=["blocked"], default=None)
    p.add_argument("--reason", default=""); p.set_defaults(fn=cmd_visuals)
    p = sp.add_parser("render"); p.add_argument("slug"); p.add_argument("--draft", action="store_true"); p.set_defaults(fn=cmd_render)
    p = sp.add_parser("build"); p.add_argument("slug"); p.add_argument("--draft", action="store_true"); p.set_defaults(fn=cmd_build)
    p = sp.add_parser("preview"); p.add_argument("slug"); p.add_argument("--at", required=True); p.set_defaults(fn=cmd_preview)
    p = sp.add_parser("review"); p.add_argument("slug"); g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--pass", dest="passed", action="store_true"); g.add_argument("--fail", dest="passed", action="store_false")
    p.add_argument("--notes", required=True); p.add_argument("--frames", type=int, required=True); p.set_defaults(fn=cmd_review)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except PipelineError as e:
        print(f"PIPELINE ERROR: {e}", file=sys.stderr)
        return 1
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
