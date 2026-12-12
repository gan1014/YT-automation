# SkillScholar autonomous video studio

One command produces a ~3-minute 1080p SkillScholar explainer and uploads it as **PRIVATE** to the pinned channel (Hangova_Arena):

```powershell
D:\AUTO_YOUTUBE_SYSTEM\produce.cmd                                   # pick a topic automatically
D:\AUTO_YOUTUBE_SYSTEM\produce.cmd -Topic "The Feynman technique" -Duration 240   # topic + length (16:9 only)
D:\AUTO_YOUTUBE_SYSTEM\produce.cmd -Resume 20261211-150000           # resume an unfinished project
```

Exit code 0 only when the YouTube API confirms `privacyStatus = private`.

## How it works

`produce.ps1` runs preflight, creates `projects/<slug>/`, then starts Claude Code headless with the
`skillscholar-producer` skill. Claude does the creative stages and calls the deterministic Python stages,
which validate each hand-off and refuse to continue on a broken rule.

| # | Stage | Done by | Output |
|---|---|---|---|
| 1 | YouTube topic + trend scans (installed youtube-data skills via OAuth), research, fact verification (2 independent sources per claim) | `orchestrator research-youtube` + Claude (WebSearch/WebFetch) | `research/youtube/`, `research/research.json` |
| 2 | Script (skillscholar-video 7-beat formula, 2.1 wps, 4-7 s reveal) | Claude, validated by `orchestrator validate` | `script/script.json` |
| 3 | Storyboard (11 scene types, transitions, cues) | Claude, validated | `storyboard/storyboard.json` |
| 4 | Generated visuals (2-6 media cards; images, optional image-to-video) | Magic Hour MCP -> `orchestrator visuals --ingest` (budget cap, verification) | `assets/magic_hour/`, `assets/asset_manifest.json` |
| 5 | Narration with word timestamps | ElevenLabs MCP -> `orchestrator narration` | `audio/`, `captions/captions.en.srt` |
| 6 | Composition | `orchestrator compose` (Hyperframes HTML + GSAP, lint) | `hf/index.html` |
| 7 | Render 1920x1080 30 fps | Hyperframes CLI (retries) | `render/video_silent.mp4` |
| 8 | Music bed, SFX, ducking, -14 LUFS, mux | Python + FFmpeg | `render/final.mp4` |
| 9 | Thumbnail 1280x720 | Hyperframes snapshot | `thumbnail/thumbnail.jpg` |
| 10 | SEO metadata, chapters, sources | Claude + `orchestrator metadata` | `metadata/metadata.json` |
| 11 | QC (format, loudness, true peak, black/frozen frames, dead air, sync, captions, rules) | `orchestrator qc` | `reports/qc_report.json` |
| 12 | Visual review of every QC frame + `watch` skill pass | Claude | `reports/visual_review.json` |
| 13 | Upload (hard-coded private), captions, thumbnail | `orchestrator upload` | manifest `youtube` |
| 14 | Verify privacy/upload status via API | `orchestrator verify`, `final-check` | `reports/youtube_verification.json` |

Every stage is recorded in `projects/<slug>/manifest.json` and `reports/production.log`.
The upload gate requires every stage done, QC passed and visual review passed **on the same file hash**.

## One-time setup (already done on this machine)

- Python venv: `.venv` (`requirements.txt`), Node packages: `renderer/` (Hyperframes 0.10.33, GSAP, Manrope).
- YouTube OAuth: `.venv\Scripts\python.exe -m orchestrator auth` opens Google consent once and stores
  `credentials/youtube_token.json`.
- Claude Code permissions for the headless run: `.claude/settings.json`.

## Useful commands

```powershell
.venv\Scripts\python.exe -m orchestrator preflight
.venv\Scripts\python.exe -m orchestrator status <slug>
.venv\Scripts\python.exe -m orchestrator preview <slug> --at 2,8,20
```

## Skills used per stage

See `docs/SKILL_MAP.md`.

## Rules sources

- Style: `.claude/skills/skillscholar-video/SKILL.md` (read-only)
- Orchestration: `.claude/skills/skillscholar-producer/SKILL.md`
- Defaults: `config/channel.yaml`
