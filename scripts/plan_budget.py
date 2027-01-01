#!/usr/bin/env python3
"""
Google Vids Long-Video Budget Planner, TTS Linter & Auto-Optimizer (v2).

Capabilities:
- Schema validation & multilingual spoken duration estimation (Korean/CJK + Latin)
- TTS / AI Voiceover hazard linter (symbols, URLs, numbers/units, mixed-language ratio)
- Automatic scene optimizer (--auto-optimize):
  * Merges consecutive micro-scenes within a chapter to stay under the 50-audio-object cap
  * Splits oversized monologue scenes at sentence boundaries
- Auto-routes Mode A (Single Project) vs. Mode B (Multi-Part Split & Stitch)
- Generates:
  * budget_report.md (utilization gauges + lint report)
  * part_XX_vids_guide.md (copy-paste production runbook)
  * part_XX_gemini_doc.md (uploadable to Google Docs for Gemini '@Doc' storyboard creation)
  * parts_manifest.json + normalized_storyboard.json + estimated_chapters.txt
"""

import argparse
import copy
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

# Hard limits (Google Vids 2026/2027)
HARD_MAX_DURATION_SEC = 1800  # 30 minutes
HARD_MAX_VIDEO_OBJECTS = 50
HARD_MAX_AUDIO_OBJECTS = 50
HARD_MAX_AI_SLIDES = 45

# Safe per-part targets
DEFAULT_SAFE_DURATION_SEC = 1560  # 26 minutes
DEFAULT_SAFE_VIDEO_OBJECTS = 45
DEFAULT_SAFE_AUDIO_OBJECTS = 42
DEFAULT_SAFE_AI_SLIDES = 40

VIDEO_OBJECT_TYPES = {
    "stock_video",
    "vids_stock",
    "ai_clip",
    "veo_i2v",
    "veo_t2v",
    "avatar",
    "veo_avatar",
    "screen_rec",
    "hybrid",
}
ZERO_VIDEO_OBJECT_TYPES = {"image", "slide", "text_card", "diagram", "chart"}
VALID_VISUAL_TYPES = VIDEO_OBJECT_TYPES | ZERO_VIDEO_OBJECT_TYPES
SLIDE_TYPES = {"slide"}


def clean_script_for_vids(text: str) -> str:
    """Strip markdown formatting and normalize common symbols for Vids AI Voiceover."""
    if not text:
        return ""
    cleaned = text.strip()
    cleaned = re.sub(r"```[\s\S]*?```", "", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", cleaned)
    cleaned = re.sub(r"^\s{0,3}#{1,6}\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"(\*\*|__)(.*?)\1", r"\2", cleaned)
    cleaned = re.sub(r"(?<!\w)(\*|_)(.*?)\1(?!\w)", r"\2", cleaned)
    cleaned = re.sub(r"^\s*[-*+•]\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\s*->\s*|\s*→\s*", ", ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def lint_tts_script(raw_script: str, cleaned_script: str, language: str, scene_id: str) -> List[str]:
    """Detect TTS pronunciation hazards before pasting into Google Vids."""
    issues: List[str] = []
    if not cleaned_script:
        return issues

    if re.search(r"https?://\S+|www\.\S+", raw_script):
        issues.append(
            f"[{scene_id}] Contains raw URL in script; replace with spoken brand/domain phrase."
        )

    awkward_symbols = re.findall(r"[&/~=<>|]|(?:\d+x\b)", cleaned_script)
    if awkward_symbols:
        uniq = ", ".join(sorted(set(awkward_symbols))[:5])
        issues.append(
            f"[{scene_id}] Contains symbols/shorthand ({uniq}) that TTS may read awkwardly; spell out in spoken words."
        )

    # Check overly long unpunctuated sentences
    sentences = [s.strip() for s in re.split(r"[.!?。！？\n]+", cleaned_script) if s.strip()]
    for s in sentences:
        if language == "ko" and len(s) > 110:
            issues.append(
                f"[{scene_id}] Very long sentence ({len(s)} chars) without sentence break; add periods/commas for natural breathing."
            )
            break
        if language == "en" and len(s.split()) > 38:
            issues.append(
                f"[{scene_id}] Very long sentence ({len(s.split())} words); split for cleaner AI voiceover pacing."
            )
            break

    # Mixed-language majority warning (Google Vids picks majority language per scene)
    if language == "ko":
        hangul_count = len(re.findall(r"[\uAC00-\uD7A3]", cleaned_script))
        latin_count = len(re.findall(r"[A-Za-z]", cleaned_script))
        if hangul_count > 0 and latin_count > hangul_count * 1.1:
            issues.append(
                f"[{scene_id}] English letters outnumber Hangul ({latin_count} vs {hangul_count}); "
                "Vids AI Voiceover may switch language detection for this scene."
            )

    return issues


def estimate_spoken_seconds(script: str, pause_sec: float = 1.5) -> float:
    """Estimate spoken duration for Korean/CJK, English/Latin, or mixed scripts."""
    cleaned = clean_script_for_vids(script)
    if not cleaned:
        return max(pause_sec, 3.0)

    cjk_chars = re.findall(r"[\uAC00-\uD7A3\u3040-\u30FF\u4E00-\u9FFF]", cleaned)
    latin_words = re.findall(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", cleaned)

    cjk_sec = len(cjk_chars) / (280.0 / 60.0)
    latin_sec = len(latin_words) / (145.0 / 60.0)
    sentence_breaks = len(re.findall(r"[.!?。！？\n]+", cleaned))
    punct_sec = sentence_breaks * 0.25

    total = cjk_sec + latin_sec + punct_sec + pause_sec
    return round(max(total, 3.0), 1)


def format_mmss(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def split_text_by_sentences(text: str, chunks: int) -> List[str]:
    """Split a long script into `chunks` roughly balanced parts at sentence boundaries."""
    if chunks <= 1 or not text.strip():
        return [text.strip()]
    parts = re.split(r"(?<=[.!?。！？])\s+|\n+", text.strip())
    parts = [p.strip() for p in parts if p.strip()]
    if len(parts) <= 1:
        return [text.strip()]

    total_len = sum(len(p) for p in parts)
    target = total_len / chunks
    grouped: List[str] = []
    buf: List[str] = []
    buf_len = 0

    for p in parts:
        if buf and buf_len + len(p) > target * 1.15 and len(grouped) < chunks - 1:
            grouped.append(" ".join(buf))
            buf = [p]
            buf_len = len(p)
        else:
            buf.append(p)
            buf_len += len(p)
    if buf:
        grouped.append(" ".join(buf))
    return grouped


def validate_raw_schema(raw: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(raw, dict):
        return ["Root of storyboard JSON must be a JSON object."]
    chapters = raw.get("chapters")
    scenes = raw.get("scenes")
    if chapters is None and scenes is None:
        errors.append("Storyboard JSON must include either 'chapters' (recommended) or 'scenes'.")
    if chapters is not None:
        if not isinstance(chapters, list) or not chapters:
            errors.append("'chapters' must be a non-empty list.")
        else:
            for idx, ch in enumerate(chapters, start=1):
                if not isinstance(ch, dict):
                    errors.append(f"Chapter #{idx} must be an object.")
                elif not isinstance(ch.get("scenes"), list) or not ch.get("scenes"):
                    errors.append(f"Chapter #{idx} ('{ch.get('title', '')}') must have a non-empty 'scenes' list.")
    return errors


def auto_optimize_raw_storyboard(
    raw: Dict[str, Any],
    min_scene_sec: float = 22.0,
    max_narration_scene_sec: float = 95.0,
) -> Tuple[Dict[str, Any], List[str]]:
    """
    Auto-optimize scene granularity:
    1. Split oversized narrated non-recording scenes (> max_narration_scene_sec) at sentence boundaries.
    2. Merge consecutive micro-scenes (< min_scene_sec) within the same chapter when compatible
       so on-canvas visual beats share a single voiceover audio object.
    """
    opt = copy.deepcopy(raw)
    actions: List[str] = []
    chapters = opt.get("chapters")
    if not chapters:
        chapters = [{"title": "Main", "scenes": opt.get("scenes", [])}]
        opt["chapters"] = chapters
        opt.pop("scenes", None)

    for ch in chapters:
        new_scenes: List[Dict[str, Any]] = []
        # Pass 1: Split oversized narration scenes (excluding screen_rec)
        for sc in ch.get("scenes", []):
            vtype = str(sc.get("visual_type", "image")).lower()
            script = clean_script_for_vids(sc.get("script", "") or "")
            dur = float(sc["duration_sec"]) if sc.get("duration_sec") is not None else estimate_spoken_seconds(script)
            if vtype != "screen_rec" and script and dur > max_narration_scene_sec:
                n_chunks = max(2, int(round(dur / 55.0)))
                text_chunks = split_text_by_sentences(script, n_chunks)
                if len(text_chunks) > 1:
                    actions.append(
                        f"Split oversized scene '{sc.get('title', 'Untitled')}' ({format_mmss(dur)}) into {len(text_chunks)} balanced scenes."
                    )
                    for idx, chunk in enumerate(text_chunks, start=1):
                        sub = copy.deepcopy(sc)
                        base_id = sc.get("id") or "S"
                        sub["id"] = f"{base_id}_{idx}"
                        sub["title"] = f"{sc.get('title', 'Scene')} ({idx}/{len(text_chunks)})"
                        sub["script"] = chunk
                        sub.pop("duration_sec", None)
                        if idx > 1 and vtype == "ai_clip":
                            sub["visual_type"] = "image"
                            sub["ai_prompt"] = ""
                        new_scenes.append(sub)
                    continue
            new_scenes.append(sc)

        # Pass 2: Merge consecutive micro-scenes (< min_scene_sec) unless screen_rec/avatar
        merged_scenes: List[Dict[str, Any]] = []
        for sc in new_scenes:
            if not merged_scenes:
                merged_scenes.append(sc)
                continue
            prev = merged_scenes[-1]
            pv = str(prev.get("visual_type", "image")).lower()
            cv = str(sc.get("visual_type", "image")).lower()
            p_dur = (
                float(prev["duration_sec"])
                if prev.get("duration_sec") is not None
                else estimate_spoken_seconds(prev.get("script", "") or "")
            )
            c_dur = (
                float(sc["duration_sec"])
                if sc.get("duration_sec") is not None
                else estimate_spoken_seconds(sc.get("script", "") or "")
            )

            can_merge = (
                pv not in {"screen_rec", "avatar"}
                and cv not in {"screen_rec", "avatar"}
                and p_dur < min_scene_sec
                and (p_dur + c_dur) <= 65.0
            )
            if can_merge:
                actions.append(
                    f"Merged micro-scenes '{prev.get('title', '')}' ({p_dur:.0f}s) + '{sc.get('title', '')}' ({c_dur:.0f}s) "
                    "into one multi-beat scene (saves 1 audio object)."
                )
                prev["title"] = f"{prev.get('title', 'Beat 1')} + {sc.get('title', 'Beat 2')}"
                prev["script"] = "\n\n".join(
                    x for x in [clean_script_for_vids(prev.get("script", "")), clean_script_for_vids(sc.get("script", ""))] if x
                )
                notes = [x for x in [prev.get("visual_notes", ""), sc.get("visual_notes", "")] if x]
                if notes:
                    prev["visual_notes"] = f"[Beat 1] {notes[0]}" + (f" | [Beat 2 @ ~{p_dur:.0f}s] {notes[1]}" if len(notes) > 1 else "")
                prev_ost = prev.get("on_screen_text") or []
                curr_ost = sc.get("on_screen_text") or []
                if isinstance(prev_ost, str):
                    prev_ost = [prev_ost]
                if isinstance(curr_ost, str):
                    curr_ost = [curr_ost]
                if prev_ost or curr_ost:
                    prev["on_screen_text"] = list(prev_ost) + list(curr_ost)
                if not prev.get("ai_prompt") and sc.get("ai_prompt"):
                    prev["ai_prompt"] = sc["ai_prompt"]
                prev_vid = 1 if pv in VIDEO_OBJECT_TYPES else 0
                curr_vid = 1 if cv in VIDEO_OBJECT_TYPES else 0
                prev["video_objects"] = int(prev.get("video_objects", prev_vid)) + int(sc.get("video_objects", curr_vid))
                if pv == "ai_clip" or cv == "ai_clip":
                    prev["visual_type"] = "ai_clip"
                if prev.get("duration_sec") is not None and sc.get("duration_sec") is not None:
                    prev["duration_sec"] = round(p_dur + c_dur, 1)
                else:
                    prev.pop("duration_sec", None)
            else:
                merged_scenes.append(sc)

        ch["scenes"] = merged_scenes

    return opt, actions


def normalize_storyboard(raw: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Normalize storyboard JSON into metadata + list of chapters with analyzed scenes."""
    meta = {
        "title": raw.get("title", "Untitled Google Vids Project"),
        "language": raw.get("language", "ko"),
        "style": raw.get("style", "storytelling"),
        "aspect_ratio": raw.get("aspect_ratio", "16:9"),
        "voiceover_preset": raw.get("voiceover_preset", "Narrator"),
        "style_anchor": raw.get("style_anchor", ""),
        "bgm_tracks_per_part": int(raw.get("bgm_tracks_per_part", 2)),
        "bgm_query": raw.get("bgm_query", "warm uplifting acoustic piano ambient"),
        "uses_ai_slides": bool(raw.get("uses_ai_slides", raw.get("style") == "slides")),
    }

    raw_chapters = raw.get("chapters")
    if not raw_chapters:
        raw_chapters = [{"title": "Main", "scenes": raw.get("scenes", [])}]

    chapters: List[Dict[str, Any]] = []
    scene_counter = 0

    for c_idx, ch in enumerate(raw_chapters, start=1):
        ch_title = ch.get("title", f"Chapter {c_idx}")
        analyzed_scenes = []
        for sc in ch.get("scenes", []):
            scene_counter += 1
            sc_id = f"S{scene_counter:02d}" if not sc.get("id") else str(sc["id"])
            vtype = str(sc.get("visual_type", "image")).lower()
            raw_script = sc.get("script", "") or ""
            cleaned_script = clean_script_for_vids(raw_script)
            pause_sec = float(sc.get("pause_sec", 1.5))

            est_spoken = estimate_spoken_seconds(cleaned_script, pause_sec=pause_sec)
            explicit_dur = sc.get("duration_sec")
            duration_sec = float(explicit_dur) if explicit_dur is not None else est_spoken

            vid_objs = (
                int(sc["video_objects"])
                if sc.get("video_objects") is not None
                else (1 if vtype in VIDEO_OBJECT_TYPES else 0)
            )

            sfx_count = int(sc.get("sfx_count", 0))
            if sc.get("audio_objects") is not None:
                aud_objs = int(sc["audio_objects"])
            else:
                has_voice = bool(cleaned_script) or vtype in {"avatar", "veo_avatar", "screen_rec"}
                if sc.get("audio_source") == "none":
                    has_voice = False
                aud_objs = (1 if has_voice else 0) + sfx_count

            slide_count = int(sc.get("slide_count", 1 if vtype in SLIDE_TYPES else 0))
            ai_clips = int(
                sc.get("ai_clips", 1 if vtype in {"ai_clip", "veo_i2v", "veo_t2v"} else 0)
            )

            warnings: List[str] = []
            if vtype not in VALID_VISUAL_TYPES:
                warnings.append(
                    f"[{sc_id}] Unknown visual_type '{vtype}'. Supported: {', '.join(sorted(VALID_VISUAL_TYPES))}."
                )

            if explicit_dur is not None and cleaned_script:
                ratio = est_spoken / max(duration_sec, 1.0)
                if ratio > 1.30:
                    warnings.append(
                        f"[{sc_id}] ({sc.get('title', '')}): script estimates ~{est_spoken:.0f}s "
                        f"but target duration is {duration_sec:.0f}s (likely speech overflow)."
                    )
                elif ratio < 0.55 and vtype not in {"screen_rec", "stock_video", "vids_stock"}:
                    warnings.append(
                        f"[{sc_id}] ({sc.get('title', '')}): script estimates ~{est_spoken:.0f}s "
                        f"vs target duration {duration_sec:.0f}s (long silent visual gap)."
                    )

            if vtype == "screen_rec" and duration_sec > HARD_MAX_DURATION_SEC:
                warnings.append(
                    f"CRITICAL: [{sc_id}] screen recording ({format_mmss(duration_sec)}) "
                    "exceeds Vids 30-min Recording Studio limit. Split into shorter takes."
                )

            lint_notes = lint_tts_script(raw_script, cleaned_script, meta["language"], sc_id)

            analyzed_scenes.append(
                {
                    "id": sc_id,
                    "chapter_title": ch_title,
                    "title": sc.get("title", f"Scene {scene_counter}"),
                    "visual_type": vtype,
                    "duration_sec": duration_sec,
                    "estimated_spoken_sec": est_spoken,
                    "video_objects": vid_objs,
                    "audio_objects": aud_objs,
                    "slide_count": slide_count,
                    "ai_clips": ai_clips,
                    "script_clean": cleaned_script,
                    "on_screen_text": sc.get("on_screen_text", []),
                    "visual_notes": sc.get("visual_notes", ""),
                    "ai_prompt": sc.get("ai_prompt", ""),
                    "motion_prompt": sc.get("motion_prompt", ""),
                    "stock_query": sc.get("stock_query", ""),
                    "avatar_name": sc.get("avatar_name", ""),
                    "transition": sc.get("transition", "Dissolve"),
                    "slide_ref": sc.get("slide_ref", ""),
                    "teleprompter_notes": sc.get("teleprompter_notes", ""),
                    "warnings": warnings,
                    "tts_lint": lint_notes,
                }
            )
        chapters.append({"title": ch_title, "scenes": analyzed_scenes})

    return meta, chapters


def summarize_scenes(scenes: List[Dict[str, Any]], bgm_per_part: int) -> Dict[str, Any]:
    return {
        "duration_sec": round(sum(s["duration_sec"] for s in scenes), 1),
        "video_objects": sum(s["video_objects"] for s in scenes),
        "audio_objects": sum(s["audio_objects"] for s in scenes) + bgm_per_part,
        "slide_count": sum(s["slide_count"] for s in scenes),
        "ai_clips": sum(s["ai_clips"] for s in scenes),
        "scene_count": len(scenes),
    }


def fits_caps(stats: Dict[str, Any], caps: Dict[str, int], uses_ai_slides: bool) -> bool:
    if stats["duration_sec"] > caps["duration_sec"]:
        return False
    if stats["video_objects"] > caps["video_objects"]:
        return False
    if stats["audio_objects"] > caps["audio_objects"]:
        return False
    if uses_ai_slides and stats["slide_count"] > caps["ai_slides"]:
        return False
    return True


def partition_into_parts(
    meta: Dict[str, Any],
    chapters: List[Dict[str, Any]],
    caps: Dict[str, int],
) -> Tuple[str, List[Dict[str, Any]], List[str]]:
    bgm = meta["bgm_tracks_per_part"]
    uses_ai_slides = meta["uses_ai_slides"]
    all_scenes = [s for ch in chapters for s in ch["scenes"]]
    total_stats = summarize_scenes(all_scenes, bgm)
    global_warnings: List[str] = []

    # Actionable tip when duration fits Single Project, but micro-scenes blew the audio cap
    if (
        total_stats["duration_sec"] <= caps["duration_sec"]
        and total_stats["video_objects"] <= caps["video_objects"]
        and total_stats["audio_objects"] > caps["audio_objects"]
    ):
        global_warnings.append(
            f"Total duration ({format_mmss(total_stats['duration_sec'])}) fits in one Vids project, "
            f"but audio objects ({total_stats['audio_objects']}) exceed the safe cap ({caps['audio_objects']}). "
            "Tip: Re-run with --auto-optimize to merge short scenes onto shared timeline beats if you prefer a Single Project."
        )

    if fits_caps(total_stats, caps, uses_ai_slides):
        part = {
            "part_number": 1,
            "filename": "part_01.mp4",
            "title": meta["title"],
            "chapters": [ch["title"] for ch in chapters],
            "scenes": all_scenes,
            "stats": total_stats,
        }
        return "SINGLE", [part], global_warnings

    parts_scenes: List[List[Dict[str, Any]]] = []
    current: List[Dict[str, Any]] = []

    for ch in chapters:
        ch_scenes = ch["scenes"]
        if not ch_scenes:
            continue
        candidate = current + ch_scenes
        if fits_caps(summarize_scenes(candidate, bgm), caps, uses_ai_slides):
            current = candidate
            continue

        if current and fits_caps(summarize_scenes(ch_scenes, bgm), caps, uses_ai_slides):
            parts_scenes.append(current)
            current = list(ch_scenes)
            continue

        global_warnings.append(
            f"Chapter '{ch['title']}' exceeds single-part caps and was split across multiple parts."
        )
        if current:
            parts_scenes.append(current)
            current = []

        for sc in ch_scenes:
            single_stats = summarize_scenes([sc], bgm)
            if not fits_caps(single_stats, caps, uses_ai_slides):
                global_warnings.append(
                    f"CRITICAL: Scene {sc['id']} ('{sc['title']}') alone exceeds per-part limits "
                    f"({format_mmss(single_stats['duration_sec'])}, {single_stats['video_objects']} vid, "
                    f"{single_stats['audio_objects']} aud). Split this scene before building in Vids."
                )
            if current and not fits_caps(summarize_scenes(current + [sc], bgm), caps, uses_ai_slides):
                parts_scenes.append(current)
                current = [sc]
            else:
                current.append(sc)

    if current:
        parts_scenes.append(current)

    parts: List[Dict[str, Any]] = []
    for idx, sc_list in enumerate(parts_scenes, start=1):
        ch_names: List[str] = []
        for s in sc_list:
            if s["chapter_title"] not in ch_names:
                ch_names.append(s["chapter_title"])
        parts.append(
            {
                "part_number": idx,
                "filename": f"part_{idx:02d}.mp4",
                "title": f"{meta['title']} - Part {idx:02d}",
                "chapters": ch_names,
                "scenes": sc_list,
                "stats": summarize_scenes(sc_list, bgm),
            }
        )

    return "MULTI_PART", parts, global_warnings


def write_gemini_doc_outline(meta: Dict[str, Any], part: Dict[str, Any], out_path: Path) -> None:
    """
    Write a clean structured document optimized for uploading to Google Docs
    and referencing via '@Doc' in Google Vids ('Help me create a video').
    """
    lines = [
        f"# {part['title']}",
        "",
        f"Target Audience & Format: {meta['style']} video ({meta['aspect_ratio']}), narrated in {meta['language']} ({meta['voiceover_preset']} tone).",
        "",
    ]
    curr_ch = None
    for idx, sc in enumerate(part["scenes"], start=1):
        if sc["chapter_title"] != curr_ch:
            curr_ch = sc["chapter_title"]
            lines.extend([f"## {curr_ch}", ""])
        lines.append(f"### Scene {idx}: {sc['title']}")
        if sc["on_screen_text"]:
            bullets = (
                sc["on_screen_text"]
                if isinstance(sc["on_screen_text"], list)
                else [str(sc["on_screen_text"])]
            )
            lines.append("Key On-Screen Text:")
            for b in bullets:
                lines.append(f"- {b}")
        if sc["visual_notes"]:
            lines.append(f"Visual Suggestion: {sc['visual_notes']}")
        if sc["script_clean"]:
            lines.extend(["", "Narration Script:", sc["script_clean"]])
        lines.append("")
    out_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")


def write_production_pack(
    meta: Dict[str, Any],
    mode: str,
    parts: List[Dict[str, Any]],
    optimization_actions: List[str],
    global_warnings: List[str],
    out_dir: Path,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)

    all_warnings = list(global_warnings)
    all_tts_lint: List[str] = []
    for p in parts:
        for sc in p["scenes"]:
            all_warnings.extend(sc["warnings"])
            all_tts_lint.extend(sc["tts_lint"])

    total_dur = sum(p["stats"]["duration_sec"] for p in parts)
    total_scenes = sum(p["stats"]["scene_count"] for p in parts)
    total_ai_clips = sum(p["stats"]["ai_clips"] for p in parts)
    total_vid_objs = sum(p["stats"]["video_objects"] for p in parts)
    zero_vid_scenes = sum(1 for p in parts for s in p["scenes"] if s["video_objects"] == 0)
    zero_vid_ratio = int(round((zero_vid_scenes / max(total_scenes, 1)) * 100))

    report_lines = [
        f"# Google Vids Production Budget Report: {meta['title']}",
        "",
        f"- **Architecture Mode**: `{'Mode A — Single Vids Project' if mode == 'SINGLE' else f'Mode B — Multi-Part Split & Stitch ({len(parts)} parts)'}`",
        f"- **Style**: `{meta['style']}` | **Language**: `{meta['language']}` | **Aspect Ratio**: `{meta['aspect_ratio']}`",
        f"- **Locked Voiceover Preset**: `{meta['voiceover_preset']}` | **BGM Tracks/Part**: `{meta['bgm_tracks_per_part']}`",
        f"- **Total Estimated Runtime**: **{format_mmss(total_dur)}** ({total_dur:.0f} s across {total_scenes} scenes)",
        f"- **Visual Mix**: `{zero_vid_scenes}/{total_scenes}` zero-video-object scenes ({zero_vid_ratio}% canvas/slides/stills) | `{total_vid_objs}` total video objects | `{total_ai_clips}` AI clips",
        "",
        "## Per-Part Limit Utilization",
        "",
        "| Part | Export File | Chapters | Est. Duration (Cap 30:00) | Video Obj (Cap 50) | Audio Obj (Cap 50) | Slides (AI Cap 45) | AI Clips |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
    ]

    for p in parts:
        st = p["stats"]
        dur_pct = int(round((st["duration_sec"] / HARD_MAX_DURATION_SEC) * 100))
        vid_pct = int(round((st["video_objects"] / HARD_MAX_VIDEO_OBJECTS) * 100))
        aud_pct = int(round((st["audio_objects"] / HARD_MAX_AUDIO_OBJECTS) * 100))
        ch_str = ", ".join(p["chapters"])
        report_lines.append(
            f"| Part {p['part_number']:02d} | `{p['filename']}` | {ch_str} | "
            f"{format_mmss(st['duration_sec'])} ({dur_pct}%) | "
            f"{st['video_objects']}/50 ({vid_pct}%) | "
            f"{st['audio_objects']}/50 ({aud_pct}%) | "
            f"{st['slide_count']}/45 | {st['ai_clips']} |"
        )

    if optimization_actions:
        report_lines.extend(["", "## Auto-Optimization Applied (`--auto-optimize`)", ""])
        for act in optimization_actions:
            report_lines.append(f"- ✨ {act}")

    report_lines.append("")
    if all_warnings:
        report_lines.extend(["## Budget & Timing Warnings", ""])
        for w in all_warnings:
            report_lines.append(f"- ⚠️ {w}")
    else:
        report_lines.extend(
            [
                "## Validation Status",
                "",
                "- ✅ All parts are safely within Google Vids duration, object, and slide limits.",
            ]
        )

    if all_tts_lint:
        report_lines.extend(["", "## AI Voiceover / TTS Pronunciation Lint", ""])
        for item in all_tts_lint:
            report_lines.append(f"- 🎙️ {item}")

    report_lines.extend(
        [
            "",
            "## Fast-Track Production Accelerators",
            "",
            "1. **3-Click Google Slides Import (`.pptx` with pre-filled Speaker Notes)**:",
            "   ```bash",
            f"   python3 scripts/build_slides_pptx.py --pack-dir {out_dir}",
            "   ```",
            "2. **Interactive Visual Storyboard & Copy-Paste Control Room (`.html`)**:",
            "   ```bash",
            f"   python3 scripts/render_storyboard_html.py --pack-dir {out_dir}",
            "   ```",
        ]
    )

    if mode == "MULTI_PART":
        report_lines.extend(
            [
                "3. **Multi-Part MP4 Stitching & Loudness Normalization**:",
                "   ```bash",
                "   python3 scripts/stitch_vids_parts.py \\",
                f"     --manifest {out_dir / 'parts_manifest.json'} \\",
                "     --input-dir ./exports \\",
                "     --output ./master_final.mp4 \\",
                "     --mode normalize --merge-srt --embed-subs",
                "   ```",
            ]
        )

    (out_dir / "budget_report.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    chapter_timestamps: List[Tuple[float, str]] = []
    seen_chapters = set()
    running_sec = 0.0
    manifest_parts = []
    style_anchor = meta.get("style_anchor", "").strip()

    for p in parts:
        part_start = running_sec
        write_gemini_doc_outline(
            meta, p, out_dir / f"part_{p['part_number']:02d}_gemini_doc.md"
        )

        guide_lines = [
            f"# Google Vids Production Guide — Part {p['part_number']:02d}",
            "",
            f"- **Project Name in Vids**: `{p['title']}`",
            f"- **Export Filename**: `{p['filename']}`",
            f"- **Estimated Length**: `{format_mmss(p['stats']['duration_sec'])}` "
            f"(Video Objects: `{p['stats']['video_objects']}/50`, Audio Objects: `{p['stats']['audio_objects']}/50`)",
            f"- **Continuity Lock**: Aspect `{meta['aspect_ratio']}` | Voiceover `{meta['voiceover_preset']}` | "
            f"BGM `{meta['bgm_tracks_per_part']}` track(s) at consistent low ducking level",
        ]
        if style_anchor:
            guide_lines.append(f"- **Visual Style Anchor**: {style_anchor}")
        guide_lines.extend(
            [
                "",
                "### Pre-Export Continuity Checklist",
                "- [ ] Created from the same master Vids template as other parts (or imported via `part_XX_slides.pptx`)",
                "- [ ] Same AI Voiceover preset & language across all scenes",
                "- [ ] 0.5–1.0 s breathing room at part boundary (no mid-sentence cut)",
                f"- [ ] Exported as MP4 named `{p['filename']}`",
                "",
                "---",
                "",
            ]
        )

        part_chapter_entries = []
        part_local_sec = 0.0

        for sc in p["scenes"]:
            ch_title = sc["chapter_title"]
            if ch_title not in seen_chapters:
                seen_chapters.add(ch_title)
                chapter_timestamps.append((running_sec, ch_title))
                part_chapter_entries.append(
                    {"title": ch_title, "offset_in_part_sec": round(part_local_sec, 1)}
                )

            guide_lines.append(
                f"## [{sc['id']}] {sc['title']} (`{sc['visual_type']}`, ~{format_mmss(sc['duration_sec'])})"
            )
            guide_lines.append(f"- **Chapter**: {ch_title}")
            if sc["slide_ref"]:
                guide_lines.append(f"- **Slide Ref**: {sc['slide_ref']}")
            if sc["on_screen_text"]:
                bullets = (
                    sc["on_screen_text"]
                    if isinstance(sc["on_screen_text"], list)
                    else [str(sc["on_screen_text"])]
                )
                guide_lines.append(f"- **On-Screen Text**: {' / '.join(bullets)}")
            if sc["visual_notes"]:
                guide_lines.append(f"- **Visual Direction**: {sc['visual_notes']}")
            if sc["teleprompter_notes"]:
                guide_lines.append(f"- **Recording Studio / Teleprompter Cue**: {sc['teleprompter_notes']}")
            for lint in sc["tts_lint"]:
                guide_lines.append(f"- **TTS Check**: {lint}")

            if sc["ai_prompt"]:
                full_prompt = sc["ai_prompt"].strip()
                if style_anchor and style_anchor not in full_prompt:
                    full_prompt = f"{full_prompt}. {style_anchor}"
                sc["ai_prompt_resolved"] = full_prompt
                guide_lines.extend(
                    [
                        "",
                        "**AI Video Clip Prompt (Veo 3.1 / Gemini Omni):**",
                        "```text",
                        full_prompt,
                        "```",
                    ]
                )
            else:
                sc["ai_prompt_resolved"] = ""

            if sc["script_clean"]:
                guide_lines.extend(
                    [
                        "",
                        "**Narration Script (Copy-Paste into Vids Voiceover / Speaker Notes):**",
                        "```text",
                        sc["script_clean"],
                        "```",
                    ]
                )
            guide_lines.append("")

            running_sec += sc["duration_sec"]
            part_local_sec += sc["duration_sec"]

        (out_dir / f"part_{p['part_number']:02d}_vids_guide.md").write_text(
            "\n".join(guide_lines), encoding="utf-8"
        )

        manifest_parts.append(
            {
                "part_number": p["part_number"],
                "filename": p["filename"],
                "slides_pptx": f"part_{p['part_number']:02d}_slides.pptx",
                "gemini_doc": f"part_{p['part_number']:02d}_gemini_doc.md",
                "title": p["title"],
                "estimated_duration_sec": p["stats"]["duration_sec"],
                "estimated_start_sec": round(part_start, 1),
                "stats": p["stats"],
                "chapters": part_chapter_entries,
            }
        )

    ch_lines = [f"{format_mmss(ts)} {title}" for ts, title in chapter_timestamps]
    (out_dir / "estimated_chapters.txt").write_text("\n".join(ch_lines) + "\n", encoding="utf-8")

    manifest = {
        "project_title": meta["title"],
        "mode": mode,
        "language": meta["language"],
        "style": meta["style"],
        "aspect_ratio": meta["aspect_ratio"],
        "voiceover_preset": meta["voiceover_preset"],
        "style_anchor": style_anchor,
        "bgm_tracks_per_part": meta["bgm_tracks_per_part"],
        "estimated_total_sec": round(total_dur, 1),
        "warnings_count": len(all_warnings),
        "tts_lint_count": len(all_tts_lint),
        "parts": manifest_parts,
    }
    (out_dir / "parts_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    normalized_pack = {
        "meta": meta,
        "mode": mode,
        "optimization_actions": optimization_actions,
        "warnings": all_warnings,
        "tts_lint": all_tts_lint,
        "parts": parts,
    }
    (out_dir / "normalized_storyboard.json").write_text(
        json.dumps(normalized_pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def write_template(path: Path) -> None:
    template = {
        "title": "AI 에이전트 완벽 입문 가이드 (예시)",
        "language": "ko",
        "style": "storytelling",
        "aspect_ratio": "16:9",
        "voiceover_preset": "Narrator",
        "bgm_tracks_per_part": 2,
        "uses_ai_slides": False,
        "style_anchor": (
            "Clean modern editorial documentary style, warm soft daylight, 35mm lens, "
            "slate blue and warm ivory palette, smooth stabilized camera, no text overlays, "
            "subtle ambient room tone, no spoken dialogue"
        ),
        "chapters": [
            {
                "title": "인트로: 왜 지금 AI 에이전트인가",
                "scenes": [
                    {
                        "id": "S01",
                        "title": "오프닝 훅",
                        "visual_type": "ai_clip",
                        "on_screen_text": [
                            "질문형 AI에서 실행형 에이전트로",
                            "실무 핵심 설계 패턴 완전 정복",
                        ],
                        "script": (
                            "단순히 질문에 답하던 AI 시대는 끝났습니다. "
                            "이제는 스스로 계획을 세우고 도구를 실행하는 AI 에이전트가 실제 업무를 대신 처리합니다. "
                            "오늘 영상에서는 실무에서 바로 쓸 수 있는 핵심 원리와 설계 패턴을 차근차근 정리해 드리겠습니다."
                        ),
                        "visual_notes": "6초 AI 클립 후 타이틀 오버레이 등장",
                        "ai_prompt": "Slow dolly-in on a minimalist modern workspace desk at sunrise with soft light rays across a notebook and laptop",
                    },
                    {
                        "id": "S02",
                        "title": "오늘의 로드맵",
                        "visual_type": "slide",
                        "slide_ref": "Slide 02",
                        "on_screen_text": [
                            "1. 에이전트의 기본 구조",
                            "2. 도구 호출과 메모리 설계",
                            "3. 실전 워크플로우 라이브 데모",
                        ],
                        "script": (
                            "영상은 크게 세 파트로 나뉩니다. "
                            "첫째, 에이전트의 기본 구조. 둘째, 도구 호출과 메모리 설계. "
                            "셋째, 직접 화면으로 확인하는 실전 워크플로우 구축입니다."
                        ),
                        "visual_notes": "3단계 로드맵 카드 순차 등장 애니메이션",
                    },
                ],
            },
            {
                "title": "실전 데모: 워크플로우 구축하기",
                "scenes": [
                    {
                        "id": "S03",
                        "title": "화면 녹화 데모",
                        "visual_type": "screen_rec",
                        "duration_sec": 180,
                        "on_screen_text": ["라이브 데모: 프로젝트 생성 및 도구 연결"],
                        "script": (
                            "지금 보시는 화면에서 새 프로젝트를 생성하고, 필요한 도구를 연결하는 과정을 처음부터 보여드리겠습니다."
                        ),
                        "teleprompter_notes": "Vids Recording Studio 열기 전 대본 패널에 붙여넣고 텔레프롬프터 켜기",
                    }
                ],
            },
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate, lint, auto-optimize, and split a Google Vids long-form storyboard."
    )
    parser.add_argument("--init-template", type=Path, help="Write a starter storyboard JSON template and exit.")
    parser.add_argument("--plan", type=Path, help="Path to storyboard JSON file.")
    parser.add_argument("--out", type=Path, default=Path("vids_production_pack"), help="Output directory.")
    parser.add_argument(
        "--auto-optimize",
        action="store_true",
        help="Auto-merge micro-scenes (<22s) to save audio objects and split oversized narration scenes (>95s).",
    )
    parser.add_argument("--max-duration-sec", type=int, default=DEFAULT_SAFE_DURATION_SEC)
    parser.add_argument("--max-video-objects", type=int, default=DEFAULT_SAFE_VIDEO_OBJECTS)
    parser.add_argument("--max-audio-objects", type=int, default=DEFAULT_SAFE_AUDIO_OBJECTS)
    parser.add_argument("--max-ai-slides", type=int, default=DEFAULT_SAFE_AI_SLIDES)
    args = parser.parse_args()

    if args.init_template:
        write_template(args.init_template)
        print(f"Wrote starter storyboard template to: {args.init_template}")
        return 0

    if not args.plan:
        parser.error("Provide --plan <storyboard.json> or --init-template <file.json>.")

    if not args.plan.exists():
        print(f"Error: storyboard file not found: {args.plan}", file=sys.stderr)
        return 1

    try:
        raw = json.loads(args.plan.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"Error: Invalid JSON in {args.plan}: {exc}", file=sys.stderr)
        return 1

    schema_errors = validate_raw_schema(raw)
    if schema_errors:
        for err in schema_errors:
            print(f"Schema Error: {err}", file=sys.stderr)
        return 1

    optimization_actions: List[str] = []
    if args.auto_optimize:
        raw, optimization_actions = auto_optimize_raw_storyboard(raw)

    meta, chapters = normalize_storyboard(raw)
    caps = {
        "duration_sec": min(args.max_duration_sec, HARD_MAX_DURATION_SEC),
        "video_objects": min(args.max_video_objects, HARD_MAX_VIDEO_OBJECTS),
        "audio_objects": min(args.max_audio_objects, HARD_MAX_AUDIO_OBJECTS),
        "ai_slides": min(args.max_ai_slides, HARD_MAX_AI_SLIDES),
    }

    mode, parts, global_warnings = partition_into_parts(meta, chapters, caps)
    manifest = write_production_pack(
        meta, mode, parts, optimization_actions, global_warnings, args.out
    )

    total_dur = sum(p["stats"]["duration_sec"] for p in parts)
    print(
        f"Mode: {mode} | Parts: {len(parts)} | Est. Total: {format_mmss(total_dur)} | "
        f"Warnings: {manifest['warnings_count']} | TTS Lint: {manifest['tts_lint_count']}"
    )
    for p in parts:
        st = p["stats"]
        print(
            f"  - Part {p['part_number']:02d} ({p['filename']}): "
            f"{format_mmss(st['duration_sec'])}, {st['video_objects']}/50 vid, "
            f"{st['audio_objects']}/50 aud, {st['slide_count']}/45 slides"
        )
    print(f"Generated production pack in: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
