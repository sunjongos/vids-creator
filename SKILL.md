---
name: vids-creator
description: >-
  Plans, storyboards, scripts, budgets, and stitches long-form videos created with
  Google Vids. Automatically routes between single-project workflows (under 30
  minutes and 50 video/audio objects) and multi-part split-and-stitch workflows
  (30+ minutes or 50+ objects) with ffmpeg loudness normalization, chapter markers,
  and SRT subtitle merging. Use when the user asks to make a long video with
  Google Vids, convert a long document or Google Slides deck into a Vids video,
  design an AI avatar or screen-recording tutorial in Vids, or stitch exported
  Google Vids MP4 parts into one master video.
---

# Google Vids Long-Form Video Production

Produce reliable 10-minute to 90+ minute videos in Google Vids without hitting
its per-project hard limits (**30-minute timeline lock**, **50 video objects**,
**50 audio objects**, and **45 AI Slides**).

## Bundled Resources

Read reference docs on demand (via `get_skill_resources` or direct file read):
- [references/vids-limits-and-architecture.md](./references/vids-limits-and-architecture.md) — Exact Google Vids hard caps, safe headroom targets, and multi-part continuity rules.
- [references/style-playbooks.md](./references/style-playbooks.md) — Playbooks for (1) Storytelling/YouTube videos, (2) Google Slides → Vids lectures, and (3) AI Avatar + Screen-Recording tutorials.
- [references/ai-prompts-and-voiceover.md](./references/ai-prompts-and-voiceover.md) — Korean/multilingual AI Voiceover script hygiene and consistent Veo 3.1 / Gemini Omni B-roll prompting.
- [scripts/plan_budget.py](./scripts/plan_budget.py) — Validates storyboards against Vids limits, auto-routes Single vs. Multi-Part, and generates ready-to-paste per-part Vids guides + `parts_manifest.json`.
- [scripts/stitch_vids_parts.py](./scripts/stitch_vids_parts.py) — Stitches exported `part_XX.mp4` files with `ffmpeg` (`-14 LUFS` loudness normalization, uniform 1080p/30fps, optional crossfade, MP4 + YouTube chapters, and offset-shifted SRT subtitle merging).

---

## Step-by-Step Workflow

### Step 1: Intake & Style Classification

Confirm or infer these five inputs before drafting:
1. **Topic & Source Material**: Outline, doc, blog post, existing Google Slides, or demo list.
2. **Target Total Runtime**: e.g., 15 min, 25 min, 45 min, 60 min.
3. **Production Style** (can be hybrid — consult [references/style-playbooks.md](./references/style-playbooks.md)):
   - `storytelling`: Doc/idea → narrative YouTube or explainer video (AI Voiceover + stock/graphics + selective Veo/Omni B-roll).
   - `slides`: Google Slides deck → `File → Convert to video` using spoken Speaker Notes.
   - `tutorial`: AI Avatar chapter intros + Vids Recording Studio screen captures + teleprompter.
4. **Language & Voiceover Preset**: Default `ko` (or user's language); lock one preset (e.g., `Narrator`, `Educator`) for the entire project.
5. **Aspect Ratio & Visual Style Anchor**: Default `16:9`. Define one reusable visual **Style Anchor** if using generative AI clips (see [references/ai-prompts-and-voiceover.md](./references/ai-prompts-and-voiceover.md)).

### Step 2: Author the Master Storyboard JSON

Create `storyboard.json` organized into `chapters` → `scenes`. Run
`python3 scripts/plan_budget.py --init-template storyboard.json` if you want a
starter schema.

**Critical sizing rules while writing scenes:**
- **Prevent the 50-Audio-Object Trap**: Target **35–65 seconds per scene** instead of 10-second micro-scenes. Remember every scene voiceover + BGM track + SFX counts toward the 50-audio-object cap.
- **Zero-Video-Object Visuals**: Use canvas text cards, annotated images, charts, and Slides for ~45%+ of scenes so the 50-video-object cap and monthly Veo/Omni quotas stay healthy.
- **Clean Spoken Scripts**: Write natural spoken language in each scene's `script` field (no raw markdown bullets, symbols, or URLs). For Korean, budget ~280 chars/min (excluding spaces); for English, ~145 words/min.
- **Screen Recordings**: Keep individual Recording Studio takes ≤ 20 min (hard limit 30 min) and fill `teleprompter_notes` so the user pastes the script before opening Studio.

### Step 3: Validate Budget & Auto-Route (Single vs. Multi-Part)

Run the budget planner and auto-splitter:

```bash
python3 scripts/plan_budget.py \
  --plan storyboard.json \
  --out vids_production_pack
```

Inspect `vids_production_pack/budget_report.md` and verify:
- **Mode A — Single Project**: Total ≤ 26 min, video objects ≤ 45, audio objects ≤ 42 (and ≤ 40 slides for AI Slides). Proceed with one Vids file.
- **Mode B — Multi-Part Split & Stitch**: Any cap exceeded → automatically split at chapter boundaries into `Part 01`, `Part 02`, ... with balanced headroom and a ready `parts_manifest.json`.
- **Resolve all warnings**: If any scene triggers a script-vs-duration mismatch or `CRITICAL` single-scene overflow warning, adjust `storyboard.json` and re-run `plan_budget.py` until validation passes cleanly.

### Step 4: Produce & Export in Google Vids

Hand the generated `vids_production_pack/part_XX_vids_guide.md` file(s) to the user (or summarize the workflow):
1. **Master Template First (Mode B)**: Build one blank brand template in Google Vids (aspect ratio, fonts, lower thirds, BGM volume) and **File → Make a copy** for each part so transitions stay invisible.
2. **Import & Paste**:
   - *Slides style*: Keep ≤ 40 slides per deck part, paste cleaned narration into Speaker Notes, remove Word Art/embedded videos, then run **File → Convert to video → Replace with speaker notes**.
   - *Storytelling / Tutorial style*: Build scenes per guide, paste cleaned scripts into the **Voiceover** panel, generate AI voiceovers (**All scenes**) with the locked preset, or open **Recording Studio** with teleprompter enabled.
   - *AI B-Roll (`Veo 3.1` / `Gemini Omni`)*: Paste the exact prompts from the guide (already appended with the project's Style Anchor).
3. **Boundary Padding (Mode B)**: Leave 0.5–1.0 s breathing room at the start/end of each part; never cut mid-sentence.
4. **Export MP4**: Export each Vids project via **Share dropdown → Download / Export as MP4** and save sequentially as `part_01.mp4`, `part_02.mp4`, ... (plus optional `part_01.srt`, `part_02.srt` if exporting captions).

### Step 5: Stitch & Post-Process Multi-Part Exports (Mode B)

Once all `part_XX.mp4` files are downloaded locally, preview the stitch plan first with `--dry-run`, then render the master video:

```bash
# 1. Dry-run verification (checks streams, chapter timestamps, ffmpeg graph)
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --merge-srt --dry-run

# 2. Full render (1080p/30fps + -14 LUFS loudness norm + MP4/YouTube chapters)
python3 scripts/stitch_vids_parts.py \
  --manifest vids_production_pack/parts_manifest.json \
  --input-dir ./exports \
  --output ./master_final.mp4 \
  --mode normalize --merge-srt
```

Optional flags:
- `--crossfade 0.5`: Add a smooth 0.5 s visual & audio dissolve between parts (automatically adjusts chapter and SRT offsets).
- `--mode fast`: Lossless stream-copy concat when all exported parts already have identical resolution, FPS, codecs, and balanced loudness.

### Final Verification Checklist
- [ ] `budget_report.md` shows zero `CRITICAL` warnings and every part under 30:00 / 50 video / 50 audio objects.
- [ ] If Mode B: `master_final.mp4` plays smoothly across every part seam with no audio volume jump.
- [ ] `master_final_chapters.txt` timestamps match actual chapter openings (ready to paste into YouTube).
- [ ] If subtitles were generated: `master_final.srt` stays synced after the first part boundary.
