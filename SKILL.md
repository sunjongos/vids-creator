---
name: vids-creator
description: >-
  End-to-end production suite for creating long-form videos (10 to 90+ minutes)
  with Google Vids. Validates and auto-optimizes scene budgets against Vids caps
  (30-minute lock, 50 video/audio objects, 45 AI Slides), lints TTS voiceover
  scripts, exports 16:9 .pptx decks with Speaker Notes and interactive HTML
  storyboards, and masters multi-part MP4 exports with ffmpeg (-14 LUFS loudness,
  crossfades, MP4/YouTube chapters, SRT/WebVTT + embedded soft subtitles). Use
  when making a long video with Google Vids, converting Docs or Google Slides to
  Vids, designing AI avatar or screen-recording tutorials, or stitching Vids MP4s.
---

# `vids-creator` — Google Vids Long-Form Video Production Suite

Produce broadcast-consistent 10-minute to 90+ minute videos in Google Vids
without hitting per-project hard limits (**30-minute timeline lock**, **50 video
objects**, **50 audio objects**, and **45 AI Slides**).

## Bundled Resources

Load references on demand via `get_skill_resources` or file view:
- [references/vids-limits-and-architecture.md](./references/vids-limits-and-architecture.md) — Exact Google Vids hard caps, safe headroom targets, and multi-part continuity invariants.
- [references/style-playbooks.md](./references/style-playbooks.md) — Playbooks for (1) Storytelling/YouTube videos, (2) Google Slides → Vids lectures, and (3) AI Avatar + Recording Studio tutorials.
- [references/ai-prompts-and-voiceover.md](./references/ai-prompts-and-voiceover.md) — Korean/multilingual AI Voiceover script rules and Visual Style Anchor prompting for `Veo 3.1` / `Gemini Omni`.
- [references/workspace-and-browser-automation.md](./references/workspace-and-browser-automation.md) — Fast-track automation via `.pptx` Speaker Notes, Gemini `@Doc`, `gdrive` uploads, and when (or when not) to use `/browser`.

Executable zero-dependency Python tools (`scripts/`):
- [scripts/plan_budget.py](./scripts/plan_budget.py) — Schema validator, TTS pronunciation hazard linter, `--auto-optimize` scene consolidator/splitter, Mode A vs. Mode B router, and production pack generator.
- [scripts/build_slides_pptx.py](./scripts/build_slides_pptx.py) — Builds 16:9 `.pptx` decks (`part_XX_slides.pptx`) with cleaned narration pre-filled inside **Speaker Notes** for 3-click Google Slides → Vids conversion.
- [scripts/render_storyboard_html.py](./scripts/render_storyboard_html.py) — Renders an interactive `storyboard_preview.html` Control Room (limit gauges, visual pacing strip, filters, 1-click Copy Script / Copy Veo Prompt).
- [scripts/stitch_vids_parts.py](./scripts/stitch_vids_parts.py) — `ffmpeg` multi-part mastering pipeline (1080p/30fps normalization, `-14 LUFS` EBU R128 loudness, safe crossfade, proportional MP4 + YouTube chapters, `.srt` + `.vtt` merge, and `--embed-subs` MP4 soft subtitles).

---

## Production Workflow

### Step 1: Intake & Architecture Alignment

Establish five parameters (infer sensible defaults if unspecified):
1. **Source & Goal**: Topic/doc/blog, existing Google Slides deck, or software tutorial outline.
2. **Target Total Runtime**: e.g., 15 min, 25 min, 45 min, 60+ min.
3. **Style** ([references/style-playbooks.md](./references/style-playbooks.md)): `storytelling`, `slides`, `tutorial`, or hybrid.
4. **Language & Locked Voice Preset**: Default `ko` (or user's language); lock **one** Vids AI Voiceover preset (e.g., `Narrator`, `Educator`) across all parts.
5. **Aspect Ratio & Visual Style Anchor**: Default `16:9`; define one reusable Style Anchor string so every `Veo 3.1` / `Gemini Omni` clip shares consistent lighting, lens, and color palette.

### Step 2: Draft Master `storyboard.json`

Run `python3 scripts/plan_budget.py --init-template storyboard.json` for a starter template, then author `chapters` → `scenes`:
- **Scene Granularity (35–65 s sweet spot)**: Avoid 10 s micro-scenes (which exhaust the 50-audio-object cap) and >95 s static monologues. Include `on_screen_text` (2–4 crisp bullets per scene) so `.pptx` slides and canvas overlays populate cleanly.
- **Visual Object Economy**: Make ~45%+ of scenes zero-video-object types (`slide`, `image`, `diagram`, `chart`, `text_card`) to preserve the 50-video-object limit and monthly Veo/Omni generation quota.
- **TTS-Clean Scripts**: Write pure spoken prose in `script` (no URLs, raw markdown, slashes, or shorthand like `3x` / `->`). Korean baseline: ~280 chars/min (excluding spaces); English: ~145 words/min.

### Step 3: Validate, Lint & Auto-Optimize

Run the budget planner (add `--auto-optimize` if micro-scenes or oversized monologues need automatic rebalancing):

```bash
python3 scripts/plan_budget.py \
  --plan storyboard.json \
  --out vids_production_pack \
  --auto-optimize
```

Review `vids_production_pack/budget_report.md`:
- **Mode A — Single Vids Project**: ≤ 26 min, ≤ 45 video objects, ≤ 42 audio objects (and ≤ 40 slides for AI Slides).
- **Mode B — Multi-Part Split & Stitch**: Exceeds safe single-project headroom → automatically partitioned at chapter boundaries into `Part 01`, `Part 02`, ...
- Fix any `CRITICAL` warnings or `🎙️ TTS Pronunciation Lint` flags in `storyboard.json` and re-run until clean.

### Step 4: Generate Workspace Accelerators (`.pptx`, `.html`, Drive Upload)

Generate both the 16:9 `.pptx` decks (with Speaker Notes) and the interactive HTML Control Room:

```bash
python3 scripts/build_slides_pptx.py --pack-dir vids_production_pack
python3 scripts/render_storyboard_html.py --pack-dir vids_production_pack
```

- **Present `storyboard_preview.html`** (copy to the conversation artifact directory if presenting as a user-facing interactive HTML artifact).
- **Optional Google Drive Upload**: If the `gdrive` plugin is connected and the user wants files staged in Drive, upload `part_XX_slides.pptx` and/or `part_XX_gemini_doc.md` via `gdrive` (see [references/workspace-and-browser-automation.md](./references/workspace-and-browser-automation.md)).
- **3-Click Vids Assembly**:
  1. Open `part_XX_slides.pptx` in Google Slides → **File → Convert to video**.
  2. In Google Vids, select **Voiceover → Replace with speaker notes → All scenes** with the locked preset.
  3. Swap designated hero scenes with `Veo 3.1` / `Gemini Omni` clips (using prompts from `storyboard_preview.html`) or Recording Studio takes, leave 0.5–1.0 s boundary breathing room, and export each part via **Share → Download / Export as MP4** (`part_01.mp4`, `part_02.mp4`, ...).

### Step 5: Master & Stitch Exported MP4 Parts

Once exported MP4s (and optional `.srt` / `.vtt` captions) are placed in `./exports/`:

```bash
# 1. Dry-run pre-flight check
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --crossfade 0.5 --embed-subs --dry-run

# 2. Full mastering render (1080p/30fps + -14 LUFS + MP4/YouTube chapters + SRT/VTT + soft subs)
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --crossfade 0.5 --embed-subs
```

### Verification Gate
- [ ] `budget_report.md` passes with 0 `CRITICAL` warnings and clean TTS lint.
- [ ] Each `part_XX_slides.pptx` stays ≤ 40–45 slides with clean spoken Speaker Notes.
- [ ] Mastered `master_final.mp4` has uniform `-14 LUFS` loudness, embedded chapter markers, `master_final_chapters.txt` starting at `00:00`, and synced `.srt`/`.vtt`/embedded subtitles across every part seam.
