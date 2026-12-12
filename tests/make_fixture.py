"""Create an offline test project exercising every scene type (dummy tone audio, synthetic word timings).
Usage: .venv\\Scripts\\python.exe tests\\make_fixture.py  -> prints slug"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from orchestrator.__main__ import main  # noqa: E402
from orchestrator.core import PROJECTS, Manifest, write_json  # noqa: E402

SCENES = [
    ("s01", "hook", "Ever tried to learn something new and forgot nearly all of it a week later?",
     {"type": "hook_chaos", "bg": "light", "params": {"pills": ["Flashcards", "Notes", "Highlights", "Videos", "Re-reading", "Cramming", "Podcasts", "Summaries"]}, "transition_out": "shape_wipe"}),
    ("s02", "pivot", "Enter spaced repetition, a simple method backed by over a century of memory research.",
     {"type": "title_reveal", "bg": "dark", "params": {"bold": "Spaced", "light": "Repetition", "subtitle": "Remember more, study less"}, "transition_out": "comet_sweep", "chapter": "What is spaced repetition"}),
    ("s03", "who", "It works for students, for professionals learning new tools, and for anyone picking up a language.",
     {"type": "node_orbit", "bg": "dark", "params": {"nodes": [{"label": "Students", "icon": "cap"}, {"label": "Professionals", "icon": "laptop"}, {"label": "Language Learners", "icon": "globe"}]}, "transition_out": "push_through", "chapter": "Who it helps"}),
    ("s04", "proof", "In one large study, learners who spaced their reviews retained far more than those who crammed. Here is what a weekly review plan looks like in practice.",
     {"type": "glass_ui", "bg": "dark", "params": {"window_title": "Weekly Review Plan", "cards": [{"k": "Cards due", "v": "24"}, {"k": "Streak", "v": "12 days"}, {"k": "Retention", "v": "91%"}], "rows": [{"label": "Day 1 review", "value": 100}, {"label": "Day 3 review", "value": 80}, {"label": "Week 1 review", "value": 60}, {"label": "Month 1 review", "value": 30}], "phone": {"title": "Today", "big": "24", "caption": "cards to review"}}, "transition_out": "shape_wipe", "chapter": "The evidence"}),
    ("s05", "proof", "Research summarised by cognitive scientists shows spacing can improve long term retention by around fifty percent.",
     {"type": "stat_reveal", "bg": "light", "params": {"value": 50, "suffix": "%", "caption": "better long-term retention with spaced practice", "source": "Cepeda et al., 2006 (illustrative)", "icon": "brain", "cue": "fifty"}, "transition_out": "blur_drift"}),
    ("s06", "how", "It connects what you learn today with what you review tomorrow, so memory and practice stay in sync.",
     {"type": "connection", "bg": "light", "params": {"left": {"label": "Learn Today", "character": "male", "top": "cyan"}, "right": {"label": "Review Tomorrow", "character": "female", "top": "magenta"}, "center_icon": "repeat", "center_label": "Memory"}, "transition_out": "camera_pan", "chapter": "How it works"}),
    ("s07", "how", "The process is simple. Learn the material, test yourself, review after one day, then after three days, then after a week.",
     {"type": "process_path", "bg": "light", "params": {"steps": [{"label": "Learn", "icon": "book"}, {"label": "Test Yourself", "icon": "check"}, {"label": "One Day", "icon": "calendar"}, {"label": "Three Days", "icon": "clock"}, {"label": "A Week", "icon": "flag"}]}, "transition_out": "blur_drift"}),
    ("s08", "differentiator", "The key idea is active recall. Ask yourself questions, answer from memory, and check what you missed.",
     {"type": "concept_card", "bg": "light", "params": {"heading": "Active recall beats re-reading", "points": [{"label": "Ask questions", "icon": "chat"}, {"label": "Answer from memory", "icon": "brain"}, {"label": "Check what you missed", "icon": "search"}]}, "transition_out": "shape_wipe", "chapter": "The secret ingredient"}),
    ("s09", "before_after", "So say goodbye to cramming and endless highlights, and hello to clear notes, steady progress and real confidence.",
     {"type": "compare", "bg": "light", "params": {"before": ["Cramming", "Endless highlights", "Re-reading", "Panic"], "after": ["Clear notes", "Steady progress", "Real confidence"]}, "transition_out": "blur_drift", "chapter": "Before and after"}),
    ("s10", "before_after", "You will remember more, study less, and feel ready when it counts.",
     {"type": "benefits_arc", "bg": "light", "params": {"items": [{"label": "Remember more", "icon": "brain"}, {"label": "Study less", "icon": "clock"}, {"label": "Feel ready", "icon": "trophy"}]}, "transition_out": "blur_drift"}),
    ("s11", "cta", "Subscribe to SkillScholar for more skills that stick.",
     {"type": "end_card", "bg": "light", "params": {"cta": "Subscribe", "next": "Next: The Feynman Technique"}, "transition_out": "none"}),
]


def tone(dest: Path, seconds: float) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=220:duration={seconds:.2f}",
                    "-af", "volume=0.05", "-ar", "44100", str(dest)], check=True)


def run() -> str:
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        main(["new", "--topic", "fixture"])
    slug = buf.getvalue().strip().splitlines()[-1]
    d = PROJECTS / slug
    write_json(d / "research" / "research.json", {
        "topic": "Spaced repetition (fixture)", "angle": "test", "audience_problem": "forgetting",
        "candidates": [{"topic": "a", "score": 1}, {"topic": "b", "score": 1}, {"topic": "c", "score": 1}],
        "claims": [{"id": f"c{k}", "claim": "x", "verified": True, "sources": [
            {"title": "A", "url": f"https://example.org/{k}"}, {"title": "B", "url": f"https://example.com/{k}"}]} for k in range(4)]})
    write_json(d / "script" / "script.json", {"scenes": [
        {"id": i, "beat": b, "vo": vo, "claim_ids": ["c0"] if b == "proof" else []} for i, b, vo, _ in SCENES]})
    write_json(d / "storyboard" / "storyboard.json", {"scenes": [{"id": i, **sb} for i, _b, _vo, sb in SCENES]})
    write_json(d / "metadata" / "metadata.json", {
        "title": "Spaced Repetition: Remember More, Study Less (Fixture)",
        "description_body": "Fixture description. " * 20, "tags": ["spaced repetition", "study tips", "learning", "memory", "active recall"],
        "thumbnail": {"headline": "Remember More, Study Less", "highlight": "Remember", "sub": "Spaced repetition", "icon": "brain"}})
    m = Manifest(slug)
    for s in ("research", "script", "storyboard"):
        m.mark(s, "done")
    m.mark("visuals", "skipped", reason="fixture")
    clips = d / "audio" / "clips"
    clips.mkdir(parents=True, exist_ok=True)
    for sid, _b, vo, _sb in SCENES:
        ws = vo.split()
        dur = len(ws) / 2.4
        tone(clips / f"{sid}.mp3", dur)
        t, words = 0.0, []
        for w in ws:
            words.append({"text": w, "type": "word", "start": round(t, 3), "end": round(t + 0.36, 3)})
            t += 1 / 2.4
        write_json(d / "audio" / "tts" / f"{sid}.json", {"scene_id": sid, "url": "file://fixture", "words": words})
    return slug


if __name__ == "__main__":
    print(run())
