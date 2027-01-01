# Google Vids Limits & Long-Form Architecture Reference

Use this reference when designing, budgeting, or troubleshooting long-form videos in Google Vids.

## 1. Platform Hard Limits vs. Safe Production Targets

Google Vids enforces strict per-project caps. Exceeding the 30-minute limit locks all editing actions except trimming/shortening until the timeline is back under 30 minutes.

| Resource | Hard Limit (per Vids Project) | Safe Target (per Part) | Why Leave Headroom? |
| :--- | :--- | :--- | :--- |
| **Total project duration** | **30 minutes** (1,800 s) | **≤ 26 minutes** (1,560 s) | AI voiceover pacing varies ±10–15% vs. estimates; transitions add time. |
| **Recording Studio take** | **30 minutes** per clip | **≤ 20 minutes** per take | Easier retakes, lower browser crash risk, cleaner chapter breaks. |
| **Imported media clip** | **95 minutes** or **4 GB** | **≤ 25 minutes**, **< 2 GB** | Imported clips > 30 min lock other edits until trimmed ≤ 30 min inside Vids. |
| **Video objects** | **50 video objects** | **≤ 45 video objects** | Counts every video clip (screen recordings, stock video, Veo/Omni AI clips, avatar clips). |
| **Audio objects** | **50 audio objects** | **≤ 42 audio objects** | Counts **every** voiceover clip + BGM track + SFX clip combined. |
| **Google Slides import (AI)** | **45 slides** (with AI voiceover) | **≤ 40 slides** | Each slide creates a scene + 1 voiceover audio object; reserve slots for BGM/SFX. |
| **Google Slides import (Manual)** | **100 slides** (no AI) | **≤ 80 slides** | Still bounded by 30-minute duration and 50-audio-object cap once narration is added. |
| **Version history** | Project edit-history cap | Duplicate before heavy polish | If Vids warns about version history limit, choose **File → Make a copy** to continue. |
| **AI Video Clip (`Veo 3.1` / `Gemini Omni`)** | 4–15 s per clip; monthly quota | Reserve for high-impact beats | Quota resets 12:00 AM PT on the 1st of each month; do not burn quota on static talking points. |

### The #1 Long-Video Trap: The 50-Audio-Object Ceiling

Even a 15-minute video will break inside a single Vids project if it is sliced into 55 short 15-second scenes with individual AI voiceovers (55 audio objects > 50 limit).

**Rules to avoid hitting object caps:**
1. **Target 35–65 seconds per scene** (about 25–42 scenes for a 25-minute part) instead of 10-second micro-scenes.
2. **Use continuous BGM tracks** spanning entire chapters rather than short repeated BGM clips.
3. **Budget audio explicitly**: `Total Audio Objects = Voiceover Scenes + BGM Clips + SFX Clips ≤ 45`.
4. **Use images/text/shapes for static visuals**: Static images, text blocks, and Slide graphics do **not** consume the 50-video-object quota.

---

## 2. Single-Project vs. Multi-Part Split-and-Stitch Decision

Run `scripts/plan_budget.py` on the storyboard JSON to automatically choose the architecture:

- **Mode A — Single Project**:
  - Estimated duration ≤ 26 min AND video objects ≤ 45 AND audio objects ≤ 42 (and slides ≤ 40 if using AI Slides-to-Video).
  - Build everything in one Google Vids file, polish, and export directly to MP4 (`Share dropdown → Download / Export as MP4`).
- **Mode B — Multi-Part Split & Stitch**:
  - Triggered whenever any single limit exceeds safe targets (e.g., 35–90 minute deep-dive lecture, course, or documentary; or 60+ narrated scenes).
  - Split cleanly at **chapter boundaries** into `Part 01`, `Part 02`, ... `Part NN`.
  - Produce each part as its own Google Vids project, export each as MP4 (`part_01.mp4`, `part_02.mp4`, ...), and stitch them into a single master MP4 with `scripts/stitch_vids_parts.py`.

---

## 3. Multi-Part Continuity Protocol (Invisible Seams)

When building across multiple Vids projects, enforce these invariants so viewers cannot tell where parts were joined:

1. **Create a Master Template first**: Build `Part 00_Template` with locked aspect ratio (e.g., 16:9), brand typography, lower-third styles, color palette, and BGM volume setting, then **Make a copy** for `Part 01`, `Part 02`, etc.
2. **Lock the Voiceover / Avatar Preset**: Use the exact same AI voice preset (e.g., `Narrator` / `Educator`) and language across every part.
3. **Standardize BGM & Volume Ducking**: Use the same BGM track family and keep BGM low (-18 dB to -24 dB relative to speech, or consistent low volume slider in Vids). Fade BGM out cleanly at the last 1.5 s of Part N and fade in at the start of Part N+1 if chapters change mood.
4. **Boundary Breathing Room**:
   - Add **0.5–1.0 s** of visual/audio tail silence at the end of Part N and **0.3–0.5 s** lead-in at the start of Part N+1.
   - Never split mid-sentence or mid-animation. Always split on a chapter title card or natural section pause.
5. **Consistent Export Naming**: Name exported files sequentially (`part_01.mp4`, `part_02.mp4`, ...) and keep matching `.srt` files (`part_01.srt`, `part_02.srt`, ...) if merging subtitles.

---

## 4. Exporting & Drive Notes

- **Standard UI Export**: In Google Vids, click the **Share** dropdown (top-right) → **Download** / **Export as MP4** (or **File → Download as MP4** depending on UI version).
- **Google Drive API Note**: Standard Drive `files.export` returns `fileNotExportable` for Google Vids files. Programmatic download requires the Drive API Long-Running Operation (`files.download`) endpoint.
