---
name: vids-creator
description: >-
  End-to-end autonomous video production suite for Google Vids and standalone
  1080p MP4 delivery (5 to 90+ minutes). Validates and auto-optimizes scene
  budgets against Google Vids caps (30-minute lock, 50 video/audio objects, 45
  AI Slides), lints TTS scripts, exports 16:9 .pptx decks with Speaker Notes and
  interactive HTML storyboards, autonomously renders complete 1080p MP4 videos
  (AI visuals + Neural TTS + Pillow editorial overlays + Ken Burns motion +
  ambient BGM + -14 LUFS mastering + chapters + burned/soft subtitles), uploads
  ready assets to Google Drive, and stitches multi-part Vids MP4 exports. Use
  when making a video with Google Vids, autonomously rendering a narrated video
  from a topic/doc/slides, converting Docs or Google Slides to Vids, or
  mastering/stitching Vids MP4 parts.
---

# `vids-creator` — Autonomous & Google Vids Video Production Suite

Produce broadcast-consistent 5-minute to 90+ minute videos in **two seamless
delivery tracks**—either **Google Vids Workspace Assembly** (3-click Slides /
`@Doc` import) or **Full Autonomous 1080p MP4 Rendering** (zero manual clicks;
playable immediately and importable directly into Google Vids via Drive).

## Bundled Resources

Load references on demand via `get_skill_resources` or file view:
- [references/vids-limits-and-architecture.md](./references/vids-limits-and-architecture.md) — Exact Google Vids hard caps (30-min lock, 50 video/audio objects, 45 AI Slides) and multi-part continuity invariants.
- [references/style-playbooks.md](./references/style-playbooks.md) — Playbooks for (1) Storytelling/YouTube videos, (2) Google Slides → Vids lectures, and (3) AI Avatar + Recording Studio tutorials.
- [references/ai-prompts-and-voiceover.md](./references/ai-prompts-and-voiceover.md) — Korean/multilingual AI Voiceover script rules and Visual Style Anchor prompting for `Veo 3.1` / `Gemini Omni` / `generate_image`.
- [references/workspace-and-browser-automation.md](./references/workspace-and-browser-automation.md) — Workspace upload (`gdrive`), 3-click `.pptx` / `@Doc` import, autonomous MP4 rendering track, and `/browser` rules.

Executable Python tools (`scripts/`):
- [scripts/plan_budget.py](./scripts/plan_budget.py) — Schema validator, TTS pronunciation hazard linter, `--auto-optimize` scene consolidator/splitter, Mode A vs. Mode B router, and production pack generator.
- [scripts/build_slides_pptx.py](./scripts/build_slides_pptx.py) — Zero-dependency 16:9 `.pptx` generator (`part_XX_slides.pptx`) with cleaned narration pre-filled inside **Speaker Notes** (auto-splits decks > 45 slides).
- [scripts/render_storyboard_html.py](./scripts/render_storyboard_html.py) — Interactive `storyboard_preview.html` Production Control Room (limit gauges, timeline strip, filters, 1-click Copy Script / Copy Prompt).
- [scripts/render_autonomous_video.py](./scripts/render_autonomous_video.py) — **Full Autonomous 1080p MP4 Renderer**: Neural TTS (`edge-tts`), Pillow editorial overlays, Ken Burns motion, C-native FFmpeg ambient BGM pad, lossless MPEG-TS H.264 concat, `-14 LUFS` mastering, MP4/YouTube chapters, burned-in + `mov_text` soft subtitles, decode error self-check, and QA frame extraction.
- [scripts/stitch_vids_parts.py](./scripts/stitch_vids_parts.py) — `ffmpeg` multi-part mastering pipeline for exported Google Vids MP4 parts (1080p/30fps normalize or lossless MPEG-TS `--mode fast`, `-14 LUFS`, crossfade, MP4/YouTube chapters, `.srt`/`.vtt` + `--embed-subs`).

---

## Production Workflow

### Step 1: Intake & Architecture Alignment

Establish five parameters (infer sensible defaults if unspecified):
1. **Source & Goal**: Topic/doc/blog, existing Google Slides deck, or tutorial outline.
2. **Target Total Runtime**: e.g., 5 min, 15 min, 30 min, 60+ min.
3. **Style** ([references/style-playbooks.md](./references/style-playbooks.md)): `storytelling`, `slides`, `tutorial`, or hybrid.
4. **Language & Voice**: Default `ko` (or user's language); lock one Vids preset (e.g., `Narrator`, `Educator`) and matching Neural TTS voice (e.g., `ko-KR-SunHiNeural`, `en-US-AvaNeural`).
5. **Delivery Mode**:
   - **Autonomous Full MP4** (default whenever the user asks the agent to produce the finished video end-to-end)
   - **Google Vids Workspace Pack** (native Slides + `@Doc` + HTML Control Room)
   - **Both** (recommended: deliver finished MP4 + native Slides/Doc in one Drive folder!)

### Step 2: Draft Master `storyboard.json`

Run `python3 scripts/plan_budget.py --init-template storyboard.json` for a starter template, then author `chapters` → `scenes`:
- **Scene Granularity (35–65 s sweet spot)**: Avoid 10 s micro-scenes (which exhaust the 50-audio-object cap) and >95 s static monologues. Always populate `on_screen_text` (2–4 crisp bullets per scene).
- **Composition Rule for Autonomous Visuals**: When generating 16:9 visuals with `generate_image`, frame subjects slightly on the **right half/third** with clean soft bokeh on the left third so editorial title/bullet cards sit cleanly without overlapping faces or key details. Always forbid embedded text/watermarks inside generated photos.
- **TTS-Clean Scripts**: Write pure spoken prose in `script` (spell out numbers/units cleanly in Korean like `15미터`, `20퍼센트`, `5센티미터`; avoid raw URLs, markdown, slashes, or shorthand like `3x` / `->`).

### Step 3: Validate, Lint & Auto-Optimize

```bash
python3 scripts/plan_budget.py \
  --plan storyboard.json \
  --out vids_production_pack \
  --auto-optimize
```

Inspect `vids_production_pack/budget_report.md` and resolve all `CRITICAL` warnings and `🎙️ TTS Pronunciation Lint` flags before rendering.

### Step 4: Generate Workspace Accelerators (`.pptx` & `.html`)

```bash
python3 scripts/build_slides_pptx.py --pack-dir vids_production_pack
python3 scripts/render_storyboard_html.py --pack-dir vids_production_pack
```

- Copy `storyboard_preview.html` into the conversation artifact directory (`UserFacing: true`) so the user has an interactive Production Control Room.

### Step 5A: Autonomous End-to-End 1080p MP4 Render (Zero Manual Clicks)

1. **Generate cohesive 16:9 visuals**: Call `generate_image(AspectRatio="16:9", ImageName="scene_01", ...)` for each scene (sharing the project's locked Visual Style Anchor, placing subjects on the right half, zero text in image) and stage them in `./scene_images/` named `scene_01.jpg`..`scene_NN.jpg`.
2. **Ensure `ffmpeg` + `edge-tts`** are available (`pip install edge-tts` if needed; `Pillow` enables frosted glass editorial overlays).
3. **Render & self-verify the complete mastered MP4**:

```bash
python3 scripts/render_autonomous_video.py \
  --pack-dir vids_production_pack \
  --images-dir ./scene_images \
  --output ./master_final.mp4 \
  --qa-frames ./qa_frames
```

4. **Mandatory Visual QA**: Inspect the 3 extracted frames in `./qa_frames/qa_frame_*.jpg` with `view_file` to confirm crisp typography, readable subtitles, and zero overlap with subjects. Confirm the script logged `0 decode errors`.
5. **Google Drive Delivery (when `gdrive` plugin is connected)**:
   - Create a project folder in Google Drive (`gdrive mutate mkdir`), then upload:
     - `master_final.mp4`, `master_final.srt`, `master_final_chapters.txt`
     - `part_XX_slides.pptx` converted natively via `--mime-type "application/vnd.google-apps.presentation"` (so the user can also click `File → Convert to video` in Google Vids anytime)
     - `part_XX_gemini_doc.md` converted natively via `--mime-type "application/vnd.google-apps.document"`
   - Bookmark the Drive playable MP4 URL and Slides URL as `.url.json` artifacts (`UserFacing: true`).

### Step 5B: Stitch & Master Multi-Part Google Vids Exports (Manual Vids Track)

When the user edits and exports multiple parts (`part_01.mp4`, `part_02.mp4`, ...) directly from Google Vids:

```bash
# Dry-run pre-flight check
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --crossfade 0.5 --embed-subs --dry-run

# Full mastering render (or use --mode fast for lossless MPEG-TS H.264 join)
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --crossfade 0.5 --embed-subs
```

### Final Verification Gate
- [ ] `budget_report.md` has 0 `CRITICAL` warnings and 0 TTS pronunciation lint errors.
- [ ] Autonomous MP4 passed `ffmpeg -v error -i master_final.mp4 -f null -` with zero decode errors and 3 visually inspected QA frames.
- [ ] Mastered video has `-14 LUFS` 48 kHz stereo AAC audio, embedded MP4 chapters + `00:00`-anchored YouTube chapters file, and synced `.srt`/`.vtt` + `mov_text` soft subtitles.
