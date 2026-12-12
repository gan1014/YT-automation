"""P1-03: detect text that leaves the frame or its box (clipping), at compose time and again in QC.

Targets:
  - orchestrator/render.py: new layout_check() after review_snapshots() (line 43)
  - orchestrator/__main__.py: _compose() (line 207) fails the compose stage on clipped text
  - orchestrator/qc.py: run_qc() (line 38) adds the check "no_clipped_text" before the review frames
Problem (baseline): s06 label "Choose One Concept" was cut off at the left edge (x = -27 px). Hyperframes lint
passed and QC has no layout check; it was only caught by reading preview frames.
Change: run the built-in `hyperframes check` layout inspection (no contrast/craft passes) at three points per
scene (start+1.5 s, 55 %, end-0.4 s). Any finding with visible text and code canvas_overflow,
text_box_overflow, container_overflow or escaped_container is a defect. Decorative shapes (no text) and the
cover-cropped media image are ignored. Writes reports/layout_check.json. Local only: no API or credits.

Usage: python patch_03_text_overflow.py --dry-run | --apply
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _patchlib import main  # noqa: E402

O = Path(r"D:\AUTO_YOUTUBE_SYSTEM\orchestrator")

LAYOUT = '''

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
        raise PipelineError(f"hyperframes check produced no JSON ({p.returncode}):\\n{(p.stdout + p.stderr)[-2000:]}")
    clipped = [{"time": f.get("time"), "code": f.get("code"), "text": f.get("text"), "rect": f.get("rect")}
               for f in js.get("layout", {}).get("findings", [])
               if f.get("code") in TEXT_CLIP_CODES and str(f.get("text") or "").strip()]
    rep = {"samples": len(times), "clipped_text": clipped}
    (m.dir / "reports" / "layout_check.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    return rep
'''

TARGETS = [
    {"path": O / "render.py",
     "sha256": "3af04ff127a8559e1132ea79384c9ba143a332a6438a7ca154c1bb522daa192c",
     "kind": "py",
     "edits": [('        return {"raw": txt[-2000:]}\n',
                '        return {"raw": txt[-2000:]}\n' + LAYOUT,
                "new layout_check() after review_snapshots()")]},
    {"path": O / "__main__.py",
     "sha256": "7deb1cb1616827479c0240f7c109765236a7c640b6ec894a8b0d779bafb814b1",
     "kind": "py",
     "edits": [("    from .render import lint\n    compose(m)\n    return lint(m)\n",
                "    from .render import layout_check, lint\n    compose(m)\n    js = lint(m)\n"
                "    lay = layout_check(m)\n"
                "    if lay[\"clipped_text\"]:\n"
                "        raise PipelineError(\"text leaves the frame or its box (see reports/layout_check.json):\\n  \" + \"\\n  \".join(\n"
                "            f\"{c['time']}s {c['code']}: '{c['text']}'\" for c in lay[\"clipped_text\"][:15]))\n"
                "    return js\n",
                "_compose(): fail on clipped text")]},
    {"path": O / "qc.py",
     "sha256": "e8d4a78b76f2ea7e5ffbfa98958adf34c496d39945ce8e01235df2d99267c925",
     "kind": "py",
     "edits": [("from .core import Manifest, load_config, now_iso, read_json, run, sha256, video_cfg, write_json, ffprobe_json\n",
                "from .core import (Manifest, PipelineError, load_config, now_iso, read_json, run, sha256, video_cfg, write_json,\n"
                "                   ffprobe_json)\n"
                "from .render import layout_check\n",
                "imports"),
               ("    # --- frames for visual review\n",
                "    # --- text clipping: layout inspection of the composition that was rendered\n"
                "    try:\n"
                "        lay = layout_check(m)\n"
                "        bad = lay[\"clipped_text\"]\n"
                "        _ck(checks, \"no_clipped_text\", not bad,\n"
                "            \"; \".join(f\"{c['time']}s '{c['text']}'\" for c in bad[:8]) or f\"{lay['samples']} samples\")\n"
                "    except PipelineError as ex:\n"
                "        _ck(checks, \"no_clipped_text\", False, f\"layout check failed: {str(ex)[:300]}\")\n"
                "\n"
                "    # --- frames for visual review\n",
                "run_qc(): new check no_clipped_text")]},
]

if __name__ == "__main__":
    sys.exit(main(Path(__file__).name, TARGETS, sys.argv[1:]))
