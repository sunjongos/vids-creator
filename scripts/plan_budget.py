#!/usr/bin/env python3
"""
Google Vids Long-Video Budget Planner & Auto-Splitter.

Validates a storyboard JSON against Google Vids per-project limits
(30 min max duration, 50 video objects, 50 audio objects, 45 AI slides),
automatically routes to Mode A (Single Project) or Mode B (Multi-Part Split),
and generates ready-to-paste Google Vids production guides + stitch manifest.
"""

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

# Hard limits (Google Vids as of 2026/2027)
HARD_MAX_DURATION_SEC = 1800  # 30 minutes
HARD_MAX_VIDEO_OBJECTS = 50
HARD_MAX_AUDIO_OBJECTS = 50
HARD_MAX_AI_SLIDES = 45

# Default safe per-part targets (leaving buffer for AI voiceover drift & BGM)
DEFAULT_SAFE_DURATION_SEC = 1560  # 26 minutes
DEFAULT_SAFE_VIDEO_OBJECTS = 45
DEFAULT_SAFE_AUDIO_OBJECTS = 42
DEFAULT_SAFE_AI_SLIDES = 40

VIDEO_OBJECT_TYPES = {"stock_video", "ai_clip", "avatar", "screen_rec", "hybrid"}
SLIDE_TYPES = {"slide"}


def clean_script_for_vids(text: str) -> str:
    """Strip markdown formatting so text pastes cleanly into Vids AI Voiceover."""
    if not text:
        return ""
    cleaned = text.strip()
    cleaned = re.sub(r"```[\s\S]*?```", "", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", cleaned)
    cleaned = re.sub(r"^\s{0,3}#{1,6}\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"(\*\*|__)(.*?)\1", r"\2", cleaned)
    cleaned = re.sub(r"(\*|_)(.*?)\1", r"\2", cleaned)
    cleaned = re.sub(r"^\s*[-*+]\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def estimate_spoken_seconds(script: str, pause_sec: float = 1.5) -> float:
    """Estimate spoken duration for Korean/CJK, English/Latin, or mixed scripts."""
    cleaned = clean_script_for_vids(script)
    if not cleaned:
        return max(pause_sec, 3.0)

    # Count Hangul + CJK characters (approx 280 chars/min = 4.67 chars/sec)
    cjk_chars = re.findall(r"[\uAC00-\uD7A3\u3040-\u30FF\u4E00-\u9FFF]", cleaned)
    # Count Latin/alphanumeric words (approx 145 words/min = 2.42 words/sec)
    latin_words = re.findall(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", cleaned)

    cjk_sec = len(cjk_chars) / (280.0 / 60.0)
    latin_sec = len(latin_words) / (145.0 / 60.0)

    # Small punctuation pause bonus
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
        "uses_ai_slides": bool(
            raw.get("uses_ai_slides", raw.get("style") == "slides")
        ),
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
            sc_id = sc.get("id") or f"S{scene_counter:02d}"
            vtype = str(sc.get("visual_type", "image")).lower()
            raw_script = sc.get("script", "") or ""
            cleaned_script = clean_script_for_vids(raw_script)
            pause_sec = float(sc.get("pause_sec", 1.5))

            est_spoken = estimate_spoken_seconds(cleaned_script, pause_sec=pause_sec)
            explicit_dur = sc.get("duration_sec")
            if explicit_dur is not None:
                duration_sec = float(explicit_dur)
            else:
                duration_sec = est_spoken

            # Video objects count
            if "video_objects" in sc and sc["video_objects"] is not None:
                vid_objs = int(sc["video_objects"])
            else:
                vid_objs = 1 if vtype in VIDEO_OBJECT_TYPES else 0

            # Audio objects count (voiceover + SFX; BGM counted per part)
            sfx_count = int(sc.get("sfx_count", 0))
            if "audio_objects" in sc and sc["audio_objects"] is not None:
                aud_objs = int(sc["audio_objects"])
            else:
                has_voice = bool(cleaned_script) or vtype in {"avatar", "screen_rec"}
                if sc.get("audio_source") == "none":
                    has_voice = False
                aud_objs = (1 if has_voice else 0) + sfx_count

            slide_count = int(sc.get("slide_count", 1 if vtype in SLIDE_TYPES else 0))
            ai_clips = int(sc.get("ai_clips", 1 if vtype == "ai_clip" else 0))

            warnings = []
            if explicit_dur is not None and cleaned_script:
                ratio = est_spoken / max(duration_sec, 1.0)
                if ratio > 1.30:
                    warnings.append(
                        f"Scene {sc_id} ({sc.get('title', '')}): script estimates ~{est_spoken:.0f}s "
                        f"but target duration is {duration_sec:.0f}s (likely too fast/overflow)."
                    )
                elif ratio < 0.55 and vtype not in {"screen_rec", "stock_video"}:
                    warnings.append(
                        f"Scene {sc_id} ({sc.get('title', '')}): script estimates ~{est_spoken:.0f}s "
                        f"vs target duration {duration_sec:.0f}s (long silent visual gap)."
                    )
            if vtype == "screen_rec" and duration_sec > HARD_MAX_DURATION_SEC:
                warnings.append(
                    f"CRITICAL: Scene {sc_id} screen recording ({format_mmss(duration_sec)}) "
                    "exceeds Vids 30-min Recording Studio limit. Split into shorter takes."
                )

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
                    "visual_notes": sc.get("visual_notes", ""),
                    "ai_prompt": sc.get("ai_prompt", ""),
                    "slide_ref": sc.get("slide_ref", ""),
                    "teleprompter_notes": sc.get("teleprompter_notes", ""),
                    "warnings": warnings,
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
    """Decide Single vs Multi-Part and pack chapters/scenes cleanly within caps."""
    bgm = meta["bgm_tracks_per_part"]
    uses_ai_slides = meta["uses_ai_slides"]
    all_scenes = [s for ch in chapters for s in ch["scenes"]]
    total_stats = summarize_scenes(all_scenes, bgm)
    global_warnings: List[str] = []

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

    # Multi-part partitioning: prefer whole chapters; split oversized chapters by scene.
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

        # Try starting a new part with the whole chapter
        if current and fits_caps(summarize_scenes(ch_scenes, bgm), caps, uses_ai_slides):
            parts_scenes.append(current)
            current = list(ch_scenes)
            continue

        # Chapter itself exceeds caps -> flush current if non-empty, then pack scene-by-scene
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
            if current and not fits_caps(
                summarize_scenes(current + [sc], bgm), caps, uses_ai_slides
            ):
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


def write_production_pack(
    meta: Dict[str, Any],
    mode: str,
    parts: List[Dict[str, Any]],
    caps: Dict[str, int],
    global_warnings: List[str],
    out_dir: Path,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # Collect all warnings
    all_warnings = list(global_warnings)
    for p in parts:
        for sc in p["scenes"]:
            all_warnings.extend(sc["warnings"])

    total_dur = sum(p["stats"]["duration_sec"] for p in parts)
    total_scenes = sum(p["stats"]["scene_count"] for p in parts)
    total_ai_clips = sum(p["stats"]["ai_clips"] for p in parts)

    # 1. budget_report.md
    report_lines = [
        f"# Google Vids Production Budget Report: {meta['title']}",
        "",
        f"- **Architecture Mode**: `{'Mode A — Single Vids Project' if mode == 'SINGLE' else f'Mode B — Multi-Part Split & Stitch ({len(parts)} parts)'}`",
        f"- **Style**: `{meta['style']}` | **Language**: `{meta['language']}` | **Aspect Ratio**: `{meta['aspect_ratio']}`",
        f"- **Locked Voiceover Preset**: `{meta['voiceover_preset']}` | **BGM Tracks/Part**: `{meta['bgm_tracks_per_part']}`",
        f"- **Total Estimated Runtime**: **{format_mmss(total_dur)}** ({total_dur:.0f} s across {total_scenes} scenes)",
        f"- **Total Generative AI Clips Planned**: **{total_ai_clips}** (watch monthly Veo/Omni quota)",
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

    report_lines.append("")
    if all_warnings:
        report_lines.append("## Warnings & Action Items")
        report_lines.append("")
        for w in all_warnings:
            report_lines.append(f"- ⚠️ {w}")
    else:
        report_lines.append("## Validation Status")
        report_lines.append("")
        report_lines.append("- ✅ All parts are safely within Google Vids duration, object, and slide limits.")

    if mode == "MULTI_PART":
        report_lines.extend(
            [
                "",
                "## Next Step: Multi-Part Stitching Command",
                "",
                "After exporting all parts from Google Vids (`Share > Download / Export as MP4`) into `./exports/`, run:",
                "",
                "```bash",
                f"python3 scripts/stitch_vids_parts.py \\",
                f"  --manifest {out_dir / 'parts_manifest.json'} \\",
                f"  --input-dir ./exports \\",
                f"  --output ./master_final.mp4 \\",
                f"  --mode normalize --merge-srt",
                "```",
            ]
        )

    (out_dir / "budget_report.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    # 2. Per-part Vids Production Guides + Estimated Chapters
    chapter_timestamps: List[Tuple[float, str]] = []
    seen_chapters = set()
    running_sec = 0.0

    manifest_parts = []
    style_anchor = meta.get("style_anchor", "").strip()

    for p in parts:
        part_start = running_sec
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
                "- [ ] Created from the same master Vids template as other parts",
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
            if sc["visual_notes"]:
                guide_lines.append(f"- **Visual Direction**: {sc['visual_notes']}")
            if sc["teleprompter_notes"]:
                guide_lines.append(f"- **Recording Studio / Teleprompter Cue**: {sc['teleprompter_notes']}")

            if sc["ai_prompt"]:
                full_prompt = sc["ai_prompt"].strip()
                if style_anchor and style_anchor not in full_prompt:
                    full_prompt = f"{full_prompt}. {style_anchor}"
                guide_lines.extend(
                    [
                        "",
                        "**AI Video Clip Prompt (Veo / Gemini Omni):**",
                        "```text",
                        full_prompt,
                        "```",
                    ]
                )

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
                "title": p["title"],
                "estimated_duration_sec": p["stats"]["duration_sec"],
                "estimated_start_sec": round(part_start, 1),
                "chapters": part_chapter_entries,
            }
        )

    # 3. estimated_chapters.txt
    ch_lines = [f"{format_mmss(ts)} {title}" for ts, title in chapter_timestamps]
    (out_dir / "estimated_chapters.txt").write_text("\n".join(ch_lines) + "\n", encoding="utf-8")

    # 4. parts_manifest.json
    manifest = {
        "project_title": meta["title"],
        "mode": mode,
        "language": meta["language"],
        "aspect_ratio": meta["aspect_ratio"],
        "estimated_total_sec": round(total_dur, 1),
        "parts": manifest_parts,
    }
    (out_dir / "parts_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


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
        description="Validate a Google Vids storyboard against platform limits and generate a production pack."
    )
    parser.add_argument("--init-template", type=Path, help="Write a starter storyboard JSON template and exit.")
    parser.add_argument("--plan", type=Path, help="Path to storyboard JSON file.")
    parser.add_argument("--out", type=Path, default=Path("vids_production_pack"), help="Output directory.")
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

    raw = json.loads(args.plan.read_text(encoding="utf-8"))
    meta, chapters = normalize_storyboard(raw)
    caps = {
        "duration_sec": min(args.max_duration_sec, HARD_MAX_DURATION_SEC),
        "video_objects": min(args.max_video_objects, HARD_MAX_VIDEO_OBJECTS),
        "audio_objects": min(args.max_audio_objects, HARD_MAX_AUDIO_OBJECTS),
        "ai_slides": min(args.max_ai_slides, HARD_MAX_AI_SLIDES),
    }

    mode, parts, global_warnings = partition_into_parts(meta, chapters, caps)
    write_production_pack(meta, mode, parts, caps, global_warnings, args.out)

    total_dur = sum(p["stats"]["duration_sec"] for p in parts)
    print(f"Mode: {mode} | Parts: {len(parts)} | Est. Total: {format_mmss(total_dur)}")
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
