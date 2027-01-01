---
name: vids-creator
description: >-
  Cinema-grade long-form video production suite (5 to 90+ minutes) driven
  directly in Google Vids via `/browser` (Computer-Use) and Google Workspace.
  Plans and auto-optimizes scene budgets against Google Vids caps (30-min lock,
  50 video/audio objects, 45 AI Slides), lints TTS scripts, generates consistent
  16:9 keyframe visuals embedded full-bleed into 16:9 .pptx / native Google
  Slides with Speaker Notes, compiles deterministic `/browser` Computer-Use
  runbooks to drive Google Vids (Convert to video, native AI Voiceovers,
  Veo 3.1 / Gemini Omni Image-to-Video animation, Veo Avatars, Vids Stock
  Videos & Studio Music, transitions, captions, MP4 export), and masters
  multi-part exports with ffmpeg (-14 LUFS, chapters, SRT/VTT soft-subs). Use
  when making highest-quality videos in Google Vids, driving Google Vids with
  `/browser` or Computer-Use, converting Docs/Slides to Vids, or stitching
  multi-part Vids MP4 exports.
---

# `vids-creator` — Cinema-Grade Google Vids & `/browser` Computer-Use Suite

Produce **true cinema-quality** 5-minute to 90+ minute videos using **Google
Vids' native engines**—**Veo 3.1 / Gemini Omni Image-to-Video**, **Veo 3.1 AI
Avatars**, **native Korean/multilingual AI Voiceovers**, **Vids Stock HD
footage & Studio Music**, and **native transitions/captions**—automated via
Antigravity **`/browser` (Computer-Use)** + Google Workspace (`gdrive`).

> **Quality Principle**: Never settle for a static Ken Burns slideshow when
> highest quality is requested. Always drive **real Google Vids** via the
> **Full-Bleed Keyframe Slides → `/browser` Veo Image-to-Video** pipeline.
> Reserve `scripts/render_autonomous_video.py` strictly for offline rough-cut
> previews when Google Vids is inaccessible.

## Bundled Resources

Load references on demand via `get_skill_resources` or file view:
- [references/vids-computer-use-playbook.md](./references/vids-computer-use-playbook.md) — **READ FIRST for `/browser` automation**: Hybrid Keyframe Slides → Veo I2V workflow, Local Desktop vs. Remote Cloud rules, async wait handling (30–120 s for Veo/Omni), quota fallbacks, and UI resilience.
- [references/vids-limits-and-architecture.md](./references/vids-limits-and-architecture.md) — Exact Google Vids hard caps (30-min lock, 50 video/audio objects, 45 AI Slides) and multi-part continuity invariants.
- [references/style-playbooks.md](./references/style-playbooks.md) — Playbooks for (1) Storytelling/YouTube, (2) Google Slides lectures, and (3) AI Avatar + Recording Studio tutorials.
- [references/ai-prompts-and-voiceover.md](./references/ai-prompts-and-voiceover.md) — Korean/multilingual AI Voiceover script hygiene and Visual Style Anchor prompting for `Veo 3.1` / `Gemini Omni`.
- [references/workspace-and-browser-automation.md](./references/workspace-and-browser-automation.md) — `gdrive` native Slides/Doc upload recipes and `/browser` session rules.

Executable Python tools (`scripts/`):
- [scripts/plan_budget.py](./scripts/plan_budget.py) — Schema validator, TTS hazard linter, `--auto-optimize` scene consolidator/splitter, cinema shot metadata (`veo_i2v`, `veo_t2v`, `veo_avatar`, `vids_stock`, `motion_prompt`, `stock_query`, `bgm_query`), Mode A vs. B router.
- [scripts/build_slides_pptx.py](./scripts/build_slides_pptx.py) — Zero-dependency 16:9 `.pptx` builder with **full-bleed embedded 16:9 keyframe photos** (`--images-dir`) + clean **Speaker Notes**. Keeps `veo_i2v`/`ai_clip` slides 100% borderless & text-free so Google Vids `Image → Generate video` animates clean cinema photography!
- [scripts/generate_browser_runbook.py](./scripts/generate_browser_runbook.py) — Compiles `part_XX_browser_runbook.json` and copy-paste `/browser` super-prompt (`part_XX_browser_prompt.md`) to drive Google Slides → Google Vids end-to-end.
- [scripts/render_storyboard_html.py](./scripts/render_storyboard_html.py) — Interactive `storyboard_preview.html` Production Control Room (limit gauges, pacing strip, 1-click Copy Script / Copy Motion Prompt).
- [scripts/stitch_vids_parts.py](./scripts/stitch_vids_parts.py) — `ffmpeg` multi-part mastering pipeline (1080p/30fps normalize or lossless MPEG-TS `--mode fast`, `-14 LUFS`, crossfade, MP4/YouTube chapters, `.srt`/`.vtt` + `--embed-subs`).
- [scripts/render_autonomous_video.py](./scripts/render_autonomous_video.py) — Optional offline/headless rough-cut preview renderer (use only if explicitly requested or Google Vids cannot be used).

---

## Primary Workflow: Cinema-Grade Google Vids via `/browser` (Computer-Use)

### Step 1: Intake & Cinema Shot Architecture

Establish five parameters (infer sensible defaults if unspecified):
1. **Topic & Source**: Outline, doc, Slides deck, or tutorial scope.
2. **Target Runtime**: 5 min to 90+ min (auto-routed to Mode A Single Project ≤ 26 min or Mode B Multi-Part > 26 min / > 45 objects).
3. **Cinema Visual Mix**:
   - `veo_i2v` (Hero scenes: consistent 16:9 keyframe photo animated inside Google Vids via `Image → Generate video` with `Veo 3.1` / `Gemini Omni`!)
   - `vids_stock` (Supporting B-roll pulled directly from Google Vids HD Stock Library via curated English `stock_query`)
   - `veo_avatar` (Optional Korean/multilingual `Veo 3.1` AI Avatar presenter for intros/bridges)
   - `slide` / `screen_rec` (Crisp editorial diagrams or Recording Studio demos)
4. **Locked Consistency Settings**: Language (`ko` default), single Vids AI Voiceover preset (`Narrator` / `Educator`), single `bgm_query` for Vids Stock Music, and one reusable **Visual Style Anchor**.

### Step 2: Author `storyboard.json`, Validate & Auto-Optimize

Draft `storyboard.json` with `on_screen_text`, clean spoken `script`, `motion_prompt` (for `veo_i2v` scenes), `stock_query` (for `vids_stock`), and `bgm_query`, then run:

```bash
python3 scripts/plan_budget.py \
  --plan storyboard.json \
  --out vids_production_pack \
  --auto-optimize
```

Resolve all `CRITICAL` warnings and `🎙️ TTS Pronunciation Lint` issues in `budget_report.md` before proceeding.

### Step 3: Generate Consistent 16:9 Keyframes & Full-Bleed Cinema Slides

1. **Generate cohesive 16:9 keyframe photos**: Call `generate_image(AspectRatio="16:9", ImageName="scene_01", ...)` for each visual scene using the locked Visual Style Anchor (same protagonist, wardrobe, lighting, 35mm lens; zero text/watermarks inside images; place subject on right half for overlay slides). Stage them in `./scene_images/scene_01.jpg`..`scene_NN.jpg`.
2. **Build Full-Bleed Cinema `.pptx` + HTML Control Room**:

```bash
python3 scripts/build_slides_pptx.py \
  --pack-dir vids_production_pack \
  --images-dir ./scene_images

python3 scripts/render_storyboard_html.py --pack-dir vids_production_pack
```

- By default, `build_slides_pptx.py` embeds **100% pure borderless photos** on `veo_i2v`/`ai_clip` slides (for clean Veo Image-to-Video animation) and **full-bleed photo + sleek translucent editorial card** on `slide` scenes, with pure spoken Korean/target scripts inside **Speaker Notes**.
3. **Upload Native Google Slides & Doc to Drive (`gdrive` plugin)**:
   - Upload `part_XX_slides.pptx` with `--mime-type "application/vnd.google-apps.presentation"` and capture the native Google Slides URL (`https://docs.google.com/presentation/d/<ID>/edit`).
   - Upload `part_XX_gemini_doc.md` with `--mime-type "application/vnd.google-apps.document"`.

### Step 4: Compile & Execute the `/browser` Computer-Use Runbook in Google Vids

Compile deterministic per-part `/browser` runbooks wired directly to the uploaded Google Slides URLs:

```bash
python3 scripts/generate_browser_runbook.py \
  --pack-dir vids_production_pack \
  --slides-url "https://docs.google.com/presentation/d/<SLIDES_ID>/edit"
```

Read [references/vids-computer-use-playbook.md](./references/vids-computer-use-playbook.md), then execute based on environment:
- **In Local Antigravity Desktop App or Local CLI/IDE + Signed-In Chrome**:
  - Invoke the **`browser` subagent** (or instruct the user to run `/browser`) with the generated `part_XX_browser_prompt.md`:
    1. Open the native Google Slides URL → click **File → Convert to video** (instant 100% scene & Speaker Notes import into Google Vids).
    2. Open **Voiceover → All scenes → Replace with speaker notes** → generate native Vids AI Voiceovers with the locked preset.
    3. For every `veo_i2v` scene: select scene → click full-bleed keyframe image → click **Generate video (`Veo 3.1` / `Gemini Omni`)** → paste `motion_prompt` → wait 30–120 s → replace static image with animated cinema clip!
    4. For every `vids_stock` / `veo_avatar` scene: insert real HD Stock Video (`stock_query`) or `Veo 3.1` AI Avatar.
    5. Open **Stock → Music** → insert real studio BGM (`bgm_query`) at **15–20% volume** with fade-in/out → apply **Dissolve** transitions → enable **Auto-captions** → click **Share → Download / Export as MP4** (`part_01.mp4`, ...).
- **In Remote / Cloud Antigravity Sandbox** (where interactive Google Account login takeover is unavailable):
  - Do **NOT** fail in a login loop on `accounts.google.com`, and do **NOT** silently substitute a low-quality slideshow!
  - Deliver the uploaded **Native Cinema Google Slides** URL, the interactive **HTML Control Room**, and the ready-to-paste **`part_XX_browser_prompt.md`** so the user can launch `/browser` in **Local Antigravity App / CLI** with zero setup and generate the genuine cinema-grade Google Vids MP4.

### Step 5: Master & Stitch Multi-Part Google Vids MP4 Exports

For Mode B (>30 min / multi-part exports) or final YouTube packaging (`part_01.mp4`, `part_02.mp4`, ... in `./exports/`):

```bash
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --crossfade 0.5 --embed-subs
```

### Final Verification Gate
- [ ] `budget_report.md` passes with 0 `CRITICAL` warnings and 0 TTS pronunciation lint errors.
- [ ] Every hero `veo_i2v` slide in `part_XX_slides.pptx` is 100% full-bleed & text-free for clean Veo Image-to-Video animation, with clean spoken Speaker Notes.
- [ ] `part_XX_browser_runbook.json` and `part_XX_browser_prompt.md` contain exact Slides URLs, motion prompts, stock/BGM queries, and async wait rules.
- [ ] Multi-part exports stitched cleanly at `-14 LUFS`, 48 kHz AAC, embedded MP4 chapters + `00:00` YouTube chapters, and synced `.srt`/`.vtt` soft subtitles.
