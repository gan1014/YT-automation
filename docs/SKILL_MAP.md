# Skill execution map

Every SKILL.md below was read in full on 2026-12-11. The producer skill
(`.claude/skills/skillscholar-producer/SKILL.md`) tells the headless run to read and apply each at its stage.
"Mechanism" says how it is actually used, so nothing is listed that the pipeline does not use.

| Stage | Skill | Path | Mechanism |
|---|---|---|---|
| Style authority (all stages) | skillscholar-video | `D:\AUTO_YOUTUBE_SYSTEM\.claude\skills\skillscholar-video\SKILL.md` | Read-only; encoded in validators (beats, 2.1 wps, 4-7 s pivot, palette) and composer |
| Orchestration | skillscholar-producer | `D:\AUTO_YOUTUBE_SYSTEM\.claude\skills\skillscholar-producer\SKILL.md` | Loaded by `produce.ps1` headless run |
| YouTube topic research | youtube-topic-researcher | `D:\AI_WORKSPACE\Skills\edu-video-skills\youtube-data-skills\youtube-topic-researcher\SKILL.md` | Its `scripts/research_topic.py` runs unmodified via `orchestrator research-youtube` with OAuth (no API key) |
| Trend research | youtube-trending-scanner | `...\youtube-data-skills\youtube-trending-scanner\SKILL.md` | `scripts/scan_trending.py`, same bridge |
| Competitor / audience | youtube-competitor-analyzer, youtube-comment-miner | `...\youtube-data-skills\youtube-competitor-analyzer\SKILL.md`, `...\youtube-comment-miner\SKILL.md` | Method applied to outlier data from the two scans (channels, formats, gaps); audience questions via WebSearch |
| Educational research workflow | edu-video-research-script | `D:\AI_WORKSPACE\Skills\edu-video-skills\edu-video-research-script\SKILL.md` | Stages 1-7: topic scoring, outliers, gaps, fact ledger, 5 hooks, TTS-safe text |
| Fact verification | sk-facts | `...\shorts-kit-editorial\.claude\skills\sk-facts\SKILL.md` | Tiered sources, read originals; enforced by `validate research` (2 independent domains per claim) |
| General research method | deep-research | `C:\Users\Ganesh\.claude\skills\synced\...\deep-research\SKILL.md` | Multi-source cross-checking discipline (subagent fan-out not used, for cost) |
| YouTube strategy, hooks, script, SEO, thumbnail, metadata | claude-youtube (youtube) | `D:\AI_WORKSPACE\Skills\edu-video-skills\claude-youtube\SKILL.md` + `sub-skills\hook.md, script.md, seo.md, thumbnail.md, metadata.md` | Read at script and metadata stages; quality gates (specificity, data grounding) |
| Hook remixing | hook-mining | `...\ootto-hooks\hook-mining\SKILL.md` | Keep-the-structure / swap-the-words rule applied to outlier titles and hooks; never verbatim |
| Narration writing | sk-narration | `...\shorts-kit-editorial\.claude\skills\sk-narration\SKILL.md` | Full stops for pauses, spoken numbers, whole-track listen equivalent = transcript check in `narration` |
| Storyboard and shots | video-shotcraft, motion-doctrine | `D:\AI_WORKSPACE\Skills\agents-skills\video-shotcraft\SKILL.md`, `...\motion-doctrine\SKILL.md` | Planning fields `visual/animation/camera` (validated), motion on every scene |
| Generation prompts | cinematic-image-prompting, cinematic-video-prompting, model-adaptation | `...\director-skills-main\director-skills-main\skills\...\SKILL.md` | Magic Hour image and image-to-video prompts: one subject motion + one camera move, no text |
| Visual generation | Magic Hour MCP | `mcp__magic-hour__*` (60 tools) | `generate_image`, `create_video_from_image`, estimates; ingested by `orchestrator visuals --ingest` |
| Narration audio | ElevenLabs MCP | `mcp__claude_ai_Elevenlabs_MCP__*` | `creative_generate_speech` with word timestamps, then `orchestrator narration` |
| Rendering | hyperframes | `D:\AI_WORKSPACE\Skills\agents-skills\hyperframes\SKILL.md` | Render contract obeyed by the composer (timed clips, root-level `<video>`, lint must pass) |
| Media rules | media-use | `D:\AI_WORKSPACE\Skills\agents-skills\media-use\SKILL.md` | Logos never redrawn; music under VO; local procedural music/SFX (no HeyGen account) |
| Captions | captions-overlay | `D:\AI_WORKSPACE\Skills\agents-skills\captions-overlay\SKILL.md` | Captions as an overlay: uploaded SRT track, no reserved band in layouts |
| Sound design | sound-effects | `D:\AI_WORKSPACE\Skills\agents-skills\sound-effects\SKILL.md` | SFX only on visible actions (composer cues), ducked bed, -14 LUFS |
| Charts and stats | dataviz | built-in | Stat-scene colour and legibility |
| Visual QA | watch | `C:\Users\Ganesh\.claude\plugins\cache\claude-video\watch\0.3.2\skills\watch\SKILL.md` | `watch.py` on final.mp4 (local engine), frames read by the reviewer |

Not used, and why: animation-skills (9:16 reel styles that conflict with the house style),
director short-film/screenplay/character-bible skills (fiction workflows), sk-brief/sk-scene (Remotion/bun
project layout this pipeline does not have), find-skills, browser and computer-use skills, docs/pdf/pptx/xlsx/docx,
and Higgsfield (excluded by the user).
