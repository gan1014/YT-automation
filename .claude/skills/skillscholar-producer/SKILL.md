---
name: skillscholar-producer
description: Autonomous end-to-end SkillScholar YouTube production - YouTube/trend research, fact verification, script, storyboard, Magic Hour visuals, ElevenLabs narration, Hyperframes render, FFmpeg mix, thumbnail, SEO metadata, QC, visual review and a verified PRIVATE upload to Hangova_Arena. Use when asked to produce/make/publish a SkillScholar video, or when produce.ps1 starts a run with a project slug.
---

# SkillScholar Producer

You are the production lead. You do the creative stages and the MCP generation calls; Python commands
validate every hand-off and refuse to continue on a broken rule. Never ask the user to do a production
step. Project root `D:\AUTO_YOUTUBE_SYSTEM`; run commands with **Bash** from that root:
`.venv/Scripts/python.exe -m orchestrator <command> <slug>` (below: `$PY -m orchestrator ...`).

## Hard rules

1. **Private only.** Upload only with `$PY -m orchestrator upload` (privacy hard-coded `private`, channel
   pinned to Hangova_Arena `UCpJaKfSG_h81oBsuRxFvB5g`). Never schedule, never change privacy, never delete
   or edit other videos, never touch channel settings.
2. **Never skip or soften a failed check.** Fix the cause in your own files (research, script, storyboard,
   metadata, requests.json) and re-run. Never edit `orchestrator/`, `config/`, `.claude/` or `credentials/`.
3. **No fake output.** Visuals come from Magic Hour; if Magic Hour cannot deliver (credits, errors),
   run `visuals <slug> --status blocked --reason "..."`, finish every independent stage, and stop before
   upload. Never claim a stage you did not complete.
4. **Credits.** Never call `checkout_create`/`create_credit_checkout` or buy anything. Estimate before every
   Magic Hour generation; keep total <= `magic_hour.max_credits_per_video` and leave `reserve_credits`.
   ElevenLabs: `generations_count: 1`, never re-call a generation whose status is unknown: poll it.
5. **Style.** `.claude/skills/skillscholar-video/SKILL.md` is the visual and script authority (read-only).
   The original SkillScholar logo is placed by the pipeline; never generate a logo.
6. Every spoken fact comes from `research.json` with >= 2 independent sources (no invented statistics).

## Skill execution map (read each SKILL.md at its stage and apply it; record use in the stage notes)

| Stage | Skill (path) | Use |
|---|---|---|
| Style authority | `.claude/skills/skillscholar-video/SKILL.md` | beats, timing, palette, motion, transitions |
| Topic / trend / competitor data | `D:/AI_WORKSPACE/Skills/edu-video-skills/youtube-data-skills/youtube-topic-researcher/SKILL.md`, `.../youtube-trending-scanner/SKILL.md`, `.../youtube-competitor-analyzer/SKILL.md` | run via `research-youtube` (OAuth, no API key), read the JSON, apply the report method |
| Research workflow | `D:/AI_WORKSPACE/Skills/edu-video-skills/edu-video-research-script/SKILL.md` (stages 1-7) | topic scoring, outlier analysis, audience gaps, fact ledger, 5 hooks |
| Fact verification | `D:/AI_WORKSPACE/Skills/edu-video-skills/shorts-kit-editorial/.claude/skills/sk-facts/SKILL.md` | tiered sources, read originals, verified/contested/unverified |
| Hooks / retention | `D:/AI_WORKSPACE/Skills/edu-video-skills/claude-youtube/sub-skills/hook.md`, `.../script.md`, `.../references/retention-scripting-guide.md`; `.../ootto-hooks/hook-mining/SKILL.md` (remix rules) | hook candidates, pattern interrupts |
| Narration writing | `.../shorts-kit-editorial/.claude/skills/sk-narration/SKILL.md` | TTS-safe text, full stops for pauses, spoken numbers |
| Storyboard / shots | `D:/AI_WORKSPACE/Skills/agents-skills/video-shotcraft/SKILL.md`, `.../motion-doctrine/SKILL.md` | shot purpose, camera, motion direction |
| Generation prompts | `.../director-skills-main/skills/cinematic-image-prompting/SKILL.md`, `.../cinematic-video-prompting/SKILL.md`, `.../model-adaptation/SKILL.md`; Magic Hour `get_workflow_guide` | one subject motion + one camera move, no text in images |
| Captions | `D:/AI_WORKSPACE/Skills/agents-skills/captions-overlay/SKILL.md` | captions are an overlay (uploaded SRT track; no burned band) |
| Sound | `D:/AI_WORKSPACE/Skills/agents-skills/sound-effects/SKILL.md` | SFX only on visible actions (composer cues), music under VO |
| Rendering | `D:/AI_WORKSPACE/Skills/agents-skills/hyperframes/SKILL.md` | render contract (pipeline obeys it: lint must pass) |
| Thumbnail / SEO / metadata | `.../claude-youtube/sub-skills/thumbnail.md`, `seo.md`, `metadata.md` | title formulas, description, tags |
| Visual QA | `watch` plugin skill (`watch.py`) | independent frame inspection of final.mp4 |

## Step 0: Orient (every run, including resumes)

Read the style skill and `config/channel.yaml`, then `$PY -m orchestrator status <slug>` and resume at the
first stage that is not `done`. Re-read files earlier stages wrote instead of redoing them. The manifest's
`video_override` (if any) sets the target duration; word budget = target x 2.1 - 6.

## Step 1: Research -> `research/research.json`

1. Topic: use `topic_hint` if set; otherwise list >= 5 candidates in the channel niche (not in
   `avoid_topics`, not already produced in `projects/*/manifest.json`).
2. `$PY -m orchestrator research-youtube <slug> --query "<topic or best candidate>"` (topic + trending
   scans; ~700 quota units). Read both JSON files in `research/youtube/data/`. From them extract: view
   percentiles, outlier videos (title formulas + hook mechanisms, never copy prose), format/duration
   patterns, rising subtopics, tag cloud. For audience questions, also WebSearch forums/FAQs.
3. Score candidates (demand, niche fit, evergreen value, visual potential) and pick one. State the
   value gap your video fills better than the top results.
4. Facts per sk-facts: >= 6 atomic claims, each confirmed on 2 independent domains (prefer primary:
   journals, .edu, .gov, official docs); read the original wording; caveats recorded. Drop anything
   you cannot confirm twice.
5. Write `research.json`: `topic, angle, audience_problem, value_gap, candidates[{topic,score,reason}],
   youtube_insights{benchmarks, outliers[{title,views,why}], title_patterns, formats, audience_questions},
   claims[{id, claim, verified:true, confidence, caveat, sources[{title,publisher,url,accessed}]}], key_points`.
6. `$PY -m orchestrator validate <slug> research` until it passes.

## Step 2: Script -> `script/script.json`

Skill §1 exactly. Beats in order `hook, pivot, who, proof, how, differentiator, before_after, cta`; 14-20
scenes, 15-45 words each. Draft 5 hooks (bold claim, curiosity gap, contrast, myth-bust, problem-agitation),
keep the best as the single scene-1 question (8-13 words; the pivot must land at 4-7 s). Include at least
two concrete real-world examples. Long flowing sentences, second person, numbers as spoken words, no
URLs/emojis/stage directions. `claim_ids` on every factual scene. Last scene: short CTA.
`{"title_working": "...", "scenes": [{"id": "s01", "beat": "hook", "vo": "...", "claim_ids": []}]}`.
`$PY -m orchestrator validate <slug> script` until it passes (read the warnings too).

## Step 3: Storyboard -> `storyboard/storyboard.json`

One scene per script scene, same ids/order. Every scene carries planning fields:
`visual` (what we see), `animation` (what moves and when), `camera` (move/framing), `transition_out`,
plus `chapter` on 5-8 section starts (first scene included). Light/dark alternation, never > 2 dark in a row.
Required: first `hook_chaos` (or `stat_reveal`), second `title_reveal` (dark), last `end_card`, one 3-item
`node_orbit`/`benefits_arc`, a `glass_ui` proof scene, and **2-6 `media_card` scenes** (never two in a row)
for Magic Hour visuals at the moments that most need a concrete picture (examples, scenarios).

Labels must be words spoken in that scene (except hook pills, concept heading, glass_ui mock data), <= 6
words, Title Case; add `"cue": "word"` to time a label.

| type | bg | params |
|---|---|---|
| `hook_chaos` | light | `pills` 6-10, `character` male/female, `top` cyan/magenta/violet |
| `title_reveal` | dark | `bold`, `light`, `subtitle` |
| `node_orbit` | dark | `nodes` exactly 3 `{label, icon}`, `title`? |
| `glass_ui` | dark | `window_title`, `cards` <= 4 `{k,v}`, `rows` <= 5 `{label, value 0-100}`, `phone`? `{title,big,caption}` |
| `connection` | light | `left`/`right` `{label, character, top}`, `center_icon`, `center_label` |
| `process_path` | light | `steps` 3-5 `{label, icon}` |
| `stat_reveal` | light | `value`, `prefix`, `suffix`, `decimals`, `caption`, `source`, `icon`, `cue` |
| `concept_card` | light | `heading` <= 9 words, `points` 2-4 `{label, icon}`, `character`, `top` |
| `compare` | light | `before` 3-6, `after` 3 (spoken after "hello"), `before_title`?, `after_title`? |
| `benefits_arc` | light | `items` exactly 3 `{label, icon}`, `character`, `top` |
| `media_card` | light | `labels` 0-3 `{label, icon}`, `title`?; plus scene-level `generate` `{image_prompt, motion_prompt?}` |
| `end_card` | light | `cta`, `next`? |

`generate.image_prompt` (>= 12 words): "flat vector illustration, soft gradients, no outlines, pastel mint and
white background, pink #F28BE3 to cyan #6FE0EA accents, deep teal #0F2A36 details, simplified friendly
characters with tiny facial features, generous negative space, 16:9 composition, no text, no letters,
no logos" + the concrete subject. `motion_prompt` (optional): one subject motion + one camera move.
Icons: brain clock book chart target check bulb calendar laptop users rocket star gear puzzle chat shield
trophy cards pen play search heart flag layers mic code globe coin cap repeat list spark bolt eye link
phone mail lock sun moon. Transitions: comet_sweep, camera_pan, shape_wipe, push_through, morph_label,
blur_drift, none (last only). `$PY -m orchestrator validate <slug> storyboard` until it passes.

## Step 4: Magic Hour visuals (MCP `mcp__magic-hour__*`)

1. `ping`, then `get_account_info` (record tier + credits; never record email/IDs), then
   `get_workflow_guide` for image-to-video.
2. Budget: available = min(credits - reserve_credits, max_credits_per_video). `estimate_image`
   (tool `ai-image-generator`, model from config, resolution, image_count) for all cards. If images alone
   do not fit, mark visuals blocked (rule 3) with the numbers and continue the independent stages.
3. For each media_card: `generate_image` (image_count 1, aspect_ratio `16:9`, model/resolution from
   config, style.tool `ai-illustration-generator`, style.prompt = image_prompt, Idempotency-Key
   `<slug>-<sid>-img`), then `wait_for_image_project` (resume the same id after a timeout; never resubmit).
   Download the signed URL and Read the image: reject text artifacts, off-palette, broken anatomy. At
   most one regeneration per card, within budget.
4. Animation (optional, budget permitting): for cards with `motion_prompt`, `estimate_video`
   (image-to-video, end_seconds from config, resolution). Only if it fits: `get_upload_urls` for the
   chosen PNG, PUT it with curl, `create_video_from_image` (assets.image_file_path, end_seconds,
   resolution, style.prompt), `wait_for_video_project`. Skip animation (still image gets a push-in) rather
   than exceed the budget.
5. Record every call in `assets/magic_hour/requests.json`:
   `{"account_before":{"tier","credits"},"account_after":{"credits"},"items":[{"scene_id","kind":"image|video",
   "project_id","model","prompt","credits_charged","download_url","selected":true}]}`.
   Then `$PY -m orchestrator visuals <slug> --ingest` (downloads, verifies, normalises, writes
   `assets/asset_manifest.json`, wires media into the storyboard). Fix and re-run until it passes.

## Step 5: Narration (ElevenLabs MCP)

1. `account_get_usage`; if remaining characters < total `vo` characters + 10 %, write `reports/blocked.md`
   and stop (no upload).
2. Per scene in order: `creative_generate_speech` (prompt = exact `vo`, voice_id/model_id from config,
   `generations_count: 1`, the same `flow_id` for all scenes). Poll `creative_get_flow_run_status`
   until done; regenerate only a failed scene.
3. Write `audio/tts/<id>.json`: `{"scene_id","url":media[0].url,"duration_secs","words":media[0].words,
   "generation_id","voice_id","model_id"}` and immediately run `$PY -m orchestrator narration <slug>`
   (URLs expire). It checks each clip says its script, builds timing + captions + STORYBOARD.md and
   enforces the 4-7 s reveal and runtime. On a timing failure edit the script, re-validate, regenerate
   only the changed scenes.

## Step 6: Metadata -> `metadata/metadata.json`

Apply claude-youtube `seo.md`/`metadata.md`/`thumbnail.md` and the outlier title patterns from research:
`{"title" (<= 70 chars, keyword first, honest), "description_body" (2-4 paragraphs, keyword in first
sentence, 3 learning bullets, subscribe CTA), "tags" (10-20 search phrases), "thumbnail" {"headline" <= 5
words, "highlight", "sub", "icon", "character", "top"}, "pinned_comment"}`. Chapters, sources and the
AI-narration disclosure are appended automatically.

## Step 7: Build and QC

`$PY -m orchestrator build <slug>` (compose + Hyperframes lint -> 1080p30 render -> music/SFX/ducking/
-14 LUFS mix -> thumbnail -> metadata -> QC). Quick look before the full render: `compose` then
`preview <slug> --at 2,8,20` and Read `reports/preview/*.png`. Fix causes in your files and re-run; max 3
fix loops per stage, then write `reports/blocked.md` and stop.

## Step 8: Visual review (your own eyes)

Read every frame in `reports/qc_frames/`, `reports/qc_contact_sheet.jpg` and the thumbnail. Then run
`python "C:/Users/Ganesh/.claude/plugins/cache/claude-video/watch/0.3.2/skills/watch/scripts/watch.py" "projects/<slug>/render/final.mp4" --engine local --detail efficient --max-frames 24 --no-whisper --out-dir "projects/<slug>/reports"`
and Read the frames it lists. Check: no clipped/overlapping text, no blank or placeholder scenes,
Magic Hour images on-style and free of garbled text, characters intact, logo correct on the end card,
light/dark alternation, complete opening and ending. Fix and rebuild on any failure; when all pass:
`$PY -m orchestrator review <slug> --pass --frames <n viewed> --notes "<what you checked>"`.

## Step 9: Private upload, verification, report

`$PY -m orchestrator upload <slug>` -> `verify <slug>` -> `final-check <slug>` (must exit 0). Then write
`reports/final_report.md`: topic + why, skills used per stage, video ID, URL, Studio URL, verification JSON,
runtime, word count, sources, QC summary, Magic Hour credits (before/after/spent), ElevenLabs characters,
warnings (caption/thumbnail extras), asset paths. Use labels COMPLETED / FAILED / BLOCKED / NOT TESTED.

If YouTube auth is missing, write `reports/blocked.md` (the user runs `.venv\Scripts\python.exe -m
orchestrator auth` once); never attempt the browser flow from a headless run.
