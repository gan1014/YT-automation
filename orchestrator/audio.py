"""Procedural royalty-free music bed + SFX, and the final mix (ducking, loudness) with FFmpeg."""
from __future__ import annotations

import json
import re
import wave
from pathlib import Path

import numpy as np

from .core import Manifest, PipelineError, load_config, media_duration, read_json, run

SR = 48000


def _write_wav(path: Path, data: np.ndarray) -> None:
    data = np.clip(data, -1, 1)
    if data.ndim == 1:
        data = data[:, None]
    pcm = (data * 32767).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(pcm.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _read_wav_mono(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        raw = w.readframes(w.getnframes())
        ch = w.getnchannels()
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    return a.reshape(-1, ch).mean(axis=1)


def _onepole_lp(x: np.ndarray, alpha: float) -> np.ndarray:
    # vectorised-enough IIR via cumulative filtering in blocks
    y = np.empty_like(x)
    acc = 0.0
    for i in range(0, len(x), 4096):
        blk = x[i:i + 4096]
        out = np.empty_like(blk)
        for j, v in enumerate(blk):
            acc += alpha * (v - acc)
            out[j] = acc
        y[i:i + 4096] = out
    return y


def synth_music(seconds: float, seed: int = 7) -> np.ndarray:
    """Calm optimistic bed, 104 BPM, Cmaj7 - G6 - Am7 - Fmaj9, soft pad + pluck arpeggio."""
    rng = np.random.default_rng(seed)
    bpm = 104
    beat = 60 / bpm
    bar = 4 * beat
    n = int(seconds * SR)
    t = np.arange(n) / SR
    chords = [  # MIDI notes
        [48, 55, 59, 64, 67], [43, 50, 55, 59, 64], [45, 52, 55, 60, 64], [41, 48, 55, 57, 64],
    ]
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)  # noqa: E731
    pad = np.zeros(n, np.float32)
    seg = 2 * bar
    xf = 0.8
    k = 0
    while k * seg < seconds + seg:
        a, b = k * seg - xf, (k + 1) * seg + xf
        i0, i1 = max(int(a * SR), 0), min(int(b * SR), n)
        if i0 >= n:
            break
        tt = t[i0:i1]
        env = np.clip((tt - a) / xf, 0, 1) * np.clip((b - tt) / xf, 0, 1)
        chord = chords[k % 4]
        s = np.zeros_like(tt)
        for note in chord:
            f = hz(note)
            for det in (-0.12, 0.12):
                s += np.sin(2 * np.pi * f * (1 + det / 100) * tt + rng.uniform(0, 6.28)) * 0.5
            s += 0.15 * np.sin(2 * np.pi * 2 * f * tt)
        pad[i0:i1] += (s / len(chord)) * env
        k += 1
    pad *= 0.5 + 0.08 * np.sin(2 * np.pi * 0.11 * t)  # slow movement

    pluck = np.zeros(n, np.float32)
    step = beat / 2
    pattern = [0, 2, 3, 4, 3, 2, 1, 2]
    j = 0
    while j * step < seconds:
        st = j * step
        chord = chords[int(st // seg) % 4]
        note = chord[pattern[j % 8] % len(chord)] + 12
        f = hz(note)
        i0 = int(st * SR)
        L = min(int(0.9 * SR), n - i0)
        if L <= 0:
            break
        tt = np.arange(L) / SR
        pluck[i0:i0 + L] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 6) * (0.9 if j % 2 == 0 else 0.6)
        j += 1
    sub = np.zeros(n, np.float32)
    for k in range(int(seconds // seg) + 1):
        i0 = int(k * seg * SR)
        if i0 >= n:
            break
        L = min(int(seg * SR), n - i0)
        tt = np.arange(L) / SR
        sub[i0:i0 + L] = np.sin(2 * np.pi * hz(chords[k % 4][0] - 12) * tt) * 0.35 * np.minimum(tt / 0.3, 1)

    left = 0.55 * pad + 0.22 * pluck + 0.3 * sub
    right = 0.55 * pad + 0.22 * np.roll(pluck, int(0.012 * SR)) + 0.3 * sub
    mix = np.stack([left, right], axis=1)
    fade = np.ones(n)
    fi, fo = int(1.5 * SR), int(3.0 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.linspace(1, 0, fo)
    mix *= fade[:, None]
    return (mix / (np.abs(mix).max() + 1e-9) * 0.8).astype(np.float32)


def _whoosh(rng) -> np.ndarray:
    L = int(0.55 * SR)
    tt = np.linspace(0, 1, L)
    noise = rng.standard_normal(L).astype(np.float32)
    env = np.sin(np.pi * tt) ** 2
    lo = _onepole_lp(noise, 0.04)
    hi = noise - _onepole_lp(noise, 0.25)
    mixw = (lo * (1 - tt) + 0.35 * hi * tt) * env
    return mixw / (np.abs(mixw).max() + 1e-9)


def _pop() -> np.ndarray:
    L = int(0.12 * SR)
    tt = np.arange(L) / SR
    f = 900 * np.exp(-tt * 18) + 380
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-tt * 38)).astype(np.float32)


def build_tracks(m: Manifest) -> dict:
    tl = read_json(m.dir / "audio" / "timeline.json")
    total = tl["total"]
    n = int(total * SR) + SR
    narr = np.zeros(n, np.float32)
    for sc in tl["scenes"]:
        clip = _read_wav_mono(m.dir / sc["clip"])
        i0 = int((sc["start"] + sc["audio_offset"]) * SR)
        narr[i0:i0 + len(clip)] += clip[: n - i0]
    _write_wav(m.dir / "audio" / "narration.wav", narr[: int(total * SR)])

    music = synth_music(total)
    _write_wav(m.dir / "audio" / "music.wav", music)

    rng = np.random.default_rng(3)
    sfx = np.zeros(n, np.float32)
    cues_p = m.dir / "audio" / "sfx_cues.json"
    cues = read_json(cues_p) if cues_p.exists() else []
    wh, pp = _whoosh(rng), _pop()
    for c in cues:
        s = wh if c["kind"] == "whoosh" else pp
        g = 0.55 if c["kind"] == "whoosh" else 0.35
        i0 = max(int(c["t"] * SR) - (len(s) // 2 if c["kind"] == "whoosh" else 0), 0)
        L = min(len(s), n - i0)
        sfx[i0:i0 + L] += s[:L] * g
    _write_wav(m.dir / "audio" / "sfx.wav", sfx[: int(total * SR)])
    return {"total": total, "sfx_cues": len(cues)}


def mix(m: Manifest) -> Path:
    cfg = load_config()["audio"]
    a = m.dir / "audio"
    tl = read_json(a / "timeline.json")
    graph = (
        f"[1:a]volume={cfg['music_gain_db']}dB[mus];"
        f"[0:a]asplit=2[n1][n2];"
        f"[mus][n1]sidechaincompress=threshold=0.02:ratio=8:attack=25:release=450:makeup=1[duck];"
        f"[2:a]volume={cfg['sfx_gain_db'] + 12}dB,pan=stereo|c0=c0|c1=c0[fx];"
        f"[n2]pan=stereo|c0=c0|c1=c0[vo];"
        f"[vo][duck][fx]amix=inputs=3:normalize=0:duration=longest,acompressor=threshold=0.063:ratio=3:attack=5:release=120:makeup=1[out]"
    )
    premix = a / "premix.wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(a / "narration.wav"), "-i", str(a / "music.wav"),
         "-i", str(a / "sfx.wav"), "-filter_complex", graph, "-map", "[out]", "-ar", "48000",
         "-t", f"{tl['total']:.3f}", str(premix)])
    # two-pass loudnorm
    # AAC encoding overshoots by ~0.5-1 dB, so normalise to TP-1 and brick-wall limit below that
    target = f"I={cfg['target_lufs']}:TP={cfg['true_peak_db'] - 1.0}:LRA=11"
    p1 = run(["ffmpeg", "-hide_banner", "-i", str(premix), "-af", f"loudnorm={target}:print_format=json",
              "-f", "null", "-"]).stderr
    js = json.loads(re.findall(r"\{[^{}]+\}", p1)[-1])
    final = a / "final_mix.wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(premix), "-af",
         f"loudnorm={target}:measured_I={js['input_i']}:measured_TP={js['input_tp']}:"
         f"measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true,"
         f"aresample=192000,alimiter=limit={10 ** ((cfg['true_peak_db'] - 1.2) / 20):.4f}:attack=1:release=60:level=disabled,aresample=48000",
         "-ar", "48000", "-ac", "2", str(final)])
    return final


def mux(m: Manifest) -> Path:
    r = m.dir / "render"
    video = r / "video_silent.mp4"
    audio = m.dir / "audio" / "final_mix.wav"
    if not video.exists() or not audio.exists():
        raise PipelineError("mux needs render/video_silent.mp4 and audio/final_mix.wav")
    tl = read_json(m.dir / "audio" / "timeline.json")
    out = r / "final.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{tl['total']:.3f}",
         "-movflags", "+faststart", str(out)])
    if abs(media_duration(out) - tl["total"]) > 0.5:
        raise PipelineError("muxed duration does not match timeline")
    return out
