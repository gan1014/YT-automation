"""Validators for the Claude-authored stage files. Each returns (errors, warnings).

Rules come from .claude/skills/skillscholar-video/SKILL.md (read-only source of truth)."""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse

from .core import load_config, read_json, video_cfg

BEATS = ["hook", "pivot", "who", "proof", "how", "differentiator", "before_after", "cta"]
BEAT_SHARE = {  # skill §1.1 (before_after+cta = 24 %)
    "hook": .08, "pivot": .05, "who": .08, "proof": .20, "how": .20, "differentiator": .15,
    "before_after+cta": .24,
}
SCENE_TYPES = {
    "hook_chaos", "title_reveal", "node_orbit", "glass_ui", "connection", "process_path",
    "stat_reveal", "concept_card", "compare", "benefits_arc", "end_card", "media_card",
}
PLAN_FIELDS = ("visual", "animation", "camera")   # storyboard planning fields required on every scene
TRANSITIONS = {"comet_sweep", "camera_pan", "shape_wipe", "push_through", "morph_label", "blur_drift", "none"}
ICON_NAMES = {
    "brain", "clock", "book", "chart", "target", "check", "bulb", "calendar", "laptop", "users",
    "rocket", "star", "gear", "puzzle", "chat", "shield", "trophy", "cards", "pen", "play",
    "search", "heart", "flag", "layers", "mic", "code", "globe", "coin", "cap", "repeat",
    "list", "spark", "bolt", "eye", "link", "phone", "mail", "lock", "sun", "moon",
}

_WORD = re.compile(r"[a-z0-9']+")


def words(text: str) -> list[str]:
    return _WORD.findall(text.lower().replace("’", "'"))


def _label_in_vo(label: str, vo: str) -> bool:
    vo_w = set(words(vo))
    lw = [w for w in words(label) if len(w) > 2 or w.isdigit()]
    if not lw:
        return True
    hit = sum(1 for w in lw if w in vo_w or w.rstrip("s") in vo_w or (w + "s") in vo_w)
    return hit / len(lw) >= 0.6


# ---------------------------------------------------------------- research
def validate_research(p: Path) -> tuple[list[str], list[str]]:
    e, w = [], []
    d = read_json(p)
    for k in ("topic", "angle", "audience_problem", "claims", "candidates"):
        if not d.get(k):
            e.append(f"research: missing '{k}'")
    if len(d.get("candidates", [])) < 3:
        e.append("research: need >= 3 candidate topics with scores")
    claims = d.get("claims", [])
    if len(claims) < 4:
        e.append("research: need >= 4 verified claims")
    ids = set()
    for c in claims:
        cid = c.get("id")
        if not cid or cid in ids:
            e.append(f"research: claim id missing/duplicate: {cid}")
        ids.add(cid)
        if c.get("verified") is not True:
            e.append(f"research: claim {cid} not verified")
        srcs = c.get("sources", [])
        domains = {urlparse(s.get("url", "")).netloc.lower().removeprefix("www.") for s in srcs}
        domains.discard("")
        if len(domains) < 2:
            e.append(f"research: claim {cid} needs >= 2 sources from distinct domains")
        for s in srcs:
            if not str(s.get("url", "")).startswith("http"):
                e.append(f"research: claim {cid} has a source without URL")
    return e, w


# ---------------------------------------------------------------- script
def validate_script(p: Path, research: Path | None = None) -> tuple[list[str], list[str]]:
    cfg = video_cfg(p.parent.parent)
    e, w = [], []
    d = read_json(p)
    scenes = d.get("scenes", [])
    if not scenes:
        return ["script: no scenes"], w
    claim_ids = set()
    if research and research.exists():
        claim_ids = {c["id"] for c in read_json(research).get("claims", [])}

    seen, order = set(), []
    total = 0
    beat_words: dict[str, int] = {}
    for s in scenes:
        sid, beat, vo = s.get("id"), s.get("beat"), s.get("vo", "").strip()
        if not sid or sid in seen:
            e.append(f"script: scene id missing/duplicate {sid}")
        seen.add(sid)
        if beat not in BEATS:
            e.append(f"script: {sid} invalid beat '{beat}'")
            continue
        order.append(BEATS.index(beat))
        n = len(words(vo))
        if n < 4:
            e.append(f"script: {sid} VO too short")
        if len(vo) > 900:
            e.append(f"script: {sid} VO over 900 chars; split the scene")
        total += n
        beat_words[beat] = beat_words.get(beat, 0) + n
        for cid in s.get("claim_ids", []):
            if claim_ids and cid not in claim_ids:
                e.append(f"script: {sid} cites unknown claim '{cid}'")
    if order != sorted(order):
        e.append("script: beats out of 7-beat order (hook, pivot, who, proof, how, differentiator, before_after, cta)")
    for b in BEATS:
        if b not in beat_words:
            e.append(f"script: missing beat '{b}'")

    # word budget: D x 2.1 minus ~6 s of end card/breaths (skill §7.2)
    budget = cfg["target_seconds"] * cfg["words_per_second"] - 6
    if not (budget * 0.85 <= total <= budget * 1.12):
        e.append(f"script: {total} words, budget {budget:.0f} (allowed {budget*0.85:.0f}-{budget*1.12:.0f})")

    hook_vo = " ".join(s["vo"] for s in scenes if s.get("beat") == "hook")
    all_vo = " ".join(s.get("vo", "") for s in scenes)
    if all_vo.count("?") != 1 or "?" not in hook_vo:
        e.append("script: exactly one question, and it must be in the hook")
    hook_words = len(words(hook_vo))
    if not (7 <= hook_words <= 14):
        e.append(f"script: hook is {hook_words} words; brand/topic reveal must land at 4-7 s (7-14 words)")
    ba = " ".join(s["vo"] for s in scenes if s.get("beat") == "before_after").lower()
    if "goodbye" not in ba or "hello" not in ba:
        e.append("script: before_after beat needs the single 'say goodbye to ... hello to ...' pair")
    if all_vo.lower().count("goodbye") != 1:
        e.append("script: 'goodbye' must appear exactly once")
    if scenes[-1].get("beat") != "cta":
        e.append("script: last scene must be the CTA")
    cta_words = len(words(scenes[-1].get("vo", "")))
    if cta_words > 30:
        w.append(f"script: CTA scene is {cta_words} words; keep it short")

    # beat shares (guidance; warn only)
    if total:
        merged = dict(beat_words)
        merged["before_after+cta"] = merged.pop("before_after", 0) + merged.pop("cta", 0)
        for b, share in BEAT_SHARE.items():
            if b == "hook":
                continue  # hook is governed by the 4-7 s reveal rule
            actual = merged.get(b, 0) / total
            if abs(actual - share) > 0.08:
                w.append(f"script: beat '{b}' is {actual:.0%} of words (target {share:.0%})")
    if not any(s.get("claim_ids") for s in scenes):
        e.append("script: no scene cites a verified claim")
    return e, w


# ---------------------------------------------------------------- storyboard
def _items(params: dict) -> list:
    for k in ("nodes", "steps", "items", "points", "labels", "pills", "before", "after"):
        if isinstance(params.get(k), list):
            return params[k]
    return []


def scene_labels(s: dict) -> list[str]:
    """Every on-screen text element a scene will show (derived from params)."""
    prm, t = s.get("params", {}), s.get("type")
    out: list[str] = []
    if t == "hook_chaos":
        out += prm.get("pills", [])
    for k in ("nodes", "steps", "items", "points", "labels"):  # glass_ui rows/cards are UI mock data, not labels
        out += [x.get("label", "") for x in prm.get(k, []) if isinstance(x, dict)]
    if t == "connection":
        out += [prm.get("left", {}).get("label", ""), prm.get("right", {}).get("label", ""), prm.get("center_label", "")]
    if t == "compare":
        out += prm.get("after", [])
    if t == "concept_card":
        out.append(prm.get("heading", ""))
    return [x for x in out if x]


# ---------------------------------------------------------------- on-screen numbers (must be researched)
_NUMTOK = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
_SMALL = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
          "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]


def _digits(text: str) -> set[str]:
    """Digit sequences in text, normalised: 1,000 -> 1000; 3.50 -> 3.5; 25% -> 25."""
    out = set()
    for tok in _NUMTOK.findall(str(text)):
        tok = tok.replace(",", "")
        if "." in tok:
            tok = tok.rstrip("0").rstrip(".")
        out.add(tok)
    return out


def _backing(text: str) -> set[str]:
    """Numbers a text supports: its digit sequences plus zero-twenty written as words."""
    ws = set(words(str(text)))
    return _digits(text) | {str(i) for i, w in enumerate(_SMALL) if w in ws}


def screen_texts(s: dict) -> list[str]:
    """Every string a scene draws, including UI mock data and counters (scene_labels covers the rest)."""
    prm, t = s.get("params", {}), s.get("type")
    out = list(scene_labels(s))
    if t == "glass_ui":
        out.append(prm.get("window_title", ""))
        out += [f"{c.get('k', '')} {c.get('v', '')}" for c in prm.get("cards", []) if isinstance(c, dict)]
        out += [f"{r.get('label', '')} {int(float(r.get('value', 50)))}%" for r in prm.get("rows", [])
                if isinstance(r, dict)]
        ph = prm.get("phone") or {}
        out += [str(ph.get(k, "")) for k in ("title", "big", "caption")]
    if t == "stat_reveal":
        dec = int(prm.get("decimals", 0))
        out.append(f"{prm.get('prefix', '')}{float(prm.get('value', 0)):.{dec}f}{prm.get('suffix', '')}")
        out += [prm.get("caption", ""), prm.get("source", "")]
    if t == "title_reveal":
        out += [prm.get("bold", ""), prm.get("light", ""), prm.get("subtitle", "")]
    if t == "end_card":
        out += [prm.get("cta", ""), prm.get("next", "")]
    return [str(x) for x in out if str(x).strip()]


def validate_storyboard(p: Path, script: Path) -> tuple[list[str], list[str]]:
    e, w = [], []
    sb = read_json(p)
    sc = {s["id"]: s for s in read_json(script)["scenes"]}
    scenes = sb.get("scenes", [])
    ids = [s.get("id") for s in scenes]
    if ids != list(sc.keys()):
        e.append("storyboard: scene ids must match script scenes exactly and in order")
    dark_run, has_three = 0, False
    rp = p.parent.parent / "research" / "research.json"
    research_nums = set()
    if rp.exists():
        for c in read_json(rp).get("claims", []):
            research_nums |= _backing(c.get("claim", ""))
    for i, s in enumerate(scenes):
        sid, typ, bg = s.get("id"), s.get("type"), s.get("bg")
        prm = s.get("params", {})
        if typ not in SCENE_TYPES:
            e.append(f"storyboard: {sid} unknown type '{typ}'")
        if bg not in ("light", "dark"):
            e.append(f"storyboard: {sid} bg must be light|dark")
        dark_run = dark_run + 1 if bg == "dark" else 0
        if dark_run > 2:
            e.append(f"storyboard: {sid} makes >2 consecutive dark scenes")
        if s.get("transition_out", "none") not in TRANSITIONS:
            e.append(f"storyboard: {sid} transition '{s.get('transition_out')}' not in allowed list")
        vo = sc.get(sid, {}).get("vo", "")
        vo_nums = _backing(vo)
        for text in screen_texts(s):
            for n in sorted(_digits(text) - research_nums - vo_nums):
                e.append(f"storyboard: {sid} shows the number {n} ('{text}') but no research claim or spoken line in"
                         " this scene supports it")
        for text in scene_labels(s):
            limit = 9 if typ == "concept_card" and text == prm.get("heading") else 6
            if len(text.split()) > limit:
                e.append(f"storyboard: {sid} label over 6 words: '{text}'")
            is_heading = typ == "concept_card" and text == prm.get("heading")
            if typ != "hook_chaos" and not is_heading and not _label_in_vo(text, vo):
                e.append(f"storyboard: {sid} label '{text}' is not spoken in this scene's VO")
        for it in _items(prm):
            if isinstance(it, dict) and it.get("icon") and it["icon"] not in ICON_NAMES:
                e.append(f"storyboard: {sid} unknown icon '{it['icon']}'")
        n = len(_items(prm))
        if typ in ("node_orbit", "benefits_arc") and n == 3:
            has_three = True
        if typ in ("node_orbit", "benefits_arc") and n != 3:
            e.append(f"storyboard: {sid} {typ} needs exactly 3 items (rule of three)")
        if typ == "process_path" and not (3 <= n <= 5):
            e.append(f"storyboard: {sid} process_path needs 3-5 steps")
        if typ == "title_reveal" and bg != "dark":
            e.append(f"storyboard: {sid} title_reveal must be dark")
        for f in PLAN_FIELDS:
            if len(str(s.get(f, "")).split()) < 3:
                e.append(f"storyboard: {sid} needs a '{f}' direction (>= 3 words)")
        if typ == "media_card":
            gen = s.get("generate") or {}
            if bg != "light":
                e.append(f"storyboard: {sid} media_card must be light")
            if n > 3:
                e.append(f"storyboard: {sid} media_card takes at most 3 labels")
            if len(str(gen.get("image_prompt", "")).split()) < 12:
                e.append(f"storyboard: {sid} media_card needs generate.image_prompt (>= 12 words, no text in image)")
            if gen.get("motion_prompt") is not None and len(str(gen["motion_prompt"]).split()) < 6:
                e.append(f"storyboard: {sid} generate.motion_prompt too short (one subject motion + one camera move)")
            if not prm.get("media"):
                w.append(f"storyboard: {sid} media_card has no params.media yet (filled by `visuals --ingest`)")
    if scenes:
        if scenes[0].get("type") not in ("hook_chaos", "stat_reveal"):
            e.append("storyboard: first scene must be hook_chaos or stat_reveal")
        if len(scenes) > 1 and scenes[1].get("type") != "title_reveal":
            e.append("storyboard: second scene must be the title_reveal (pivot)")
        if scenes[-1].get("type") != "end_card":
            e.append("storyboard: last scene must be end_card")
    if not has_three:
        e.append("storyboard: needs a 3-item node_orbit or benefits_arc (rule of three)")
    mc = [s for s in scenes if s.get("type") == "media_card"]
    if not 2 <= len(mc) <= 6:
        e.append(f"storyboard: needs 2-6 media_card scenes for generated visuals (has {len(mc)})")
    for a, b in zip(scenes, scenes[1:]):
        if a.get("type") == b.get("type") == "media_card":
            e.append(f"storyboard: {a.get('id')}/{b.get('id')} two media_card scenes in a row (slideshow)")
    if not any(s.get("type") == "glass_ui" for s in scenes):
        w.append("storyboard: no glass_ui scene (skill favours one product/UI proof scene)")
    return e, w


# ---------------------------------------------------------------- metadata
def validate_metadata(p: Path) -> tuple[list[str], list[str]]:
    e, w = [], []
    m = read_json(p)
    t = m.get("title", "")
    if not (20 <= len(t) <= 100):
        e.append(f"metadata: title length {len(t)} (20-100)")
    if len(t) > 70:
        w.append("metadata: title over 70 chars may truncate")
    for k in ("title", "description"):
        if "<" in m.get(k, "") or ">" in m.get(k, ""):
            e.append(f"metadata: '<' or '>' not allowed in {k}")
    if not (200 <= len(m.get("description", "")) <= 5000):
        e.append("metadata: description must be 200-5000 chars")
    tags = m.get("tags", [])
    if not (5 <= len(tags) <= 30):
        e.append("metadata: 5-30 tags")
    if sum(len(x) + (2 if " " in x else 0) for x in tags) + max(len(tags) - 1, 0) > 500:
        e.append("metadata: tags exceed 500 chars")
    th = m.get("thumbnail", {})
    if not th.get("headline") or len(th.get("headline", "").split()) > 5:
        e.append("metadata: thumbnail.headline required, <= 5 words")
    return e, w
