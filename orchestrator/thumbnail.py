"""Thumbnail (1280x720 JPG) rendered with Hyperframes from an on-brand HTML layout, and metadata finalisation."""
from __future__ import annotations

import html
import shutil

from PIL import Image

from .components import character, icon
from .composer import ensure_logo_assets, glow_assets
from .core import RENDERER, Manifest, PipelineError, read_json, write_json
from .render import hf

E = html.escape


def build_thumbnail(m: Manifest) -> str:
    meta = read_json(m.dir / "metadata" / "metadata.json")
    th = meta.get("thumbnail", {})
    head = th.get("headline", "")
    hl = th.get("highlight", "")  # word(s) of the headline to colour magenta
    sub = th.get("sub", "")
    ico = th.get("icon", "bulb")
    words_html = []
    for w in head.split():
        cls = "hl" if hl and w.strip(",.!?:").lower() in hl.lower().split() else ""
        words_html.append(f'<span class="{cls}">{E(w)}</span>')
    d = m.dir / "thumbnail" / "hf"
    (d / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    fonts = RENDERER / "node_modules" / "@fontsource" / "manrope" / "files"
    for wgt in (700, 800):
        shutil.copy2(fonts / f"manrope-latin-{wgt}-normal.woff2", d / "assets" / "fonts")
    shutil.copy2(ensure_logo_assets()["card"], d / "assets" / "logo.png")
    shutil.copy2(glow_assets()["blob_light"], d / "assets" / "blob_light.png")
    shutil.copy2(RENDERER / "node_modules" / "gsap" / "dist" / "gsap.min.js", d / "assets" / "gsap.min.js")
    doc = f"""<!doctype html><html lang="en"><head><meta charset="UTF-8"/>
<script src="assets/gsap.min.js"></script>
<style>
@font-face{{font-family:Manrope;font-weight:700;src:url(assets/fonts/manrope-latin-700-normal.woff2)}}
@font-face{{font-family:Manrope;font-weight:800;src:url(assets/fonts/manrope-latin-800-normal.woff2)}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1920px;height:1080px;overflow:hidden;background:#F3F8F8}}
#root{{position:relative;width:1920px;height:1080px;overflow:hidden;font-family:Manrope,"Segoe UI",sans-serif}}
.blob{{position:absolute;border-radius:50%;background:url(assets/blob_light.png) center/100% 100% no-repeat}}
.head{{position:absolute;left:110px;top:200px;width:1020px;font-size:150px;font-weight:800;line-height:1.02;color:#1E2B3A;letter-spacing:-.01em}}
.head .hl{{color:#E011C8}}
.sub{{position:absolute;left:110px;top:780px;height:100px;padding:0 54px;border-radius:999px;display:flex;align-items:center;
 background:linear-gradient(90deg,#F28BE3,#B79AF0 50%,#6FE0EA);color:#fff;font-size:52px;font-weight:800;white-space:nowrap}}
.char{{position:absolute;left:1180px;top:300px;transform:scale(1.25);transform-origin:0 0}}
.node{{position:absolute;left:1500px;top:110px;width:230px;height:230px;border-radius:50%;display:flex;align-items:center;justify-content:center;
 background:linear-gradient(135deg,#F28BE3,#B79AF0 50%,#6FE0EA);box-shadow:0 0 0 14px rgba(255,255,255,.5),0 30px 70px rgba(111,224,234,.45)}}
.logo{{position:absolute;left:110px;top:70px;background:#fff;border-radius:22px;padding:14px 20px;box-shadow:0 18px 40px rgba(30,43,58,.12)}}
</style></head><body>
<div id="root" data-composition-id="thumb" data-start="0" data-duration="1" data-width="1920" data-height="1080">
<div class="clip" data-start="0" data-duration="1" style="position:absolute;inset:0">
<div class="blob" style="left:-200px;top:-260px;width:1100px;height:1100px"></div>
<div class="blob" style="left:1200px;top:500px;width:1000px;height:1000px"></div>
<div class="char">{character("th", th.get("character", "male"), th.get("top", "cyan"))}</div>
<div class="node">{icon(ico, 120)}</div>
<div class="logo"><img src="assets/logo.png" width="300"/></div>
<div class="head">{''.join(w + ' ' for w in words_html)}</div>
{f'<div class="sub">{E(sub)}</div>' if sub else ''}
</div></div>
<script>window.__timelines=window.__timelines||{{}};const tl=gsap.timeline({{paused:true}});tl.set({{}},{{}},1);window.__timelines["thumb"]=tl;</script>
</body></html>"""
    (d / "index.html").write_text(doc, encoding="utf-8")
    snap = d / "snap"
    if snap.exists():
        shutil.rmtree(snap)
    hf(["snapshot", ".", "--at", "0.5", "-o", str(snap), "--no-end", "--keep"], d, timeout=600)
    pngs = sorted(snap.glob("*.png"))
    if not pngs:
        raise PipelineError("thumbnail snapshot produced no PNG")
    im = Image.open(pngs[0]).convert("RGB").resize((1280, 720), Image.LANCZOS)
    out = m.dir / "thumbnail" / "thumbnail.jpg"
    im.save(out, quality=90, optimize=True)
    return str(out)


def _ts(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


def finalize_metadata(m: Manifest) -> dict:
    """Append chapters (from real timings) and verified sources to the description."""
    p = m.dir / "metadata" / "metadata.json"
    meta = read_json(p)
    tl = read_json(m.dir / "audio" / "timeline.json")
    sb = {s["id"]: s for s in read_json(m.dir / "storyboard" / "storyboard.json")["scenes"]}
    research = read_json(m.dir / "research" / "research.json")
    chapters, last = [], -99.0
    for s in tl["scenes"]:
        title = sb[s["id"]].get("chapter")
        if title and s["start"] - last >= 10:
            chapters.append((0.0 if not chapters else s["start"], title))
            last = s["start"]
    body = meta.get("description_body") or meta.get("description", "")
    body = body.split("\n\nChapters\n")[0]
    desc = body.strip()
    if len(chapters) >= 3:
        desc += "\n\nChapters\n" + "\n".join(f"{_ts(t)} {c}" for t, c in chapters)
    srcs, seen = [], set()
    for c in research.get("claims", []):
        for s in c.get("sources", []):
            if s["url"] not in seen:
                seen.add(s["url"])
                srcs.append(f"- {s.get('title') or s.get('publisher') or 'Source'}: {s['url']}")
    if srcs:
        desc += "\n\nSources\n" + "\n".join(srcs[:12])
    desc += "\n\nNarration voiced with AI (ElevenLabs). Animation produced by the SkillScholar studio."
    meta["description_body"] = body.strip()
    meta["description"] = desc[:5000]
    meta["chapters"] = [{"t": t, "title": c} for t, c in chapters]
    write_json(p, meta)
    return meta
