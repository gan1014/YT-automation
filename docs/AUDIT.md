# Environment audit — 2026-12-11

## Skills (SKILL.md files read/assessed)
| Skill | Location | Used for |
|---|---|---|
| skillscholar-video | `.claude/skills/` (project) | **Style source of truth** (read-only): palette, motion, transitions, script formula, timing |
| skillscholar-producer | `.claude/skills/` (project, new) | Orchestrates the full run |
| watch (claude-video plugin) | `~/.claude/plugins/cache/claude-video/watch/0.3.2` | Independent inspection of the rendered MP4 (local engine, no transcription fallback) |
| deep-research | `~/.claude/skills/synced/...` | Verification discipline for research (multi-source) |
| dataviz | built-in | Stat-scene colour/legibility guidance |
| animation-skills (graph, kurzgesagt, stick-figure, ...) | `~/.claude/plugins/synced/...` | Not used: 9:16 reel styles that conflict with the SkillScholar look |
| HyperFrames skills | not installed (`npx hyperframes skills update` failed on git clone) | CLI docs used offline instead (`npx hyperframes docs`) |
| docx/pdf/pptx/xlsx, browser, computer-use, plugin-dev, etc. | various | Not relevant |

## MCP
| Server | Status |
|---|---|
| ElevenLabs (`claude_ai_Elevenlabs_MCP`) | Working. Free tier, 10,000 chars/month (~4 videos). Returns MP3 URL **and word timestamps**. Voice: "Mentor - Warm eLearning Narrator". Test used 60 chars. |
| Magic Hour (`magic-hour`, user scope) | Connected (ping ok). Free tier, **300 credits**. Tools load in fresh/headless sessions (timed out once in a long session). Primary visual generator. |
| Higgsfield | Connected, 0 credits. **Not used** (user decision 2026-12-11). |
| Headless `claude -p` | Can call claude.ai MCP connectors (verified). |

## Tooling
Python 3.11.9, Node 22.19, FFmpeg 8.1.1, Git 2.52, Claude Code 2.1.345, yt-dlp (installed for /watch),
Hyperframes 0.10.33 + bundled Chrome (installed in `renderer/`), GSAP 3.15 + Manrope (local), Docker present (not running, not needed).
Python venv `.venv`: google-api-python-client, google-auth-oauthlib, requests, pillow, numpy, pyyaml.

## Assets & credentials
- Logo: `assets/images/Logo/skills scholar.jpeg` (300x102 RGB JPEG). Original untouched; derived 3x card version in `assets/images/Logo/derived/`.
- YouTube: `credentials/youtube_client_secret.json` = desktop ("installed") OAuth client. No token existed; one-time browser consent required (`orchestrator auth`).
- Existing folders were empty scaffolds; nothing deleted or overwritten (empty README/requirements filled in).

## Gaps found -> resolution
| Gap | Resolution |
|---|---|
| No pipeline code | `orchestrator/` package (validate, narration, composer, render, audio, qc, thumbnail, youtube, CLI) |
| No renderer | Hyperframes composition generator + house-style CSS/SVG components |
| No music/SFX assets | Procedural royalty-free bed + whoosh/pop synthesised per video |
| Visual generation | Magic Hour stage with estimate-first budget cap; if it cannot deliver, the stage is BLOCKED and upload refused (no substitute visuals) |
| Upload channel | Pinned to Hangova_Arena (UCpJaKfSG_h81oBsuRxFvB5g); checked in preflight, before upload and in verification |
| Research skills needed an API key | `research-youtube` runs the installed scripts unmodified with the existing OAuth login |
| Hyperframes lint: heavy overlays risk black frames | Glows are PNGs, no blur/clip-path in compositions |
| AAC true-peak overshoot | Loudnorm to TP-2.5 + limiter |
| No OAuth token | `orchestrator auth` (one-time browser consent) |
