# Production Style Playbooks for Google Vids

Select the playbook matching the user's input source and target format. Hybrid projects can combine elements from all three.

---

## Playbook 1: Storytelling & YouTube Informational Videos (Doc / Outline → Vids)

Best for: Deep-dive explainers, essays, product stories, documentary-style YouTube videos (10–60+ min).

### Structure Template
1. **Cold Open / Hook (0:00–0:45)**: High-impact problem statement or visual hook (1–2 Veo/Gemini Omni AI clips or dramatic stock footage).
2. **Roadmap / Promise (0:45–1:30)**: Visual table of contents showing the main chapters.
3. **Core Chapters (3–7 min each)**: Each chapter = 1 title card + 4–7 scenes (35–60 s each).
   - Alternate visual density every 15–25 seconds using on-canvas object timing (text callouts, diagrams, cropped zoom images) **inside** the same scene so you maintain visual energy without multiplying scene/audio object counts.
4. **Synthesis & CTA (final 1–2 min)**: Key takeaways + next-step call to action.

### Visual Asset Budget (to stay under 50 video objects & AI quotas)
- **~45% Motion graphics & annotated images**: High-res stills, charts, diagrams, kinetic text cards on the Vids canvas (0 video objects!).
- **~35% Stock video & subtle background loops**: Royalty-free Vids content library clips (reused or trimmed cleanly).
- **~20% Generative AI B-roll (`Veo 3.1` / `Gemini Omni`)**: Reserved for chapter openers, abstract metaphors, and key emotional peaks (4–8 s clips).

### Vids Execution Steps
1. Paste or reference the master outline Doc when starting a new Vids project (or start from your brand template for Multi-Part projects to guarantee visual consistency).
2. Build scenes chapter-by-chapter following `part_XX_vids_guide.md`.
3. Open **Voiceover** panel → paste each scene's cleaned narration script → click **All scenes** (or per scene) to generate AI voiceovers in one consistent voice preset.
4. Adjust object timing on the timeline so text/diagrams appear in sync with spoken phrases.

---

## Playbook 2: Presentation & Lecture Videos (Google Slides → Vids)

Best for: Courses, webinars, executive briefings, onboarding, academic or technical talks.

### Pre-Flight Slides Optimization (Before Importing)
1. **Clean Unsupported Elements**: Google Vids does **not** import Word Art or embedded videos from Google Slides. Replace Word Art with standard styled text, and note embedded videos to re-insert directly inside Vids.
2. **Write Spoken Speaker Notes**: Convert terse slide bullets into conversational spoken narration inside each slide's **Speaker Notes**. Target 45–140 Korean characters (~10–30 s) or 150–300 characters (~30–60 s) per slide depending on density.
3. **Chunk Decks by Limit**:
   - With AI Voiceover: Keep **≤ 40 slides per Vids part** (hard cap is 45 slides; leaving room for BGM/SFX stays under 50 audio objects).
   - If a deck has 75 slides, split the Google Slides file into `Deck_Part1 (Slides 1–38)` and `Deck_Part2 (Slides 39–75)` at a natural chapter divider.

### Vids Conversion Steps
1. Open the slide deck in Google Slides → **File → Convert to video** (or in Vids: **File → Import slides**).
2. Choose **Replace with speaker notes** (when you prepared exact scripts in Speaker Notes) or let Gemini draft scripts from slide content, then review every scene in the **Scripts / Voiceover** panel.
3. Generate AI voiceovers across **All scenes** with a single voice preset (`Educator` / `Narrator`).
4. **Upgrade Static Slides Selectively**:
   - Keep dense data/architecture slides clean with restrained label entrances.
   - Replace 2–3 hero static images per chapter with subtle motion (slow crop/pan) or select an image → **Generate video** (`Veo`/`Omni`) to animate key concepts.
   - Add 0.5 s visual breathing pause after dense charts before transitioning.

---

## Playbook 3: AI Avatar & Screen-Recording Tutorials (Hybrid Demo → Vids)

Best for: Software walkthroughs, coding tutorials, customer education, HR/compliance training.

### Structure & Pacing Pattern
- **Intro & Chapter Bridges (AI Avatar)**: Use `Veo 3.1` AI Avatars for the opening greeting, chapter transitions, and closing recap (15–40 s each). This establishes presenter rapport without burning avatar generation limits on the whole video.
- **Hands-On Demonstrations (Vids Recording Studio)**:
  - Capture screen + voice (or screen + camera bubble) in focused **5–15 minute segments** (hard cap is 30 min per take).
  - **Teleprompter Tip**: Always paste the scene's demo script into the Vids Script panel *before* opening Recording Studio so the read-along teleprompter is ready.
- **Concept Diagrams / Callouts**: Insert crisp static title/diagram scenes between demos to let viewers absorb steps.

### Audio & Editing Consistency
- Avoid jarring switches between loud AI avatars and quiet microphone recordings:
  - Record in a quiet room, maintain steady mic distance, and trim long silences or filler words inside Vids.
  - When stitching multiple parts (or normalizing a single export), run `scripts/stitch_vids_parts.py --mode normalize` to equalize speech loudness to `-14 LUFS` across avatar and mic segments.
- Generate **Auto-captions** inside Vids only after narration/recording edits are final, then proofread technical terms, product names, and acronyms.
