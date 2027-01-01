# AI Voiceover, Scripts & Generative Clip Prompting Guide

Use this reference when drafting narration scripts and generative video prompts (`Veo 3.1` / `Gemini Omni`) for Google Vids.

---

## 1. Narration Pacing & Script Hygiene

### Speaking Speed Calibration
Use these baseline rates to estimate spoken runtime (also built into `scripts/plan_budget.py`):
- **Korean (`ko`)**: ~280 characters/min excluding spaces (~350 characters/min including spaces). Add +1.5 s per scene for visual transition breathing room.
- **English (`en`)**: ~145 words/min. Add +1.5 s per scene for transition breathing room.
- **Japanese (`ja`)**: ~300 characters/min.

### Writing Clean Scripts for Google Vids AI Voiceover & Avatars
Google Vids AI voiceovers and Veo 3.1 avatars support Korean, English, Japanese, Spanish, Portuguese, French, German, Italian, and 24+ languages.

**Script Rules (Apply before exporting copy-paste guides):**
1. **Strip all Markdown formatting**: Never leave `**bold**`, `# headings`, `- bullets`, backticks, or URLs inside voiceover text—TTS reads them awkwardly or breaks rhythm.
2. **Watch mixed-language scenes**: If a single scene mixes languages heavily, Vids auto-detects the majority language. In Korean scripts, avoid long untranslated English sentences; spell out tricky acronyms or loanwords naturally if pronunciation sounds off during preview (e.g., `SQL` → `에스큐엘` or `시퀄`, `UI/UX` → `유아이 유엑스`).
3. **Punctuate for breath & pacing**:
   - Keep sentences under 20–25 words (or ~45–60 Korean chars).
   - Use commas `,`, periods `.`, and paragraph breaks to create natural micro-pauses.
   - Avoid slashes (`/`) and symbols (`&`, `->`, `~`); write spoken words (`또는`, `에서`, `그리고`).
4. **Normalize numbers and units**: Write `약 30분` or `2026년 2월` cleanly; spell out ambiguous symbols (`3x` → `세 배`, `50%` → `50퍼센트`).
5. **Single voice rule**: Stick to one AI voice preset across the entire long video unless deliberately scripting a dialogue/interview.

---

## 2. Generative AI B-Roll Prompting (`Veo 3.1` / `Gemini Omni`)

Inside Google Vids, AI-generated clips are short (typically 4–15 seconds depending on the model/slider) and count toward monthly generation quotas and the 50-video-object limit.

### Reusable Visual Style Anchor
Before writing individual clip prompts for a long video, define **one Style Anchor** and append it to every AI clip prompt so scenes across a 30–60 minute video look like they belong to the same film:

```text
Style Anchor Example:
"Clean modern editorial documentary style, warm soft daylight, subtle shallow depth of field, 35mm cinematic lens, muted slate blue and warm ivory color palette, smooth stabilized camera motion, no text overlays, no watermarks."
```

### 5-Part Clip Prompt Formula
1. **Subject & Single Clear Action**: Describe one concrete motion (avoid packing 3 plot beats into an 8-second clip).
2. **Environment & Lighting**: Location, time of day, lighting direction/mood.
3. **Camera Framing & Motion**: e.g., `slow dolly-in`, `steady medium shot`, `gentle aerial pan`.
4. **Style Anchor**: Append the project's locked Style Anchor verbatim.
5. **Audio Cue**: Specify `"subtle ambient room tone, no spoken dialogue"` when the clip will sit under a Vids AI Voiceover, preventing clashing voices.

### Maintaining Consistency Across Long Videos
- **Image-to-Video / Reference Images**: For recurring characters, mascots, or product shots, generate or upload a clean hero image first, place it in Vids, and animate it using image-led generation so visual identity stays locked.
- **Cut on Motion / Thematic Bridges**: Rather than trying to extend one AI clip to 3 minutes, pair 6–8 s AI establishing shots with static annotated slides, diagrams, or stock footage that carry the next 30–45 s of narration.
- **Avoid On-Screen Text in AI Clips**: Never ask `Veo`/`Omni` to render Korean or complex UI text inside generated video—add crisp, editable text layers directly on the Google Vids canvas instead.
