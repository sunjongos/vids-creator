# Google Vids Cinema-Grade Computer-Use (`/browser`) Playbook

Why this playbook exists: Local static image + Ken Burns + synthetic TTS videos feel like slideshows. **Real cinema quality** comes from driving **Google Vids' native generative & studio engines** directly via Antigravity **`/browser`** (Computer-Use):

1. **Veo 3.1 / Gemini Omni Image-to-Video** (animating consistent 16:9 keyframes into real moving footage)
2. **Native Google Vids AI Voiceovers & Veo 3.1 AI Avatars** (24+ languages including natural Korean)
3. **Google Vids Stock Library** (real 4K/HD motion B-roll + real studio-recorded BGM tracks)
4. **Native Kinetic Animations, Dissolve Transitions & Auto-Captions**

---

## 1. Environment Check: Local Desktop vs. Remote Cloud

Before invoking `/browser` on `docs.google.com/presentation` or `docs.google.com/videos`:

| Environment | Can `/browser` drive Google Vids? | Recommended Action |
| :--- | :---: | :--- |
| **Local Antigravity Desktop App** (Built-in Browser) | **YES** (supports persistent Google sign-in & Take Control handoff) | Run the generated `part_XX_browser_prompt.md` directly via `/browser`! |
| **Local Antigravity CLI / IDE + Signed-In Chrome** | **YES** (Chrome DevTools MCP attaches to active signed-in Chrome profile) | Run `/browser` directly against your signed-in Chrome window (allow remote debugging within 60s). |
| **Remote / Cloud Antigravity Sandbox** | **NO** (remote sandbox has no interactive Google Account login takeover) | Complete Stages 1–2 (generate consistent 16:9 keyframes → embed into `part_XX_slides.pptx` → upload native Google Slides to Drive via `gdrive` → generate `part_XX_browser_prompt.md`), then instruct the user to run the `/browser` super-prompt in **Local Antigravity App / CLI** (or open the Slides link directly). **Never** loop on `accounts.google.com` login walls. |

---

## 2. The Hybrid "Keyframe Slides → Veo Image-to-Video" Secret

Dragging 40 timeline clips from scratch with pixel-level Computer-Use is slow and error-prone. Instead, split the work intelligently:

1. **Code/API does the heavy lifting (100% deterministic)**:
   - Generate consistent 16:9 hero photographs with `generate_image` (same character, wardrobe, lighting, lens).
   - Pack all full-bleed 16:9 images + pure spoken Korean/target **Speaker Notes** into `part_XX_slides.pptx` via `scripts/build_slides_pptx.py --images-dir ./scene_images`.
     - Note: Hero `veo_i2v` / `ai_clip` scenes are embedded as **100% borderless, text-free full-bleed images** so Google Vids' `Generate video` (Veo 3.1 / Omni) animates pure photography without warping text!
   - Upload to Google Drive as **native Google Slides** (`gdrive mutate upload ... --mime-type "application/vnd.google-apps.presentation"`).
2. **`/browser` Computer-Use does ONLY the high-leverage native Vids magic**:
   - **Step A (30s)**: Open the native Google Slides URL → click **File → Convert to video** → all scenes, full-bleed keyframes, and scripts appear instantly in Google Vids!
   - **Step B (30s)**: Open **Voiceover** → **All scenes** → **Replace with speaker notes** → choose locked preset (`Narrator` / `Educator`) → click **Generate**.
   - **Step C (Cinema Upgrade — 3–8 min)**: Loop through every `veo_i2v` scene in `part_XX_browser_runbook.json`:
     - Select scene on bottom timeline → click the full-bleed keyframe image on canvas → click **`Generate video`** (`Veo 3.1` / `Gemini Omni`) → paste the **motion-only prompt** → **wait 30–120s** → replace static photo with real animated footage (and mute the generated clip's ambient track if narration plays over it).
     - For `vids_stock` scenes: open **Stock → Videos** → search the pre-written English query → insert HD motion B-roll matching scene pacing.
     - For `veo_avatar` scenes: remove voiceover audio for that scene → open **AI Avatars** → generate presenter clip with the scene script.
   - **Step D (Studio Audio & Polish — 60s)**:
     - Open **Stock → Music** → search `bgm_query` → insert continuous real studio BGM → set volume ducking to **15–20%** with smooth fade-in/out.
     - Apply **Dissolve (0.5s)** transition to all scenes + enable **Auto-captions** (review key terms).
   - **Step E (Export)**:
     - Click **Share dropdown → Download / Export as MP4** → save as `./exports/part_01.mp4`.

---

## 3. Computer-Use Resilience & Guardrails (Do Not Break These!)

1. **Async Generation Waits**: Veo 3.1 / Gemini Omni clip generation takes **30 to 120 seconds**; batch AI Voiceover takes **15 to 45 seconds**. Always poll visually / wait cleanly until the spinner disappears and the preview thumbnail renders—never refresh the tab mid-generation!
2. **Quota Guard**: If Google Vids reports a monthly AI video generation limit (`Veo` / `Omni` quota reached), seamlessly fall back for the remaining scenes to **Vids Stock Videos** (`stock_query`) + subtle zoom/crop motion rather than failing the whole project.
3. **30-Minute Lock Guard**: After batch Voiceover generation updates every scene's duration, check the bottom-right total timeline duration. If a part accidentally crept past `29:30`, trim non-essential pauses or move the last chapter into the next part before adding BGM/exporting.
4. **Multi-Part Continuity**: For videos > 30 minutes (`Mode B`), run `part_01_browser_runbook.json`, `part_02_browser_runbook.json`, ... sequentially using the exact same voice preset, music track family, and transition style, then finish with `scripts/stitch_vids_parts.py --mode normalize --crossfade 0.5 --embed-subs`.
