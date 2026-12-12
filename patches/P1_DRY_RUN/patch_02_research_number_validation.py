"""P1-02: every number drawn on screen must be backed by the research (or spoken in that scene's narration).

Target: D:\\AUTO_YOUTUBE_SYSTEM\\orchestrator\\validate.py
  - new helpers after scene_labels() (line 163): _digits, _backing, screen_texts
  - validate_storyboard() (line 180): one new check per scene
Problem (baseline): s05 glass_ui rows rendered invented percentages (Rereading 25%, Practice testing 90%). The
validator skipped glass_ui rows/cards and stat_reveal values entirely ("UI mock data, not labels").
Change: collect every string a scene draws (labels, glass_ui window title/cards/rows (rows always render as N%),
phone mockup, stat_reveal value+caption, title_reveal, end_card). Each digit sequence must appear in a research
claim's text, or be spoken in that scene's VO (digits or zero-twenty as words, e.g. "4 Steps" with "four steps").
Otherwise: storyboard error. QC re-runs validate_storyboard, so the same rule also gates upload.
Number words in labels ("Example One") are not checked (they come from spoken VO already).

Usage: python patch_02_research_number_validation.py --dry-run | --apply
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _patchlib import main  # noqa: E402

VALIDATE = Path(r"D:\AUTO_YOUTUBE_SYSTEM\orchestrator\validate.py")

HELPERS = '''    return [x for x in out if x]


# ---------------------------------------------------------------- on-screen numbers (must be researched)
_NUMTOK = re.compile(r"(?<![\\w.])\\d[\\d,]*(?:\\.\\d+)?")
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
'''

CHECK = '''        vo = sc.get(sid, {}).get("vo", "")
        vo_nums = _backing(vo)
        for text in screen_texts(s):
            for n in sorted(_digits(text) - research_nums - vo_nums):
                e.append(f"storyboard: {sid} shows the number {n} ('{text}') but no research claim or spoken line in"
                         " this scene supports it")
'''

TARGETS = [{
    "path": VALIDATE,
    "sha256": "ece5168b12e4bfaba51989627857b3a2eec9123c24d753b9c242ba90511a1078",
    "kind": "py",
    "edits": [
        ("    return [x for x in out if x]\n", HELPERS, "new helpers after scene_labels()"),
        ("    dark_run, has_three = 0, False\n",
         "    dark_run, has_three = 0, False\n"
         "    rp = p.parent.parent / \"research\" / \"research.json\"\n"
         "    research_nums = set()\n"
         "    if rp.exists():\n"
         "        for c in read_json(rp).get(\"claims\", []):\n"
         "            research_nums |= _backing(c.get(\"claim\", \"\"))\n",
         "validate_storyboard(): load research numbers"),
        ('        vo = sc.get(sid, {}).get("vo", "")\n', CHECK, "validate_storyboard(): per-scene number check"),
    ],
}]

if __name__ == "__main__":
    sys.exit(main(Path(__file__).name, TARGETS, sys.argv[1:]))
