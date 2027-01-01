#!/usr/bin/env python3
"""
Google Vids Computer-Use (`/browser`) Runbook & Super-Prompt Generator.

Reads `normalized_storyboard.json` (plus optional native Google Slides URLs)
and compiles deterministic, cinema-grade browser automation runbooks:
- `part_XX_browser_runbook.json`: Machine-readable action graph for `/browser` or
  Computer-Use agents driving Google Slides -> Google Vids directly.
- `part_XX_browser_prompt.md`: Ready-to-run `/browser` super-prompt for Local
  Antigravity Desktop App / signed-in Chrome sessions.

Why this produces highest-quality Google Vids videos:
1. Imports full-bleed 16:9 keyframes + clean Speaker Notes in ONE click via
   Google Slides (`File -> Convert to video`) — zero brittle drag-and-drop.
2. Uses native Google Vids AI Voiceover (`Replace with speaker notes` -> `All scenes`).
3. Upgrades hero keyframe photos into real moving footage via Google Vids'
   built-in `Image -> Generate video` (`Veo 3.1` / `Gemini Omni` Image-to-Video)
   so character, wardrobe, and lighting stay 100% locked across the entire film.
4. Pulls real HD motion B-roll & studio music from Google Vids' Stock Library,
   applies native transitions + auto-captions, and exports directly to MP4.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List


def build_motion_prompt(sc: Dict[str, Any], style_anchor: str) -> str:
    """Return a clean motion-focused prompt for Vids Image-to-Video (Veo 3.1 / Omni)."""
    explicit = (sc.get("motion_prompt") or "").strip()
    if explicit:
        return explicit
    ai_p = (sc.get("ai_prompt") or "").strip()
    if ai_p:
        return (
            f"Animate this exact frame smoothly with natural subtle motion: {ai_p}. "
            "Preserve exact subject identity, wardrobe, and lighting. Smooth stabilized cinematic camera, "
            "no text overlays, no spoken dialogue."
        )
    notes = (sc.get("visual_notes") or sc.get("title") or "").strip()
    return (
        f"Subtle natural cinematic motion matching this frame ({notes}). "
        f"{style_anchor + '. ' if style_anchor else ''}"
        "Smooth stabilized gimbal drift, preserve exact subject and lighting, no text overlays, no spoken dialogue."
    )


def build_runbook_for_part(
    meta: Dict[str, Any],
    part: Dict[str, Any],
    slides_url: str,
    bgm_volume_pct: int,
) -> Dict[str, Any]:
    part_num = part["part_number"]
    scenes = part.get("scenes", [])
    voice_preset = meta.get("voiceover_preset", "Narrator")
    style_anchor = (meta.get("style_anchor") or "").strip()
    bgm_query = meta.get("bgm_query") or "warm uplifting acoustic piano ambient"
    export_filename = part.get("filename", f"part_{part_num:02d}.mp4")

    actions: List[Dict[str, Any]] = [
        {
            "step": 1,
            "action": "verify_google_session",
            "target_url": slides_url or "https://vids.new",
            "check": "Confirm user is signed into Google Workspace / Google Account (not on accounts.google.com sign-in screen). If login is required in local Antigravity App, pause and request user takeover; if in remote sandbox without takeover, abort cleanly and report.",
        },
        {
            "step": 2,
            "action": "convert_slides_to_vids",
            "slides_url": slides_url or f"<UPLOAD part_{part_num:02d}_slides.pptx TO GOOGLE SLIDES FIRST>",
            "ui_steps": [
                "Open the Google Slides deck URL.",
                "Wait for all slides and embedded full-bleed images to finish rendering.",
                "Click top menu: File -> Convert to video (파일 -> 동영상으로 변환).",
                "Wait for the new Google Vids tab/editor to load with all scenes on the bottom timeline.",
                f"Rename the Google Vids project title (top-left) to: {part.get('title', meta.get('title'))}",
            ],
            "verify": f"Timeline contains {len(scenes)} scenes matching the slide deck.",
        },
        {
            "step": 3,
            "action": "generate_native_ai_voiceovers",
            "voice_preset": voice_preset,
            "language": meta.get("language", "ko"),
            "ui_steps": [
                "Open the right sidebar: click Voiceover (보이스오버) or Insert -> Generate a voiceover.",
                "Switch to the 'All scenes' (모든 씬) tab.",
                "Ensure 'Replace with speaker notes' (발표자 노트로 대체) is selected so each scene reads the exact cleaned Korean/target script.",
                f"Select consistent voiceover preset: {voice_preset}.",
                "Click Generate / Insert voiceovers for all scenes and wait until every scene timeline bar updates to match spoken duration (15-60s).",
            ],
            "verify": "Audio track shows voiceover clips under all narrated scenes and total runtime stays under 30:00.",
        },
    ]

    step_no = 4
    for sc_idx, sc in enumerate(scenes, start=1):
        vtype = str(sc.get("visual_type", "slide")).lower()
        sc_id = sc.get("id", f"S{sc_idx:02d}")
        sc_title = sc.get("title", f"Scene {sc_idx}")

        if vtype in {"ai_clip", "veo_i2v"}:
            motion_prompt = build_motion_prompt(sc, style_anchor)
            actions.append(
                {
                    "step": step_no,
                    "action": "animate_keyframe_image_to_video",
                    "scene_index": sc_idx,
                    "scene_id": sc_id,
                    "scene_title": sc_title,
                    "model": "Veo 3.1 / Gemini Omni (in-Vids Image-to-Video)",
                    "motion_prompt": motion_prompt,
                    "ui_steps": [
                        f"Select Scene {sc_idx} ({sc_title}) on the bottom Vids timeline.",
                        "Click the full-bleed keyframe image on the main canvas.",
                        "Click 'Generate video' (동영상 생성 / Veo / Omni) in the image toolbar or right sidebar.",
                        "Paste the exact `motion_prompt` below (select 8s-10s duration if duration slider is available).",
                        "Click Generate and WAIT 30-120 seconds until video preview appears (do not reload tab).",
                        "Click Replace / Insert so the static photo becomes a real animated video clip; mute clip audio if voiceover is playing underneath.",
                        "If voiceover duration > generated clip duration, loop or pair with a clean subtle kinetic text callout / stock B-roll cut for the second half of the scene.",
                    ],
                    "on_screen_text": sc.get("on_screen_text", []),
                }
            )
            step_no += 1
        elif vtype == "veo_t2v":
            full_p = sc.get("ai_prompt_resolved") or build_motion_prompt(sc, style_anchor)
            actions.append(
                {
                    "step": step_no,
                    "action": "generate_text_to_video_clip",
                    "scene_index": sc_idx,
                    "scene_id": sc_id,
                    "scene_title": sc_title,
                    "prompt": full_p,
                    "ui_steps": [
                        f"Select Scene {sc_idx} ({sc_title}) on the bottom timeline.",
                        "Open right sidebar -> 'Generate a video clip' (Veo / Gemini Omni).",
                        "Paste `prompt` and click Generate; wait 30-120s and insert full-bleed onto canvas (mute clip audio under narration).",
                    ],
                }
            )
            step_no += 1
        elif vtype in {"stock_video", "vids_stock"}:
            query = (sc.get("stock_query") or sc.get("visual_notes") or sc_title).strip()
            actions.append(
                {
                    "step": step_no,
                    "action": "insert_vids_stock_video",
                    "scene_index": sc_idx,
                    "scene_id": sc_id,
                    "scene_title": sc_title,
                    "stock_query": query,
                    "ui_steps": [
                        f"Select Scene {sc_idx} ({sc_title}) on the bottom timeline.",
                        "Open right sidebar -> Stock (스톡) -> Videos.",
                        f"Search English query: `{query}`",
                        "Pick a crisp bright HD lifestyle clip matching the warm morning palette, insert onto canvas, send behind any minimal text overlay, and trim/loop to match scene voiceover.",
                    ],
                }
            )
            step_no += 1
        elif vtype in {"avatar", "veo_avatar"}:
            actions.append(
                {
                    "step": step_no,
                    "action": "insert_veo_ai_avatar",
                    "scene_index": sc_idx,
                    "scene_id": sc_id,
                    "scene_title": sc_title,
                    "avatar_name": sc.get("avatar_name") or "Locked project presenter",
                    "script": sc.get("script_clean", ""),
                    "ui_steps": [
                        f"Select Scene {sc_idx} ({sc_title}) on the bottom timeline.",
                        "Remove the scene's voiceover-only audio clip so the Avatar voice doesn't double.",
                        "Open right sidebar -> AI Avatars (Veo 3.1) -> select consistent presenter avatar.",
                        "Paste `script`, click Generate, wait 45-120s, and place cleanly on canvas.",
                    ],
                }
            )
            step_no += 1
        else:
            # Slide / diagram / image scene — apply restrained native Vids motion & kinetic text timing
            actions.append(
                {
                    "step": step_no,
                    "action": "polish_editorial_slide_motion",
                    "scene_index": sc_idx,
                    "scene_id": sc_id,
                    "scene_title": sc_title,
                    "ui_steps": [
                        f"Select Scene {sc_idx} ({sc_title}) on the bottom timeline.",
                        "Apply subtle entrance animation (Fade / Rise) to the title and bullet object so key points reveal cleanly with speech.",
                        "Keep visual styling consistent with neighboring scenes; do not over-animate individual icons.",
                    ],
                }
            )
            step_no += 1

    actions.extend(
        [
            {
                "step": step_no,
                "action": "add_studio_bgm_and_ducking",
                "bgm_query": bgm_query,
                "volume_pct": bgm_volume_pct,
                "ui_steps": [
                    "Open right sidebar -> Stock (스톡) -> Music (음악).",
                    f"Search: `{bgm_query}` and preview a warm, unobtrusive instrumental track.",
                    "Insert onto the background music audio track spanning the full project (use 1-2 continuous tracks to save audio objects).",
                    f"Open track volume settings -> lower BGM volume to {bgm_volume_pct}% (well below narration) and add 1.5s fade-in / 2.0s fade-out.",
                ],
            },
            {
                "step": step_no + 1,
                "action": "apply_transitions_and_captions",
                "transition": "Dissolve",
                "ui_steps": [
                    "Click the transition icon between scenes -> choose 'Dissolve' (0.5s) and click 'Apply to all scenes'.",
                    "Enable Auto-captions (자동 자막) after all voiceovers are final; review spelling of key Korean terms and proper nouns.",
                    "Verify total project timeline is strictly <= 29:30 and plays smoothly across chapter cuts.",
                ],
            },
            {
                "step": step_no + 2,
                "action": "export_mp4",
                "export_filename": export_filename,
                "ui_steps": [
                    "Click the Share (공유) dropdown arrow at top-right -> Download / Export as MP4 (MP4로 내보내기).",
                    f"Wait for rendering & download to complete, then rename/move the file to `./exports/{export_filename}`.",
                ],
            },
        ]
    )

    return {
        "schema_version": "vids-computer-use-v1",
        "project_title": meta.get("title", ""),
        "part_number": part_num,
        "export_filename": export_filename,
        "slides_url": slides_url,
        "voiceover_preset": voice_preset,
        "bgm_query": bgm_query,
        "scene_count": len(scenes),
        "actions": actions,
    }


def render_markdown_prompt(runbook: Dict[str, Any]) -> str:
    lines = [
        f"# `/browser` Computer-Use Runbook — Part {runbook['part_number']:02d}",
        "",
        f"> **Use this prompt in Local Antigravity Desktop App or Local CLI/IDE + Signed-In Chrome via `/browser`.**",
        f"> *(Remote cloud sandboxes cannot sign into Google Accounts interactively; run this on your local Antigravity session where Chrome/Built-in Browser is signed into Google Workspace.)*",
        "",
        "## Copy-Paste `/browser` Super-Prompt",
        "",
        "```text",
        f"/browser Build a cinema-grade Google Vids video for \"{runbook['project_title']}\" (Part {runbook['part_number']:02d}) following every step in order without skipping quality upgrades:",
        "",
    ]

    for act in runbook["actions"]:
        lines.append(f"### Step {act['step']}: {act['action']}")
        if act.get("slides_url"):
            lines.append(f"- Slides URL: {act['slides_url']}")
        if act.get("motion_prompt"):
            lines.append(f"- Veo/Omni Image-to-Video Prompt: {act['motion_prompt']}")
        if act.get("prompt"):
            lines.append(f"- Veo/Omni Text-to-Video Prompt: {act['prompt']}")
        if act.get("stock_query"):
            lines.append(f"- Vids Stock Video Query: {act['stock_query']}")
        if act.get("bgm_query"):
            lines.append(f"- Vids Stock Music Query: {act['bgm_query']} (Volume: {act.get('volume_pct', 18)}%)")
        for ui in act.get("ui_steps", []):
            lines.append(f"  * {ui}")
        lines.append("")

    lines.extend(
        [
            f"Completion condition: Export finishes cleanly as `{runbook['export_filename']}` with native Google Vids AI voiceover, Veo/Omni animated hero clips, Vids studio music, transitions, and captions enabled.",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate deterministic Google Vids /browser Computer-Use runbooks (JSON + Markdown super-prompt)."
    )
    parser.add_argument(
        "--pack-dir",
        type=Path,
        default=Path("vids_production_pack"),
        help="Production pack directory containing normalized_storyboard.json.",
    )
    parser.add_argument(
        "--slides-url",
        action="append",
        default=[],
        help="Native Google Slides URL per part (repeat in part order, e.g. --slides-url https://docs.google.com/presentation/d/.../edit).",
    )
    parser.add_argument(
        "--bgm-volume-pct",
        type=int,
        default=18,
        help="Target Google Vids music track volume percentage (default 18).",
    )
    args = parser.parse_args()

    norm_path = args.pack_dir / "normalized_storyboard.json"
    if not norm_path.exists():
        print(f"Error: {norm_path} not found. Run scripts/plan_budget.py first.", file=sys.stderr)
        return 1

    data = json.loads(norm_path.read_text(encoding="utf-8"))
    meta = data.get("meta", {})
    parts = data.get("parts", [])
    if not parts:
        print("Error: No parts found in normalized_storyboard.json.", file=sys.stderr)
        return 1

    for idx, p in enumerate(parts):
        p_num = p["part_number"]
        s_url = args.slides_url[idx] if idx < len(args.slides_url) else ""
        runbook = build_runbook_for_part(meta, p, s_url, args.bgm_volume_pct)

        json_out = args.pack_dir / f"part_{p_num:02d}_browser_runbook.json"
        md_out = args.pack_dir / f"part_{p_num:02d}_browser_prompt.md"
        json_out.write_text(json.dumps(runbook, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        md_out.write_text(render_markdown_prompt(runbook), encoding="utf-8")
        print(
            f"Generated Computer-Use runbook for Part {p_num:02d}: "
            f"{json_out.name} & {md_out.name} ({len(runbook['actions'])} actions)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
