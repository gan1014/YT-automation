"""Storyboard + timeline -> Hyperframes composition (projects/<slug>/hf/index.html).

Implements the skillscholar-video motion system: entrance recipes (§3.2), allowed transitions (§3.3),
constant idle motion (§3.1), labels cued to the spoken word (§1.2 / §5)."""
from __future__ import annotations

import html
import json
import math
import shutil
from pathlib import Path

from PIL import Image, ImageFilter

from .components import character, icon, lineart_room
from .core import ASSETS, LOGO_ORIGINAL, RENDERER, ROOT, Manifest, PipelineError, load_config, read_json, run, write_json
from .validate import words as _words

OVL = 0.6  # scene overlap used by transitions
E = html.escape


def channel_url_text(cfg: dict) -> str:
    """End-card URL line. 'auto' = the handle of the authorised upload channel (never a guessed handle)."""
    if cfg.get("cta_url_text", "auto") != "auto":
        return cfg["cta_url_text"]
    cache = ROOT / "credentials" / "channel_identity.json"
    try:
        from .youtube import whoami
        ident = whoami()
        write_json(cache, ident)
    except Exception:  # noqa: BLE001 - offline compose falls back to the last verified identity
        if not cache.exists():
            raise PipelineError("cta_url_text is 'auto' but the YouTube channel could not be read; run preflight")
        ident = read_json(cache)
    handle = ident.get("custom_url") or ""
    if not handle:
        raise PipelineError("authorised channel has no handle; set channel.cta_url_text in config/channel.yaml")
    return f"youtube.com/{handle}"


def ensure_logo_assets() -> dict:
    """Derived logo files (the original JPEG is never modified)."""
    d = ASSETS / "images" / "Logo" / "derived"
    d.mkdir(parents=True, exist_ok=True)
    up = d / "skillscholar_logo_3x.png"
    if not up.exists():
        im = Image.open(LOGO_ORIGINAL).convert("RGB")
        im = im.resize((im.width * 3, im.height * 3), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2, 60, 2))
        # flatten the JPEG's off-white backdrop to the card's pure white (artwork pixels untouched)
        import numpy as np
        a = np.asarray(im).copy()
        a[(a > 222).all(axis=2)] = 255
        im = Image.fromarray(a)
        im.save(up)
    return {"card": up}


def glow_assets() -> dict:
    """Soft radial glows as PNGs (images are cheap to capture; CSS radial-gradients are 'heavy overlays')."""
    import numpy as np
    d = RENDERER / "templates" / "glows"
    d.mkdir(parents=True, exist_ok=True)
    spec = {"blob_light": (191, 243, 236, .85), "blob_dark": (42, 98, 114, .75), "blob_stage": (170, 232, 240, .9)}
    out = {}
    for name, (r, g, b, a) in spec.items():
        p = d / f"{name}.png"
        if not p.exists():
            n = 512
            yy, xx = np.mgrid[0:n, 0:n]
            dist = np.sqrt((xx - n / 2 + .5) ** 2 + (yy - n / 2 + .5) ** 2) / (n / 2)
            alpha = np.clip(1 - dist / .7, 0, 1) ** 1.6 * a
            img = np.zeros((n, n, 4), np.uint8)
            img[..., 0], img[..., 1], img[..., 2] = r, g, b
            img[..., 3] = (alpha * 255).astype(np.uint8)
            Image.fromarray(img, "RGBA").save(p)
        out[name] = p
    return out


class Ctx:
    def __init__(self, i: int, sc: dict, tl: dict, sb: dict, project: Path):
        self.i, self.sc, self.tl, self.sb, self.project = i, sc, tl, sb, project
        self.S = tl["start"]
        self.D = tl["duration"]
        self.p = f"s{i}"
        self.js: list[str] = []
        self.sfx: list[dict] = []
        self.root: list[str] = []     # root-level timed media (a timed <video> may not sit inside a timed scene)
        self.words = tl["words"]
        self.vo_start = self.S + tl["audio_offset"]
        self.vo_end = self.words[-1]["end"] if self.words else self.S + self.D - 0.5

    # ---- timing helpers
    def cue(self, text: str | None, fallback: float) -> float:
        """Time a label should enter: 0.1 s before its first content word is spoken (sync ±0.5 s)."""
        if text:
            target = [w for w in _words(text) if len(w) > 2 or w.isdigit()] or _words(text)
            toks = [(_words(w["text"]) or [""])[0] for w in self.words]
            for j, tok in enumerate(toks):
                if target and (tok == target[0] or tok.rstrip("s") == target[0].rstrip("s")):
                    return max(self.words[j]["start"] - 0.1, self.S + 0.3)
        return fallback

    def spread(self, n: int, k: int) -> float:
        a, b = self.vo_start + 0.2, max(self.vo_end - 1.0, self.vo_start + 0.5)
        return a + (b - a) * (k / max(n - 1, 1)) if n > 1 else a

    def add(self, line: str) -> None:
        self.js.append(line)

    def pop_in(self, sel: str, t: float, sfx: bool = True, y: int = 14) -> None:
        self.add(f'tl.fromTo("{sel} .pop",{{opacity:0,scale:.6,y:{y}}},{{opacity:1,scale:1,y:0,duration:.38,ease:"back.out(1.6)"}},{t:.3f});')
        if sfx:
            self.sfx.append({"t": round(t, 3), "kind": "pop"})

    def floaty(self, sel: str, t0: float, amp: int = 6, period: float = 2.6, seed: int = 0) -> None:
        dur = max(self.S + self.D + OVL - t0, 0.5)
        reps = max(int(dur / (period / 2)), 1)
        self.add(f'tl.to("{sel} .float",{{y:{amp if seed % 2 == 0 else -amp},duration:{period/2:.2f},yoyo:true,repeat:{reps},ease:"sine.inOut"}},{t0 + (seed % 3) * 0.37:.3f});')

    def draw_icon(self, sel: str, t: float) -> None:
        self.add(f'tl.fromTo("{sel} .ico path",{{strokeDashoffset:1}},{{strokeDashoffset:0,duration:.45,ease:"power2.out"}},{t + .3:.3f});')

    def typewrite(self, el_id: str, text: str, t: float, cps: float = 28) -> None:
        dur = max(len(text) / cps, .3)
        self.add(f'typeOn(tl,"#{el_id}",{json.dumps(text)},{t:.3f},{dur:.2f});')
        self.sfx.append({"t": round(t, 3), "kind": "pop"})

    def char_life(self, uid: str, mood: str = "happy", t0: float | None = None, mood_change: tuple | None = None) -> None:
        t0 = self.S if t0 is None else t0
        if mood == "worry":
            self.add(f'tl.set("#{uid}-worry",{{opacity:1}},{self.S:.3f});tl.set("#{uid}-happy",{{opacity:0}},{self.S:.3f});')
        if mood_change:
            tm, new = mood_change
            on, off = ("happy", "worry") if new == "happy" else ("worry", "happy")
            self.add(f'tl.to("#{uid}-{on}",{{opacity:1,duration:.2}},{tm:.3f});tl.to("#{uid}-{off}",{{opacity:0,duration:.2}},{tm:.3f});')
        t = t0 + 1.1
        k = 0
        while t < self.S + self.D:
            self.add(f'tl.to("#{uid}-eyes",{{scaleY:.1,svgOrigin:"300 244",duration:.07,yoyo:true,repeat:1}},{t:.3f});')
            t += 2.6 + (k % 3) * 0.6
            k += 1
        reps = max(int(self.D / 1.6), 1)
        self.add(f'tl.to("#{uid}-head",{{rotation:2.2,svgOrigin:"300 300",duration:1.6,yoyo:true,repeat:{reps},ease:"sine.inOut"}},{self.S + .2:.3f});')


def place(x: float, y: float, inner: str, eid: str = "", cls: str = "anchor") -> str:
    idattr = f' id="{eid}"' if eid else ""
    return f'<div class="{cls}"{idattr} style="left:{x:.0f}px;top:{y:.0f}px"><div class="float"><div class="pop">{inner}</div></div></div>'


def dotted_path(pid: str, d: str, color: str = "#E011C8", opacity: float = .6, w: int = 1920, h: int = 1080) -> str:
    return (f'<svg class="abs" style="position:absolute;left:0;top:0" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">'
            f'<defs><mask id="{pid}-m" maskUnits="userSpaceOnUse"><path id="{pid}-mp" d="{d}" stroke="#fff" stroke-width="14" '
            f'pathLength="1" stroke-dasharray="1 1" stroke-dashoffset="1" fill="none"/></mask></defs>'
            f'<path d="{d}" stroke="{color}" stroke-opacity="{opacity}" stroke-width="4" stroke-linecap="round" '
            f'stroke-dasharray="0.1 14" mask="url(#{pid}-m)"/></svg>')


def draw_path(c: Ctx, pid: str, t: float, dur: float = .6) -> None:
    c.add(f'tl.fromTo("#{pid}-mp",{{attr:{{"stroke-dashoffset":1}}}},{{attr:{{"stroke-dashoffset":0}},duration:{dur:.2f},ease:"none"}},{t:.3f});')


def char_svg(c: Ctx, uid: str, variant: str, top: str, x: float, y: float, scale: float = 1.0) -> str:
    illus = c.sc.get("illustration")
    if illus and (c.project / "hf" / illus).exists():
        w = 620 * scale
        return f'<img class="illus" src="{E(illus)}" style="left:{x - w/2:.0f}px;top:{y - w*0.52:.0f}px;width:{w:.0f}px;height:{w:.0f}px"/>'
    return (f'<div class="anchor" style="left:{x:.0f}px;top:{y:.0f}px;transform:translate(-50%,-50%) scale({scale})">'
            f'{character(uid, variant, top)}</div>')


def blobs(c: Ctx, n: int = 3) -> str:
    spots = [(260, 200, 820), (1650, 860, 900), (1500, 160, 620), (350, 900, 700)]
    out = []
    for k, (x, y, s) in enumerate(spots[:n]):
        bid = f"{c.p}-blob{k}"
        out.append(f'<div class="blob" id="{bid}" style="left:{x - s/2}px;top:{y - s/2}px;width:{s}px;height:{s}px"></div>')
        dx, dy = (60, -40, 50, -60)[k], (40, 50, -30, 30)[k]
        c.add(f'tl.to("#{bid}",{{x:{dx},y:{dy},duration:{max(c.D, 1):.2f},ease:"sine.inOut"}},{c.S:.3f});')
    return "".join(out)


# ======================================================================== scene builders
def sc_hook_chaos(c: Ctx) -> str:
    prm = c.sc["params"]
    uid = f"{c.p}-ch"
    slots = [(600, 230), (960, 120), (1330, 210), (1530, 390), (390, 410), (1450, 600),
             (470, 610), (740, 340), (1200, 330), (1290, 470)]
    pills = prm.get("pills", [])[:10]
    out = [blobs(c), lineart_room(), char_svg(c, uid, prm.get("character", "male"), prm.get("top", "cyan"), 960, 650)]
    t = c.S + 0.55
    for k, txt in enumerate(pills):
        x, y = slots[k]
        eid = f"{c.p}-p{k}"
        cls = "pill blur" if k in (3, 7) else "pill"
        out.append(place(x, y, f'<div class="{cls}">{E(txt)}</div>', eid))
        c.pop_in(f"#{eid}", t, sfx=k % 2 == 0)
        c.floaty(f"#{eid}", t + .4, seed=k)
        t += 0.14 if k < 4 else 0.22
    c.char_life(uid, "worry")
    return "".join(out)


def sc_title_reveal(c: Ctx) -> str:
    prm = c.sc["params"]
    b, l = prm.get("bold", ""), prm.get("light", "")
    letters = "".join(f'<span class="wm-b wl">{E(ch)}</span>' for ch in b) + "".join(
        f'<span class="wm-l wl">{E(ch)}</span>' for ch in l)
    sub_id = f"{c.p}-sub"
    out = [
        f'<div class="blob" id="{c.p}-glow" style="left:560px;top:140px;width:800px;height:800px"></div>',
        blobs(c, 2),
        place(960, 500, f'<div class="wordmark" id="{c.p}-wm">{letters}</div>', f"{c.p}-wma"),
        place(960, 640, f'<div class="subtitle" id="{sub_id}"></div>', f"{c.p}-suba"),
        place(190, 96, f'<div class="logo-card" style="padding:12px 18px"><img src="assets/logo.png" width="210"/></div>', f"{c.p}-logo"),
    ]
    t = c.S + 0.15
    # tracking tightens (skill §3.2) via per-letter transforms: letter-spacing tweens stutter under frame capture
    n_letters = len(b) + len(l)
    c.add(f'tl.fromTo("#{c.p}-wm .wl",{{x:(i)=>(i-{(n_letters - 1) / 2:.2f})*46,opacity:0}},{{x:0,opacity:1,duration:.8,ease:"power3.out",stagger:{{each:.012,from:"center"}}}},{t:.3f});')
    c.add(f'tl.fromTo("#{c.p}-wm",{{scale:1.15}},{{scale:1,duration:.8,ease:"power3.out"}},{t:.3f});')
    c.add(f'tl.fromTo("#{c.p}-glow",{{scale:.7,opacity:.4}},{{scale:1.15,opacity:1,duration:{c.D:.2f},ease:"sine.inOut"}},{c.S:.3f});')
    c.sfx.append({"t": round(t, 3), "kind": "whoosh"})
    c.pop_in(f"#{c.p}-logo", c.S + .5, sfx=False)
    if prm.get("subtitle"):
        c.typewrite(sub_id, prm["subtitle"], c.S + 1.0)
    c.floaty(f"#{c.p}-wma", c.S + 1, amp=4)
    return "".join(out)


def sc_node_orbit(c: Ctx) -> str:
    nodes = c.sc["params"].get("nodes", [])[:3]
    xs = [420, 960, 1500]
    out = [blobs(c, 2)]
    if c.sc["params"].get("title"):
        out.append(place(960, 170, f'<div class="cap" style="font-size:40px;color:#9FC6CF">{E(c.sc["params"]["title"])}</div>', f"{c.p}-ttl"))
        c.pop_in(f"#{c.p}-ttl", c.S + .3, sfx=False)
    for k, nd in enumerate(nodes):
        eid = f"{c.p}-n{k}"
        t = c.cue(nd.get("cue") or nd.get("label"), c.spread(len(nodes), k))
        ring = (f'<svg class="abs" id="{eid}-ring" style="position:absolute;left:-55px;top:-55px" width="320" height="320" viewBox="0 0 320 320">'
                f'<defs><linearGradient id="{eid}-g" x1="0" x2="1"><stop offset="0" stop-color="#F28BE3"/><stop offset="1" stop-color="#B79AF0"/></linearGradient></defs>'
                f'<circle cx="160" cy="160" r="150" fill="none" stroke="rgba(160,230,240,.18)" stroke-width="2"/>'
                f'<circle id="{eid}-arc" cx="160" cy="160" r="150" fill="none" stroke="url(#{eid}-g)" stroke-width="6" stroke-linecap="round" pathLength="1" stroke-dasharray="0.28 1" stroke-dashoffset="0.28"/></svg>')
        inner = f'<div style="position:relative">{ring}<div class="node glass">{icon(nd.get("icon","spark"), 92, "#5FD6E6", 1.6)}</div></div>'
        out.append(place(xs[k], 520, inner, eid))
        out.append(place(xs[k], 730, f'<div class="cap">{E(nd.get("label",""))}</div>', f"{eid}-c"))
        c.pop_in(f"#{eid}", t)
        c.draw_icon(f"#{eid}", t)
        c.add(f'tl.fromTo("#{eid}-arc",{{opacity:0,attr:{{"stroke-dashoffset":0.28}},rotation:-120,svgOrigin:"160 160"}},{{opacity:1,attr:{{"stroke-dashoffset":0}},rotation:20,svgOrigin:"160 160",duration:.9,ease:"power2.inOut"}},{t:.3f});')
        c.pop_in(f"#{eid}-c", t + .25, sfx=False)
        c.floaty(f"#{eid}", t + .5, seed=k)
    c.add(f'tl.fromTo("#{c.p} .cam2",{{x:40}},{{x:-40,duration:{c.D:.2f},ease:"sine.inOut"}},{c.S:.3f});')
    return "".join(out)


def sc_glass_ui(c: Ctx) -> str:
    prm = c.sc["params"]
    phone = prm.get("phone")
    L, T, W, H = (150, 150, 1230, 780) if phone else (260, 150, 1400, 780)
    side = "".join(icon(n, 40, "#E8F7FA", 1.8) for n in ("chart", "users", "calendar", "book", "gear"))
    cards = prm.get("cards", [])[:4]
    cw = (W - 118 - 80 - 24 * (max(len(cards), 1) - 1)) / max(len(cards), 1)
    card_html = "".join(
        f'<div class="gw-card" id="{c.p}-c{k}" style="left:{158 + k * (cw + 24):.0f}px;top:130px;width:{cw:.0f}px">'
        f'<div class="gw-k">{E(cd.get("k",""))}</div><div class="gw-v">{E(str(cd.get("v","")))}</div></div>'
        for k, cd in enumerate(cards))
    rows = prm.get("rows", [])[:5]
    row_html = "".join(
        f'<div class="gw-row" id="{c.p}-r{k}" style="left:158px;top:{330 + k * 82}px">'
        f'<div class="gw-rl">{E(r.get("label",""))}</div><div class="gw-bar"><div class="gw-fill" id="{c.p}-f{k}" style="width:{max(min(float(r.get("value",50)),100),2)}%"></div></div>'
        f'<div class="gw-pct">{int(float(r.get("value",50)))}%</div></div>'
        for k, r in enumerate(rows))
    win = (f'<div class="glass-win" id="{c.p}-win" style="left:{L}px;top:{T}px;width:{W}px;height:{H}px">'
           f'<div class="gw-side">{side}</div><div class="gw-head"><span style="font-size:30px"><b style="color:#E011C8;font-weight:800">Skill</b>'
           f'<span style="color:#5FD6E6">Scholar</span></span><span class="gw-title">{E(prm.get("window_title",""))}</span></div>'
           f'{card_html}{row_html}</div>')
    out = [blobs(c, 2), f'<div style="position:absolute;left:0;top:0;width:1920px;height:1080px;perspective:1600px">{win}</div>']
    c.add(f'tl.fromTo("#{c.p}-win",{{opacity:0,y:60,rotationY:-14}},{{opacity:1,y:0,rotationY:-6,duration:.7,ease:"power3.out"}},{c.S + .1:.3f});')
    c.add(f'tl.to("#{c.p}-win",{{rotationY:4,scale:1.04,duration:{max(c.D - .8, 1):.2f},ease:"sine.inOut"}},{c.S + .8:.3f});')
    c.sfx.append({"t": round(c.S + .1, 3), "kind": "whoosh"})
    for k, cd in enumerate(cards):
        t = c.cue(cd.get("k"), c.S + .6 + k * .18)
        c.add(f'tl.fromTo("#{c.p}-c{k}",{{opacity:0,y:20}},{{opacity:1,y:0,duration:.35,ease:"back.out(1.5)"}},{t:.3f});')
    for k, r in enumerate(rows):
        t = c.cue(r.get("cue") or r.get("label"), c.spread(len(rows), k))
        c.add(f'tl.fromTo("#{c.p}-r{k}",{{opacity:0,x:-30}},{{opacity:1,x:0,duration:.35,ease:"power2.out"}},{t:.3f});')
        c.add(f'tl.fromTo("#{c.p}-f{k}",{{scaleX:0}},{{scaleX:1,duration:.9,ease:"power2.out"}},{t + .2:.3f});')
        c.sfx.append({"t": round(t, 3), "kind": "pop"})
    if phone:
        t = c.cue(phone.get("cue") or phone.get("title"), c.S + c.D * .45)
        out.append(f'<div class="phone" id="{c.p}-ph" style="left:1450px;top:210px"><div class="ph-in">'
                   f'<div class="ph-t">{E(phone.get("title",""))}</div><div class="ph-big">{E(str(phone.get("big","")))}</div>'
                   f'<div class="ph-c">{E(phone.get("caption",""))}</div></div></div>')
        c.add(f'tl.fromTo("#{c.p}-ph",{{opacity:0,x:260,rotation:6}},{{opacity:1,x:0,rotation:0,duration:.6,ease:"power3.out"}},{t:.3f});')
        c.add(f'tl.to("#{c.p}-ph",{{y:-14,duration:1.4,yoyo:true,repeat:{max(int(c.D/1.4),1)},ease:"sine.inOut"}},{t + .6:.3f});')
        c.sfx.append({"t": round(t, 3), "kind": "whoosh"})
    return "".join(out)


def sc_connection(c: Ctx) -> str:
    prm = c.sc["params"]
    lf, rt = prm.get("left", {}), prm.get("right", {})
    out = [blobs(c), lineart_room(),
           '<div class="blob" style="left:180px;top:230px;width:700px;height:700px;background-image:url(assets/blob_stage.png)"></div>',
           '<div class="blob" style="left:1060px;top:230px;width:700px;height:700px;background-image:url(assets/blob_stage.png)"></div>',
           char_svg(c, f"{c.p}-a", lf.get("character", "male"), lf.get("top", "cyan"), 520, 560, .9),
           char_svg(c, f"{c.p}-b", rt.get("character", "female"), rt.get("top", "magenta"), 1400, 560, .9)]
    d = "M520 880 C 760 960, 1160 960, 1400 880"
    out.append(dotted_path(f"{c.p}-dp", d))
    out.append(place(520, 950, f'<div class="pill">{E(lf.get("label",""))}</div>', f"{c.p}-la"))
    out.append(place(1400, 950, f'<div class="pill">{E(rt.get("label",""))}</div>', f"{c.p}-lb"))
    ta = c.cue(lf.get("label"), c.S + .5)
    tb = c.cue(rt.get("label"), max(ta + .8, c.S + 1.2))
    c.pop_in(f"#{c.p}-la", ta)
    c.pop_in(f"#{c.p}-lb", tb)
    draw_path(c, f"{c.p}-dp", ta + .2, max(tb - ta, .6))
    if prm.get("center_icon"):
        tc = c.cue(prm.get("center_label"), tb + 1.0)
        out.append(place(960, 330, f'<div class="node">{icon(prm["center_icon"], 100)}</div>', f"{c.p}-ci"))
        c.pop_in(f"#{c.p}-ci", tc)
        c.draw_icon(f"#{c.p}-ci", tc)
        c.floaty(f"#{c.p}-ci", tc + .5)
        out.append(dotted_path(f"{c.p}-arcL", "M600 420 Q 760 300 860 330", "#5FD6E6", .8))
        out.append(dotted_path(f"{c.p}-arcR", "M1320 420 Q 1160 300 1060 330", "#5FD6E6", .8))
        draw_path(c, f"{c.p}-arcL", tc + .2, .5)
        draw_path(c, f"{c.p}-arcR", tc + .2, .5)
        if prm.get("center_label"):
            out.append(place(960, 480, f'<div class="cap">{E(prm["center_label"])}</div>', f"{c.p}-cl"))
            c.pop_in(f"#{c.p}-cl", tc + .3, sfx=False)
    c.char_life(f"{c.p}-a")
    c.char_life(f"{c.p}-b")
    for k in (0, 1):
        c.floaty(f"#{c.p}-l{'ab'[k]}", c.S + 1, seed=k)
    return "".join(out)


def sc_process_path(c: Ctx) -> str:
    steps = c.sc["params"].get("steps", [])[:5]
    n = len(steps)
    gap = 460
    W = max(1920, 360 * 2 + (n - 1) * gap)
    x0 = (W - (n - 1) * gap) / 2
    xs = [x0 + k * gap for k in range(n)]
    y = 560
    out = [blobs(c), f'<div id="{c.p}-strip" style="position:absolute;left:0;top:0;width:{W}px;height:1080px">']
    for k in range(n - 1):
        sgn = -1 if k % 2 == 0 else 1
        d = f"M{xs[k]:.0f} {y} C {xs[k] + 150:.0f} {y + sgn * 280}, {xs[k + 1] - 150:.0f} {y + sgn * 280}, {xs[k + 1]:.0f} {y}"
        out.append(dotted_path(f"{c.p}-d{k}", d, w=W))
    times = []
    for k, st in enumerate(steps):
        eid = f"{c.p}-n{k}"
        t = c.cue(st.get("cue") or st.get("label"), c.spread(n, k))
        if times and t < times[-1] + .6:
            t = times[-1] + .6
        times.append(t)
        out.append(place(xs[k], y, f'<div class="node">{icon(st.get("icon","spark"), 96)}</div>', eid))
        cy = y - 175 if k % 2 == 0 else y + 175
        out.append(place(xs[k], cy, f'<div class="cap">{E(st.get("label",""))}</div>', f"{eid}-c"))
        c.pop_in(f"#{eid}", t)
        c.draw_icon(f"#{eid}", t)
        c.pop_in(f"#{eid}-c", t + .2, sfx=False)
        c.floaty(f"#{eid}", t + .5, seed=k)
        if k > 0:
            draw_path(c, f"{c.p}-d{k - 1}", t - .45, .45)
        if W > 1920:
            pan = min(max(xs[k] - 960, 0), W - 1920)
            c.add(f'tl.to("#{c.p}-strip",{{x:{-pan:.0f},duration:.8,ease:"power2.inOut"}},{t - .3:.3f});')
            if k > 0:
                c.sfx.append({"t": round(t - .3, 3), "kind": "whoosh"})
    out.append("</div>")
    return "".join(out)


def sc_stat_reveal(c: Ctx) -> str:
    prm = c.sc["params"]
    val = float(prm.get("value", 0))
    dec = int(prm.get("decimals", 0))
    pre, suf = prm.get("prefix", ""), prm.get("suffix", "")
    t = c.cue(prm.get("cue"), c.S + .5)
    zero = f"{pre}{0:.{dec}f}{suf}"
    out = [blobs(c, 4),
           place(960, 400, f'<div class="stat" id="{c.p}-num">{E(zero)}</div>', f"{c.p}-na"),
           place(960, 545, f'<div class="stat-bar" id="{c.p}-bar"></div>', f"{c.p}-ba"),
           place(960, 690, f'<div class="stat-cap">{E(prm.get("caption",""))}</div>', f"{c.p}-cap"),
           place(960, 980, f'<div class="source">Source: {E(prm.get("source",""))}</div>', f"{c.p}-src")]
    if prm.get("icon"):
        out.append(place(330, 400, f'<div class="node sm">{icon(prm["icon"], 54)}</div>', f"{c.p}-ic"))
        c.pop_in(f"#{c.p}-ic", c.S + .3)
        c.draw_icon(f"#{c.p}-ic", c.S + .3)
        c.floaty(f"#{c.p}-ic", c.S + .7)
    # the counter sits at zero from the start and counts up on the spoken number (never a blank stage)
    c.pop_in(f"#{c.p}-na", c.S + .45)
    c.add(f'countUp(tl,"#{c.p}-num",{val},{dec},{json.dumps(pre)},{json.dumps(suf)},{t:.3f},1.4);')
    c.add(f'tl.fromTo("#{c.p}-bar",{{scaleX:0}},{{scaleX:1,duration:1.2,ease:"power2.out"}},{t:.3f});')
    c.pop_in(f"#{c.p}-cap", min(c.cue(prm.get("caption"), t + .6), t + .9), sfx=False)
    c.pop_in(f"#{c.p}-src", c.S + 1.0, sfx=False)
    c.floaty(f"#{c.p}-na", c.S + 1.0, amp=4)
    return "".join(out)


def sc_concept_card(c: Ctx) -> str:
    prm = c.sc["params"]
    pts = prm.get("points", [])[:4]
    uid = f"{c.p}-ch"
    head_id = f"{c.p}-h"
    rows = "".join(
        f'<div class="row" id="{c.p}-pt{k}" style="position:absolute;left:70px;top:{250 + k * 140}px">'
        f'<div class="node sm">{icon(p.get("icon","check"), 52)}</div><div class="typer" id="{c.p}-pt{k}t"></div></div>'
        for k, p in enumerate(pts))
    out = [blobs(c), lineart_room(),
           f'<div class="card" id="{c.p}-card" style="left:120px;top:150px;width:1000px;height:{max(300 + len(pts)*140, 560)}px">'
           f'<div class="heading" id="{head_id}" style="position:absolute;left:70px;top:70px;width:880px"></div>{rows}</div>',
           char_svg(c, uid, prm.get("character", "female"), prm.get("top", "magenta"), 1470, 620, .95)]
    c.add(f'tl.fromTo("#{c.p}-card",{{opacity:0,y:50}},{{opacity:1,y:0,duration:.55,ease:"power3.out"}},{c.S + .1:.3f});')
    c.typewrite(head_id, prm.get("heading", ""), c.S + .45, cps=32)
    last = c.S + .9
    for k, p in enumerate(pts):
        t = max(c.cue(p.get("cue") or p.get("label"), c.spread(len(pts), k)), last + .5)
        last = t
        c.add(f'tl.fromTo("#{c.p}-pt{k}",{{opacity:0,x:-24}},{{opacity:1,x:0,duration:.35,ease:"back.out(1.5)"}},{t:.3f});')
        c.draw_icon(f"#{c.p}-pt{k}", t)
        c.typewrite(f"{c.p}-pt{k}t", p.get("label", ""), t + .15)
    c.char_life(uid)
    c.add(f'tl.to("#{c.p}-card",{{y:-10,duration:2.2,yoyo:true,repeat:{max(int(c.D/2.2),1)},ease:"sine.inOut"}},{c.S + .7:.3f});')
    return "".join(out)


def sc_compare(c: Ctx) -> str:
    prm = c.sc["params"]
    before, after = prm.get("before", [])[:6], prm.get("after", [])[:4]
    spots = [(140, 260, -6), (470, 220, 5), (230, 470, 4), (560, 450, -5), (120, 680, -3), (480, 690, 6)]
    out = [blobs(c),
           place(480, 130, f'<div class="pill muted">{E(prm.get("before_title","Before"))}</div>', f"{c.p}-bt"),
           place(1440, 130, f'<div class="pill">{E(prm.get("after_title","After"))}</div>', f"{c.p}-at"),
           dotted_path(f"{c.p}-div", "M960 120 L960 980", "#7C8B98", .5)]
    c.pop_in(f"#{c.p}-bt", c.S + .3)
    draw_path(c, f"{c.p}-div", c.S + .3, .8)
    hello = c.cue("hello", c.S + c.D * .5)
    tb = c.S + .5
    for k, txt in enumerate(before):
        x, y, rot = spots[k]
        out.append(f'<div class="clutter" id="{c.p}-cl{k}" style="left:{x}px;top:{y}px;transform:rotate({rot}deg)">'
                   f'{E(txt)}<i></i><i class="s"></i></div>')
        t = c.cue(txt, tb + k * .25)
        c.add(f'tl.fromTo("#{c.p}-cl{k}",{{opacity:0,scale:.7}},{{opacity:1,scale:1,duration:.35,ease:"back.out(1.6)"}},{t:.3f});')
        c.add(f'tl.to("#{c.p}-cl{k}",{{y:{-10 if k % 2 else 10},duration:1.3,yoyo:true,repeat:{max(int(c.D/1.3),1)},ease:"sine.inOut"}},{t + .4:.3f});')
        c.add(f'tl.to("#{c.p}-cl{k}",{{opacity:.18,scale:.9,duration:.6,ease:"power2.out"}},{hello:.3f});')
        c.sfx.append({"t": round(t, 3), "kind": "pop"})
    c.pop_in(f"#{c.p}-at", hello)
    ta = hello + .3
    for k, txt in enumerate(after):
        eid = f"{c.p}-af{k}"
        t = max(c.cue(txt, ta + k * .5), ta + k * .35)
        out.append(place(1440, 330 + k * 150, f'<div class="check-row"><div class="node sm" style="width:72px;height:72px">{icon("check", 40)}</div>{E(txt)}</div>', eid))
        c.pop_in(f"#{eid}", t)
        c.draw_icon(f"#{eid}", t)
        c.floaty(f"#{eid}", t + .4, amp=5, seed=k)
    return "".join(out)


def sc_benefits_arc(c: Ctx) -> str:
    prm = c.sc["params"]
    items = prm.get("items", [])[:3]
    uid = f"{c.p}-ch"
    pos = [(1110, 280), (1250, 540), (1110, 800)]
    out = [blobs(c), char_svg(c, uid, prm.get("character", "male"), prm.get("top", "cyan"), 560, 600),
           dotted_path(f"{c.p}-arc", "M780 220 Q 1330 540 780 860", "#B79AF0", .7)]
    draw_path(c, f"{c.p}-arc", c.S + .3, 1.0)
    last = c.S + .5
    for k, it in enumerate(items):
        eid = f"{c.p}-b{k}"
        x, y = pos[k]
        t = max(c.cue(it.get("cue") or it.get("label"), c.spread(3, k)), last + .5)
        last = t
        out.append(place(x, y, f'<div class="node" style="width:150px;height:150px">{icon(it.get("icon","star"), 70)}</div>', eid))
        out.append(f'<div class="anchor-l typer" id="{eid}-t" style="left:{x + 110}px;top:{y}px;font-size:38px"></div>')
        c.pop_in(f"#{eid}", t)
        c.draw_icon(f"#{eid}", t)
        c.typewrite(f"{eid}-t", it.get("label", ""), t + .25)
        c.floaty(f"#{eid}", t + .5, seed=k)
    c.char_life(uid, "worry", mood_change=(c.S + .8, "happy"))
    return "".join(out)


def sc_end_card(c: Ctx) -> str:
    prm = c.sc["params"]
    cfg = load_config()["channel"]
    url = prm.get("url") or channel_url_text(cfg)
    out = [blobs(c, 4),
           place(960, 360, '<div class="logo-card" style="padding:28px 40px"><img src="assets/logo.png" width="560"/></div>', f"{c.p}-logo"),
           place(960, 610, f'<div class="cap" style="font-size:40px">{E(url)}</div>', f"{c.p}-url"),
           place(960, 740, f'<div class="pill big" id="{c.p}-cta">{E(prm.get("cta") or "Subscribe")}</div>', f"{c.p}-ctaa")]
    c.add(f'tl.fromTo("#{c.p}-logo .pop",{{opacity:0,scale:1.12}},{{opacity:1,scale:1,duration:.7,ease:"power3.out"}},{c.S + .15:.3f});')
    c.sfx.append({"t": round(c.S + .15, 3), "kind": "whoosh"})
    c.pop_in(f"#{c.p}-url", c.S + .6, sfx=False)
    c.pop_in(f"#{c.p}-ctaa", c.S + .9)
    c.add(f'tl.to("#{c.p}-cta",{{scale:1.05,boxShadow:"0 0 60px rgba(111,224,234,.6)",duration:.9,yoyo:true,repeat:{max(int(c.D/.9),1)},ease:"sine.inOut"}},{c.S + 1.4:.3f});')
    if prm.get("next"):
        out.append(place(960, 880, f'<div class="source" style="font-size:28px">{E(prm["next"])}</div>', f"{c.p}-nx"))
        c.pop_in(f"#{c.p}-nx", c.S + 1.2, sfx=False)
    c.floaty(f"#{c.p}-logo", c.S + 1, amp=4)
    return "".join(out)


def sc_media_card(c: Ctx) -> str:
    """Magic Hour visual in a glass frame + up to 3 spoken labels (generated image, optionally animated)."""
    prm = c.sc["params"]
    media = prm.get("media") or {}
    if not media.get("image") or not (c.project / "hf" / media["image"]).exists():
        raise PipelineError(f"{c.sc['id']}: media_card has no ingested Magic Hour image (run `visuals --ingest`)")
    labels = prm.get("labels", [])[:3]
    fx, fy, fw, fh, bd = 110, 175, 1100, 619, 10
    ix, iy, iw, ih = fx + bd, fy + bd, fw - 2 * bd, fh - 2 * bd
    first = media.get("first") or media["image"]
    frame = (f'<div class="media-frame" id="{c.p}-fr" style="left:{fx}px;top:{fy}px;width:{fw}px;height:{fh}px">'
             f'<div class="media-in"><img id="{c.p}-img" src="{E(first)}"/>')
    vid_html = ""
    if media.get("video"):
        t0 = c.S + .75
        avail = c.S + c.D - .6 - t0
        vd = float(media.get("video_duration") or 0)
        dur = min(vd, avail)
        if dur >= 1.0:
            last = media.get("last")
            if vd > avail + 0.05:   # clip longer than the scene: freeze on the exact cut frame
                cut = c.project / "hf" / "assets" / f"cut_{c.p}.png"
                run(["ffmpeg", "-y", "-v", "error", "-ss", f"{dur - 0.05:.3f}", "-i", str(c.project / "hf" / media["video"]),
                     "-frames:v", "1", str(cut)])
                last = f"assets/{cut.name}"
            if last:
                frame += f'<img id="{c.p}-last" src="{E(last)}" style="opacity:0"/>'
                c.add(f'tl.set("#{c.p}-last",{{opacity:1}},{t0 + dur - 0.04:.3f});')
            c.root.append(f'<video id="{c.p}-vid" class="clip" src="{E(media["video"])}" muted playsinline '
                          f'data-start="{t0:.3f}" data-duration="{dur:.3f}" data-track-index="2" '
                          f'style="position:absolute;left:{ix}px;top:{iy}px;width:{iw}px;height:{ih}px;object-fit:cover;'
                          f'border-radius:20px;z-index:{11 + c.i * 2}"></video>')
            c.sfx.append({"t": round(t0, 3), "kind": "whoosh"})
    else:   # still image: slow push-in keeps it moving (no static slides)
        c.add(f'tl.fromTo("#{c.p}-img",{{scale:1}},{{scale:1.09,duration:{c.D + OVL:.2f},ease:"sine.inOut"}},{c.S:.3f});')
    frame += "</div></div>"
    out = [blobs(c), frame]
    if prm.get("title"):
        out.append(place(fx + fw / 2, 110, f'<div class="pill muted">{E(prm["title"])}</div>', f"{c.p}-tt"))
        c.pop_in(f"#{c.p}-tt", c.S + .35, sfx=False)
    c.add(f'tl.fromTo("#{c.p}-fr",{{opacity:0,y:40,scale:.96}},{{opacity:1,y:0,scale:1,duration:.6,ease:"power3.out"}},{c.S + .1:.3f});')
    last_t = c.S + .9
    for k, lb in enumerate(labels):
        y = 485 + (k - (len(labels) - 1) / 2) * 170
        out.append(f'<div class="row" id="{c.p}-lb{k}" style="position:absolute;left:1290px;top:{y - 42:.0f}px">'
                   f'<div class="node sm">{icon(lb.get("icon", "check"), 52)}</div>'
                   f'<div class="typer" id="{c.p}-lb{k}t"></div></div>')
        t = max(c.cue(lb.get("cue") or lb.get("label"), c.spread(len(labels), k)), last_t + .5)
        last_t = t
        c.add(f'tl.fromTo("#{c.p}-lb{k}",{{opacity:0,x:30}},{{opacity:1,x:0,duration:.35,ease:"back.out(1.5)"}},{t:.3f});')
        c.draw_icon(f"#{c.p}-lb{k}", t)
        c.typewrite(f"{c.p}-lb{k}t", lb.get("label", ""), t + .15)
        c.sfx.append({"t": round(t, 3), "kind": "pop"})
    return "".join(out)


BUILDERS = {
    "hook_chaos": sc_hook_chaos, "title_reveal": sc_title_reveal, "node_orbit": sc_node_orbit,
    "glass_ui": sc_glass_ui, "connection": sc_connection, "process_path": sc_process_path,
    "stat_reveal": sc_stat_reveal, "concept_card": sc_concept_card, "compare": sc_compare,
    "benefits_arc": sc_benefits_arc, "end_card": sc_end_card, "media_card": sc_media_card,
}


def transition_in(c: Ctx, kind: str, prev_id: str, z: int) -> str:
    """Animate the boundary between the previous scene and this one (skill §3.3)."""
    S, me = c.S, f"#{c.p}"
    extra = ""
    if kind == "shape_wipe":
        # a solid circle of the next scene's colour grows from the corner (no clip-path: heavy-overlay safe)
        wid = f"wipe{c.i}"
        col = "#0F2A36" if c.sc.get("bg") == "dark" else "#F3F8F8"
        extra = (f'<div class="clip" id="{wid}c" data-start="{max(S - .55, 0):.3f}" data-duration="0.75" style="z-index:{z - 1};pointer-events:none">'
                 f'<div id="{wid}" style="position:absolute;left:{1920 - 2300}px;top:{1080 - 2300}px;width:4600px;height:4600px;'
                 f'border-radius:50%;background:{col}"></div></div>')
        c.add(f'tl.fromTo("#{wid}",{{scale:0}},{{scale:1,duration:.55,ease:"power2.in"}},{S - .55:.3f});')
        c.add(f'tl.fromTo("{me}",{{opacity:0}},{{opacity:1,duration:.15,ease:"none"}},{S - .02:.3f});')
    elif kind == "comet_sweep":
        cid = f"comet{c.i}"
        d = "M-80 900 C 500 500, 1300 300, 2000 160"
        extra = (f'<div class="clip" id="{cid}c" data-start="{max(S - .45, 0):.3f}" data-duration="1.2" style="z-index:{z + 1};pointer-events:none">'
                 f'<svg width="1920" height="1080" style="position:absolute;left:0;top:0"><defs><linearGradient id="{cid}g" x1="0" x2="1">'
                 f'<stop offset="0" stop-color="#B79AF0" stop-opacity="0"/><stop offset="1" stop-color="#F28BE3"/></linearGradient></defs>'
                 f'<path id="{cid}t" d="{d}" stroke="url(#{cid}g)" stroke-width="6" fill="none" stroke-linecap="round" pathLength="1" stroke-dasharray="0.25 1" stroke-dashoffset="0.25"/></svg>'
                 f'<div id="{cid}d" style="position:absolute;left:0;top:0;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;'
                 f'background:#fff;box-shadow:0 0 24px 8px rgba(242,139,227,.8);offset-path:path(\'{d}\');offset-distance:0%"></div></div>')
        c.add(f'tl.fromTo("#{cid}t",{{opacity:0,attr:{{"stroke-dashoffset":0.25}}}},{{opacity:1,attr:{{"stroke-dashoffset":-1}},duration:.85,ease:"power2.inOut"}},{S - .4:.3f});')
        c.add(f'tl.fromTo("#{cid}d",{{offsetDistance:"0%"}},{{offsetDistance:"100%",duration:.85,ease:"power2.inOut"}},{S - .4:.3f});')
        c.add(f'tl.fromTo("{me}",{{opacity:0}},{{opacity:1,duration:.4,ease:"power1.inOut"}},{S + .05:.3f});')
    elif kind == "camera_pan":
        c.add(f'tl.to("#{prev_id} .cam",{{x:-700,opacity:0,duration:.6,ease:"power2.inOut"}},{S:.3f});')
        c.add(f'tl.fromTo("{me} .cam",{{x:700}},{{x:0,duration:.6,ease:"power2.inOut"}},{S:.3f});')
        c.add(f'tl.fromTo("{me}",{{opacity:0}},{{opacity:1,duration:.35,ease:"power1.out"}},{S:.3f});')
    elif kind == "push_through":
        c.add(f'tl.to("#{prev_id} .cam",{{scale:1.6,opacity:0,duration:.55,ease:"power2.in"}},{S:.3f});')
        c.add(f'tl.fromTo("{me}",{{opacity:0,scale:.92}},{{opacity:1,scale:1,duration:.5,ease:"power2.out"}},{S + .1:.3f});')
    elif kind in ("blur_drift", "morph_label"):
        c.add(f'tl.to("#{prev_id} .cam",{{y:-70,scale:.97,opacity:0,duration:.5,ease:"power2.in"}},{S:.3f});')
        c.add(f'tl.fromTo("{me}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:.5,ease:"power2.out"}},{S + .1:.3f});')
    if kind not in ("none", "morph_label", "blur_drift"):
        c.sfx.append({"t": round(S, 3), "kind": "whoosh"})
    return extra


JS_HELPERS = """
function typeOn(tl, sel, text, at, dur){ const el=document.querySelector(sel); const o={n:0};
  tl.fromTo(o,{n:0},{n:text.length,duration:dur,ease:"none",onUpdate:()=>{el.textContent=text.slice(0,Math.round(o.n));}},at); }
function countUp(tl, sel, val, dec, pre, suf, at, dur){ const el=document.querySelector(sel); const o={v:0};
  const f=(v)=>pre+v.toLocaleString("en-US",{minimumFractionDigits:dec,maximumFractionDigits:dec})+suf;
  tl.fromTo(o,{v:0},{v:val,duration:dur,ease:"power2.out",onUpdate:()=>{el.textContent=f(o.v);}},at); }
"""


def compose(m: Manifest) -> Path:
    m.require("storyboard", "narration")
    sb = read_json(m.dir / "storyboard" / "storyboard.json")
    tl = read_json(m.dir / "audio" / "timeline.json")
    hf = m.dir / "hf"
    (hf / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    fonts = RENDERER / "node_modules" / "@fontsource" / "manrope" / "files"
    for wgt in (400, 500, 600, 700, 800):
        shutil.copy2(fonts / f"manrope-latin-{wgt}-normal.woff2", hf / "assets" / "fonts")
    shutil.copy2(RENDERER / "node_modules" / "gsap" / "dist" / "gsap.min.js", hf / "assets" / "gsap.min.js")
    shutil.copy2(ensure_logo_assets()["card"], hf / "assets" / "logo.png")
    for name, path in glow_assets().items():
        shutil.copy2(path, hf / "assets" / f"{name}.png")
    mh = m.dir / "assets" / "magic_hour"
    if mh.exists():
        for f in mh.glob("mh_*"):
            shutil.copy2(f, hf / "assets" / f.name)
    css = (RENDERER / "templates" / "skillscholar.css").read_text(encoding="utf-8")

    if len(sb["scenes"]) != len(tl["scenes"]):
        raise PipelineError("storyboard and timeline scene counts differ")
    body, js, sfx = [], [], []
    n = len(sb["scenes"])
    for i, (sc, t) in enumerate(zip(sb["scenes"], tl["scenes"])):
        if sc["id"] != t["id"]:
            raise PipelineError(f"scene order mismatch {sc['id']} vs {t['id']}")
        c = Ctx(i, sc, t, sb, m.dir)
        builder = BUILDERS.get(sc["type"])
        if not builder:
            raise PipelineError(f"no builder for scene type {sc['type']}")
        inner = builder(c)
        z = 10 + i * 2
        extra = ""
        if i > 0:
            extra = transition_in(c, sb["scenes"][i - 1].get("transition_out", "none"), f"s{i - 1}", z)
        # camera drift: constant gentle motion (§3.1)
        if sc["type"] != "media_card":
            c.add(f'tl.fromTo("#{c.p} .cam2",{{scale:1}},{{scale:1.035,duration:{c.D + OVL:.2f},ease:"sine.inOut"}},{c.S:.3f});')
        dur = c.D + (OVL if i < n - 1 else 0)
        body.append(f'<div class="clip scene {sc["bg"]}" id="{c.p}" data-start="{c.S:.3f}" data-duration="{dur:.3f}" '
                    f'data-track-index="{i % 2}" style="z-index:{z}"><div class="cam"><div class="cam2">{inner}</div></div></div>{extra}')
        body.extend(c.root)
        js.append(f"// {sc['id']} {sc['type']} @ {c.S:.2f}s\n" + "\n".join(c.js))
        sfx.extend(c.sfx)

    total = tl["total"]
    doc = f"""<!doctype html>
<html lang="en" data-resolution="landscape">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=1920, height=1080"/>
<title>{E(m.data.get('topic') or m.slug)}</title>
<script src="assets/gsap.min.js"></script>
<style>{css}</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total:.3f}" data-width="1920" data-height="1080" data-fps="30">
{''.join(body)}
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }});
{JS_HELPERS}
{chr(10).join(js)}
tl.set({{}}, {{}}, {total:.3f});
window.__timelines["main"] = tl;
tl.seek(0);
</script>
</body>
</html>
"""
    (hf / "index.html").write_text(doc, encoding="utf-8")
    write_json(hf / "hyperframes.json", {"$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
                                          "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
                                          "media": {"autoProxy": True}})
    write_json(hf / "meta.json", {"id": m.slug, "name": m.data.get("topic") or m.slug})
    # thin out pops that are too close together
    sfx.sort(key=lambda s: s["t"])
    pruned, last = [], {"pop": -9, "whoosh": -9}
    for s in sfx:
        if s["t"] - last[s["kind"]] >= (0.25 if s["kind"] == "pop" else 0.8):
            pruned.append(s)
            last[s["kind"]] = s["t"]
    write_json(m.dir / "audio" / "sfx_cues.json", pruned)
    return hf / "index.html"
