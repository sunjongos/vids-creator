# Google Workspace (`gdrive`), Autonomous MP4 & `/browser` Automation Guide

Google Vids (`application/vnd.google-apps.vid`) does not expose a public scene-editing REST API. Use these sanctioned automation tracks in Antigravity depending on whether the user wants a **zero-click finished MP4** or a **native Google Vids timeline**.

---

## Track 0: Full Autonomous 1080p MP4 Rendering + Drive Delivery (Zero Manual Clicks)

When the user asks the agent to produce the finished video directly:

1. Generate cohesive 16:9 visuals for each scene with `generate_image(AspectRatio="16:9")` (position subjects on the right half/third so left-side editorial cards never cover faces; forbid text inside generated photos).
2. Run `scripts/render_autonomous_video.py --pack-dir vids_production_pack --images-dir ./scene_images --output ./master_final.mp4 --qa-frames ./qa_frames`.
3. Inspect the 3 QA frames with `view_file` and verify `0 decode errors`.
4. If `gdrive` is connected, upload `master_final.mp4`, `.srt`, and `_chapters.txt` alongside the native Google Slides deck (`--mime-type "application/vnd.google-apps.presentation"`) and Google Doc (`--mime-type "application/vnd.google-apps.document"`):
   - The user can immediately play/download/publish `master_final.mp4` OR import it directly into Google Vids (**Insert → Drive**, up to 95 min / 4 GB supported!).

---

## Track 1: 3-Click Google Slides `.pptx` Fast-Track

Instead of manually creating 40 scenes and pasting 40 voiceover scripts in the Vids UI:

1. Generate per-part 16:9 PowerPoint decks with pre-populated **Speaker Notes**:
   ```bash
   python3 scripts/build_slides_pptx.py --pack-dir vids_production_pack
   ```
2. **If the `gdrive` plugin is connected**, upload the generated `.pptx` decks (and optionally `part_XX_gemini_doc.md`) directly to the user's Google Drive folder using the `gdrive` skill/CLI so they appear ready in Drive.
3. The user opens `part_01_slides.pptx` in **Google Slides** → **File → Save as Google Slides** (if not auto-converted on upload) → **File → Convert to video**:
   - In Google Vids, click **Voiceover** → **Replace with speaker notes** → **All scenes** → **Generate voiceovers**.
   - Every slide becomes a timed scene with its exact cleaned narration!
   - Replace hero placeholder slides selectively with `Veo 3.1` / `Gemini Omni` clips or Recording Studio demos using `storyboard_preview.html`.

---

## Track 2: Gemini-in-Vids `@Doc` Prompt Fast-Track

For narrative/storytelling videos starting from `vids.new`:

1. `plan_budget.py` automatically generates `part_XX_gemini_doc.md` for each part.
2. Upload `part_XX_gemini_doc.md` to Google Drive as a Google Doc (via `gdrive` plugin if connected, or manual upload).
3. Open `https://vids.new` → in **"Help me create a video"**, reference `@part_01_gemini_doc` and prompt:
   > *"Create a full storyboard and scene-by-scene narration strictly following `@part_01_gemini_doc`, keeping the exact chapter structure and spoken script tone."*

---

## Track 3: When & How to Use `/browser`

- **Remote / Cloud Antigravity Conversations**: Built-in remote sandbox browsers do not support interactive Google Account login takeover. **Do not** attempt to automate `docs.google.com/videos` via the browser subagent in remote sessions; always use Track 1 (`.pptx` + `gdrive`) or Track 2 (`@Doc` + `storyboard_preview.html`).
- **Local Antigravity Desktop App or Local CLI/IDE + Signed-In Chrome**:
  - When running locally where the user's Google Workspace session is signed in, `/browser` can assist with repetitive form actions (e.g., opening `vids.new`, pasting scene scripts into the Voiceover side panel, or triggering `Share → Export as MP4`).
  - Even locally, prefer **Track 1 (`build_slides_pptx.py`)** for initial scene & script population—it imports 40 scenes in seconds with zero DOM flakiness—and reserve manual or `/browser` steps for final visual polish and MP4 export.

---

## Downloading Google Vids via Google Drive

- **Standard UI**: Open the Vid → **Share dropdown (top-right) → Download / Export as MP4**.
- **Drive API Nuance**: Unlike Docs or Slides, `files.export` fails on Google Vids files with `fileNotExportable`. Programmatic downloads of `application/vnd.google-apps.vid` require the Drive v3 Long-Running Operation `files.download` endpoint.
