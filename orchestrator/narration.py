"""Narration ingest: download ElevenLabs MCP clips, build the master timeline and captions."""
from __future__ import annotations

import os
import re
from pathlib import Path

import requests

from .core import Manifest, PipelineError, load_config, media_duration, read_json, retry, run, video_cfg, write_json
from .validate import words as _words

LEAD = 0.35        # silence before VO in each scene (entrance animations breathe)
TAIL = 0.45        # breath after VO
END_TAIL = 3.2     # music-only tail on the end card (skill §4: last 2-3 s music only)
END_MIN = 5.0      # end card >= 4 s (skill §4); keep margin


def _download(url: str, dest: Path) -> None:
    def go():
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        if len(r.content) < 2000:
            raise PipelineError("audio download too small")
        dest.write_bytes(r.content)
    retry(go, load_config()["retries"]["network"], f"download {dest.name}")


def ingest(m: Manifest) -> dict:
    m.require("script")
    script = read_json(m.dir / "script" / "script.json")
    tts_dir = m.dir / "audio" / "tts"
    clips_dir = m.dir / "audio" / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    errors = []
    t = 0.0
    out_scenes = []
    for i, sc in enumerate(script["scenes"]):
        sid = sc["id"]
        rec_p = tts_dir / f"{sid}.json"
        if not rec_p.exists():
            errors.append(f"missing TTS record {rec_p.name}")
            continue
        rec = read_json(rec_p)
        mp3 = clips_dir / f"{sid}.mp3"
        if not mp3.exists() or mp3.stat().st_size < 2000:
            if not rec.get("url"):
                errors.append(f"{sid}: TTS record has no url")
                continue
            _download(rec["url"], mp3)
        wav = clips_dir / f"{sid}.wav"
        run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ar", "48000", "-ac", "1", str(wav)])
        dur = media_duration(wav)
        # the clip must say what the script says
        spoken = _words(" ".join(wd.get("text", "") for wd in rec.get("words", [])))
        want = _words(sc["vo"])
        if not rec.get("words"):
            errors.append(f"{sid}: TTS record has no word timestamps")
            continue
        overlap = len(set(spoken) & set(want)) / max(len(set(want)), 1)
        if overlap < 0.9:
            errors.append(f"{sid}: narration text does not match script ({overlap:.0%} overlap)")
        lead = 0.25 if i == 0 else LEAD
        is_end = i == len(script["scenes"]) - 1
        dur_scene = lead + dur + (END_TAIL if is_end else TAIL)
        if is_end:
            dur_scene = max(dur_scene, END_MIN)
        if i == 0:
            dur_scene = max(dur_scene, 4.0)  # pivot reveal lands >= 4 s
        wds = [{"text": wd["text"], "start": round(t + lead + float(wd["start"]), 3),
                "end": round(t + lead + float(wd["end"]), 3)}
               for wd in rec["words"] if wd.get("type", "word") == "word"]
        out_scenes.append({
            "id": sid, "beat": sc["beat"], "start": round(t, 3), "duration": round(dur_scene, 3),
            "audio_offset": lead, "clip": str(wav.relative_to(m.dir)).replace("\\", "/"),
            "clip_duration": round(dur, 3), "words": wds,
        })
        t += dur_scene
    if errors:
        raise PipelineError("narration ingest failed:\n  " + "\n  ".join(errors))

    cfg = video_cfg(m.dir)
    if len(out_scenes) > 1 and not (4.0 <= out_scenes[1]["start"] <= 7.0):
        raise PipelineError(f"pivot reveal at {out_scenes[1]['start']:.2f}s; must be 4-7 s. Shorten/lengthen the hook VO.")
    if not os.environ.get("SSP_TEST_ALLOW_SHORT") and not (cfg["min_seconds"] <= t <= cfg["max_seconds"]):
        raise PipelineError(f"total runtime {t:.1f}s outside {cfg['min_seconds']}-{cfg['max_seconds']}s; adjust script length")
    timeline = {"total": round(t, 3), "fps": cfg["fps"], "scenes": out_scenes}
    write_json(m.dir / "audio" / "timeline.json", timeline)
    write_srt(timeline, m.dir / "captions" / "captions.en.srt")
    return timeline


def _fmt(ts: float) -> str:
    ms = int(round(ts * 1000))
    h, ms = divmod(ms, 3_600_000)
    mi, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{mi:02}:{s:02},{ms:03}"


def write_srt(timeline: dict, dest: Path) -> None:
    cues = []
    for sc in timeline["scenes"]:
        chunk: list[dict] = []
        for wd in sc["words"]:
            chunk.append(wd)
            text = " ".join(x["text"] for x in chunk)
            if len(text) >= 38 or re.search(r"[.?!,;:]$", wd["text"]) and len(chunk) >= 3 or len(chunk) >= 8:
                cues.append((chunk[0]["start"], chunk[-1]["end"], text))
                chunk = []
        if chunk:
            cues.append((chunk[0]["start"], chunk[-1]["end"], " ".join(x["text"] for x in chunk)))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        for n, (a, b, txt) in enumerate(cues, 1):
            b = max(b, a + 0.6)
            f.write(f"{n}\n{_fmt(a)} --> {_fmt(b)}\n{txt}\n\n")
