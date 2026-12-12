---
name: skillscholar-video
description: House style for SkillScholar explainer videos — clean flat-gradient 2D motion graphics (soft mint/white and deep-teal scenes, pink→cyan gradient pills, glowing circle icon nodes, dotted connector paths, glassmorphic UI mockups) with a problem→pivot→proof→benefits→CTA script. Use when writing a script, storyboard, scene list, shot timing, captions/labels, or render code (Remotion, After Effects, Canva, etc.) for any SkillScholar video, promo, course trailer, or short.
---

# SkillScholar Video Style

Reverse-engineered from a 55 s 2D SaaS explainer (reference: youtu.be/hxMM_NH6Mwo, 16:9, 1280×720).
It is a **calm, premium, product-led** style: one idea per scene, constant gentle motion, no hard cuts
without a motion bridge, and on-screen text used as **labels**, not subtitles.

Apply every rule below unless the user overrides it. When a rule says "≈", treat the number as the target
and stay within ±15 %.

---

## 1. Script rules

### 1.1 Structure (the 7-beat formula)

| # | Beat | Share of runtime | Job | Reference wording pattern |
|---|------|-----------------|-----|---------------------------|
| 1 | **Pain hook** | 8 % | Ask the viewer a question that names their messy situation | "Looking for a one-stop solution to …?" |
| 2 | **Pivot / reveal** | 5 % | Introduce the brand with one verb | "Enter **SkillScholar** — …" |
| 3 | **Who it's for** | 8 % | Name 2–3 audiences | "… for students, mentors and teams" |
| 4 | **Product proof** | 20 % | Show the actual UI while stating the core outcome | "… that simplifies X and Y" |
| 5 | **How it works** | 20 % | Connection + step flow (3–5 steps) | "It seamlessly connects A and B throughout …" |
| 6 | **Differentiator** | 15 % | One unique feature, stated as an easy action | "Simply add your … and launch." |
| 7 | **Before → After + CTA** | 24 % | "Say goodbye to [pain], hello to [3 benefits]" → CTA | "… Book a demo today." |

For a duration `D` (seconds), beat length = `share × D`. A 60 s video → 4.8 / 3 / 4.8 / 12 / 12 / 9 / 14.4 s.
For Shorts (≤ 35 s) merge beats 3+4 and 5+6 and keep the rest.

### 1.2 Rhythm

- **Pace: 2.0–2.2 words/second** of VO (reference ≈ 110 words / 52 s). Word budget = `D × 2.1`, minus 3 s
  of silent end card. 60 s ≈ 120 words; 30 s ≈ 57 words; 90 s ≈ 185 words.
- Sentences run **long and flowing** (15–25 words), chained with "that", "while also", "and". The VO is
  calm narration, not punchy one-liners — the *visuals* carry the punctuation.
- **Rule of three** everywhere: three audiences, three benefits, three devices.
- Second person ("your"), present tense, zero jargon the viewer has to decode.
- Exactly **one** rhetorical question (the hook). Exactly **one** contrast pair ("say goodbye to … and hello to …").
- The CTA is a 3–4 word imperative ("Book a demo today", "Start learning free") and is the last spoken line.
- Every noun phrase that appears on screen must be **spoken within ±0.5 s** of its appearance.

### 1.3 Script output format

Always deliver scripts as a scene table:

```
| Scene | Start–End | VO (words) | On-screen labels | Visual & motion | Transition out |
```

---

## 2. Visual system

### 2.1 Palette (use exact tokens)

| Token | Hex | Use |
|-------|-----|-----|
| `bg-light` | `#F3F8F8` | Default light scene base |
| `glow-mint` | `#BFF3EC` @ 40–60 % | Large blurred radial blobs in corners of light scenes |
| `bg-dark` | `#0F2A36` | "Tech/product" scenes (logo reveal, audiences, UI) |
| `bg-dark-glow` | `#1D4A57` | Radial vignette/spotlight on dark scenes |
| `brand-magenta` | `#E011C8` | Bold half of wordmark, accent dots |
| `brand-cyan` | `#5FD6E6` | Light half of wordmark, line icons on dark |
| `grad-pill` | `linear 90°: #F28BE3 → #B79AF0 → #6FE0EA` | All label pills, CTA button, icon circles |
| `ink` | `#1E2B3A` | Text on light |
| `ink-soft` | `#7C8B98` | Secondary/ghost text |
| `skin` | `#F4B9A5`, hair `#1E2A44`, top `#4FC8E0`→`#2FA6C9` gradient | Character colours |
| `device` | `#5A63C8`→`#7A82E0` | Laptops/monitors |

Background alternates **light → dark → light**: dark is reserved for brand reveal and product-UI
scenes; everything "human" happens on light. Never more than 2 consecutive dark scenes.

### 2.2 Illustration style

- **Flat vector with soft gradients**, no outlines on characters, no textures, no hard shadows.
  Only soft ambient drop-shadow under floating cards/pills (blur 30–40 px, 10 % opacity, tinted).
- Characters: simplified proportions, large head, rounded hair mass, tiny facial features (dot eyes,
  line brows, small mouth). Shown waist-up behind a desk/laptop. Max 2 characters per scene.
- Props/environment in the background are **thin line-art** (1.5 px, 25 % opacity, cyan-grey): shelves,
  books, plants, framed diagrams. Foreground objects are filled.
- Icons: **monoline**, 2 px stroke, white (on gradient circles) or cyan (on dark glass circles).
- UI mockups: real product screens inside a **glassmorphic frame** (12–16 px radius, 1 px light border
  @ 20 %, translucent dark panel, soft sidebar gradient). Phones shown held in a stylised gradient hand.
- Large "stage" shapes behind characters: soft pastel blobs/semicircles (`glow-mint` / pale cyan).

### 2.3 Typography

- One geometric sans family (Inter / Manrope / Poppins). Wordmark = **bold** + **light** halves in
  magenta + cyan with no space between words.
- Label pills: semibold, white text on `grad-pill`, height ≈ 5 % of frame height, fully rounded,
  horizontal padding = 1 × height.
- Node captions (above/below circles): medium weight, `ink` on light / white on dark, ≈ 3 % of frame height.
- Benefit text: medium, `ink`, two lines max, left-aligned next to its icon.
- Never use ALL CAPS except inside a UI mock. Never more than ~6 words per label.

### 2.4 Composition

- 16:9 master. Primary subject sits on the **left third** (character) and supporting elements orbit or
  flow to the **right** — the eye reads problem (left) → solution (right).
- Generous negative space: ≥ 40 % of frame empty in every scene.
- Circular **icon nodes**: diameter ≈ 18–22 % of frame height, gradient fill (or dark glass with cyan glow
  on dark scenes), soft outer glow. Spaced evenly on a horizontal line or an arc.
- **Connectors**: dotted line (2 px dots, 6 px gaps) in `brand-magenta` @ 60 % or `ink-soft`; S-curves
  between process nodes, arcs around a character for benefits.
- End card: centred stack — wordmark (≈ 14 % height) / URL / gradient CTA pill, on `bg-light` with mint glows.
- **Vertical (9:16) adaptation**: stack left→right flows top→bottom, character in lower half, labels above.

---

## 3. Motion rules

### 3.1 Global

- Frame rate 30 fps (25 acceptable). Easing: **ease-in-out cubic** for camera/position, **back-out
  (overshoot 1.05–1.1)** for pops/scales. Nothing moves linearly except dotted-line draw-on.
- Something is **always** moving: idle float on every floating element (±4–6 px, 2–3 s sine loop, offsets
  staggered), slow camera drift (1–3 % scale over a scene).
- Characters animate subtly: blink every 2.5–4 s, head tilt, typing hands, expression change on beat
  (confused/frown in the problem beat → smile in the benefit beat).

### 3.2 Element entrance recipes

| Element | Entrance | Duration |
|---------|----------|----------|
| Label pill | scale 0.6→1 back-out + fade, 8 px upward slide | 10–12 frames |
| Pill cluster (chaos) | random positions, staggered 3–4 frames, some blurred (depth of field) | full cluster ≤ 1 s |
| Icon node | scale 0→1 back-out, glow fades in after | 12 frames + 6 |
| Icon stroke | line-draw (trim path 0→100 %) after node lands | 12–15 frames |
| Node caption / benefit text | **typewriter**, ≈ 25–30 chars/s, starts when node lands | per length |
| Dotted connector | draw-on from previous node to next, linear | 15–20 frames |
| UI window | slide up 40 px + fade, then slow 3-D Y-rotation (≤ 15°) / push-in | 15 frames |
| Wordmark | letters **spread out then tracking tightens** to final kerning while scaling 1.15→1 | 20–24 frames |
| "Comet" accent | glowing dot travelling along an arc with gradient trail, leads the eye to the next node | 15–20 frames |

### 3.3 Scene transitions (pick from this list only)

1. **Comet sweep** — a glowing dot + trail arcs across, the camera follows it to reveal the next node/scene.
   Default for dark scenes.
2. **Camera pan along the path** — whole layer slides horizontally so off-screen nodes enter; used for
   process flows (each pan = one step).
3. **Shape wipe** — a large circle/semicircle of the next scene's background colour scales in from a
   corner (used light↔dark swaps; see reference 0:18–0:19).
4. **Push-through / zoom** — scale up into a UI or icon until it fills the frame, cut on the blur.
5. **Morph label** — keep the layout, swap the content of pills (e.g. logo → "Your Brand") with a
   scale-blink, to show customisation without changing scene.
6. **Blur-out drift** — remaining elements blur + drift up while the character shifts position (into the
   benefits beat and before the end card).

No cross-dissolves to black, no spins, no glitch, no whip-pans. Transition length 12–20 frames.

---

## 4. Scene timing formula

```
scene_duration = max( VO_words / 2.1 , visual_beats × 1.2 s ) + 0.3 s breath
```

- `visual_beats` = number of distinct elements that must enter (each needs ≥ 1.2 s to be read).
- Hard cuts every **3–6 s**; never hold a static composition > 6 s — add a camera move or a new element.
- Hook beat must show its **first moving element by 0.3 s** and the problem visual (chaos/pain) **by 1.5 s**.
- Brand reveal lands **between 4 s and 7 s** in every video regardless of length.
- Elements that are listed (steps, benefits) enter on the **spoken word**, stagger = spoken gap (≈ 1.5–2.5 s).
- End card: ≥ 4 s, VO CTA spoken in the first 1.5 s, last 2–3 s music only.

### Reference beat sheet (55 s) — the template to copy

| Time | Scene | Visual | Transition out |
|------|-------|--------|----------------|
| 0:00–0:04.5 | Pain hook | Character at laptop on light bg; worried look; 8–10 feature pills burst around his head, some depth-blurred (chaos) | Cut to dark |
| 0:04.5–0:07 | Reveal | Wordmark letters converge on dark teal with radial glow | Comet sweep |
| 0:07–0:11 | Audiences | 3 dark-glass circle nodes with cyan line icons + captions; comet arc travels node→node; camera pans | Push into UI |
| 0:11–0:17 | Product proof | Glass dashboard UI slides up, push-in, 3-D tilt; phone app in hand slides in from right | Light shape wipe from corner |
| 0:17–0:21 | Connection | Two characters (A ↔ B) in pastel blobs joined by dotted line; label pills under each | Pan |
| 0:21–0:27 | How it works | 5 gradient icon nodes on an S-curve dotted path; camera pans right through them; typewriter captions | Cut to dark |
| 0:27–0:35 | Differentiator | Laptop / desktop / phone trio; brand pills above each morph to "Your Business" | Cut to light |
| 0:35–0:41 | Before → After | Two characters; floating UI-card clutter fills the air (goodbye), clears to a clock icon linking them (hello) | Blur-out drift |
| 0:41–0:48 | Benefits | Character left, 3 gradient icon nodes on an arc to the right, typewriter labels, character smiles | Blur-out drift |
| 0:48–0:55 | CTA end card | Wordmark, URL, gradient "Book a Demo" pill with glow; music tail | — |

---

## 5. On-screen text & captions

- The reference uses **no burned-in subtitles**; text is reserved for labels, node captions and benefits.
  Keep that for 16:9 YouTube.
- If subtitles are required (Shorts / muted autoplay), use: lower 15 % safe zone, white `#FFFFFF` semibold,
  2–4 words per chunk, word-highlight in `brand-cyan` (on dark) or `brand-magenta` (on light),
  no background box — soft 20 % dark shadow only. Never overlap a label pill.
- Labels must be **nouns from the VO**, Title Case, ≤ 6 words.
- Max **3 simultaneous readable** text elements (chaos clusters excepted — they're meant to overwhelm).

---

## 6. Audio

- Bed: light, optimistic corporate/electronic track, ~100–115 BPM; duck −12 dB under VO; swells on reveal and end card.
- SFX (subtle, −18 dB): soft pop on pill/node entrance, whoosh on comet sweeps and wipes, tick-typing on
  typewriter text, chime on CTA.
- VO: warm, mid-pace, conversational professional; no hype voice.

---

## 7. Workflow when invoked

1. Confirm topic, target duration, aspect ratio, CTA. Default: 60 s, 16:9, "Start learning free".
2. Compute word budget (`D × 2.1 − 6`) and beat lengths (§1.1).
3. Write the scene table (§1.3), applying labels and transitions from the allowed lists.
4. For each scene give: background (light/dark), layout per §2.4, entrance recipes (§3.2), transition (§3.3).
5. If producing render code, centralise palette, easing and timing constants in one config module and
   reuse the recipes as components (Pill, IconNode, DottedPath, Comet, GlassWindow, Wordmark, EndCard).
6. Self-check before delivering:
   - [ ] Brand reveal lands between 4–7 s
   - [ ] Every on-screen label is spoken within ±0.5 s
   - [ ] No static composition > 6 s; ≥ 40 % negative space
   - [ ] Light/dark alternation respected; only allowed transitions used
   - [ ] Rule of three present; exactly one question and one goodbye/hello pair
   - [ ] End card ≥ 4 s with wordmark, URL and gradient CTA pill
