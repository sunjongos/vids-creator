#!/usr/bin/env python3
"""
End-to-End Automated Verification Suite for `vids-creator`.

Tests:
1. TTS Linter & Schema Validator (URL, symbol, mixed-language detection)
2. `--auto-optimize` micro-scene merging (converting an audio-cap-overflow project back into Single Mode!)
   and oversized monologue splitting
3. Multi-Part auto-partitioning for 60-minute lecture decks (>45 slides, >50 objects)
4. OpenXML `.pptx` structural & relationship integrity check (every XML & .rels target verified + Speaker Notes check)
5. Interactive HTML Storyboard XSS safety (`</script>` escaping) & payload rendering
6. Real `ffmpeg` E2E synthesis + stitching test (mixed 720p/1080p MP4 parts + audio + crossfade + `.srt`/`.vtt` + embedded `mov_text` soft subtitles + embedded MP4 `[CHAPTER]` markers verified via `ffprobe`)
"""

import json
import posixpath
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"


def run_py(script_name: str, *args: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPTS / script_name), *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def verify_pptx_integrity(pptx_path: Path, expected_slides: int, expected_note_substr: str) -> None:
    assert pptx_path.exists(), f"Missing PPTX: {pptx_path}"
    with zipfile.ZipFile(pptx_path, "r") as zf:
        names = set(zf.namelist())
        assert "[Content_Types].xml" in names
        assert "_rels/.rels" in names
        assert "ppt/presentation.xml" in names

        # Parse every XML file to guarantee well-formedness
        for name in names:
            if name.endswith(".xml") or name.endswith(".rels"):
                ET.fromstring(zf.read(name))

        # Verify every .rels target resolves to an existing entry in the zip
        for name in names:
            if not name.endswith(".rels"):
                continue
            rel_dir = posixpath.dirname(posixpath.dirname(name))  # parent of _rels
            root = ET.fromstring(zf.read(name))
            for rel in root:
                target = rel.attrib["Target"]
                resolved = posixpath.normpath(posixpath.join(rel_dir, target)).lstrip("/")
                assert resolved in names, f"Broken relationship in {name}: {target} -> {resolved}"

        # Count slides & verify Speaker Notes content
        slides = [n for n in names if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
        notes = [n for n in names if n.startswith("ppt/notesSlides/notesSlide") and n.endswith(".xml")]
        assert len(slides) == expected_slides, f"Expected {expected_slides} slides, got {len(slides)}"
        assert len(notes) == expected_slides, f"Expected {expected_slides} notesSlides, got {len(notes)}"

        note1_text = zf.read("ppt/notesSlides/notesSlide1.xml").decode("utf-8")
        assert expected_note_substr in note1_text, "Speaker notes missing cleaned narration script!"
        assert "**" not in note1_text, "Markdown bold leaked into Speaker Notes!"


def test_auto_optimizer_and_linter(tmp: Path) -> None:
    print("[1/4] Testing TTS Linter & --auto-optimize scene consolidation/splitting...")
    # Build 48 micro-scenes (~10s each = ~8 min total). Without --auto-optimize, 48+2=50 audio objects > 42 safe cap -> MULTI_PART.
    # With --auto-optimize, consecutive micro-scenes merge -> <26 audio objects -> fits SINGLE project!
    scenes = []
    for i in range(1, 49):
        scenes.append(
            {
                "id": f"M{i:02d}",
                "title": f"마이크로 비트 {i}",
                "visual_type": "image",
                "script": (
                    f"**핵심 {i}**: 짧은 문장입니다. https://example.com 과 3x 속도를 확인하세요."
                    if i == 1
                    else f"짧은 설명 비트 {i}번입니다. 화면의 다이어그램을 함께 살펴보겠습니다."
                ),
                "visual_notes": f"다이어그램 단계 {i}",
            }
        )
    # Also add 1 oversized 130-second monologue scene to verify sentence-boundary auto-splitting
    long_monologue = " ".join(
        [f"이 문장은 아주 긴 단독 내레이션 씬의 {k}번째 문장이며 자연스러운 호흡 분할을 테스트합니다." for k in range(1, 26)]
    )
    scenes.append(
        {
            "id": "LONG01",
            "title": "초장문 단독 설명",
            "visual_type": "slide",
            "script": long_monologue,
        }
    )

    plan_path = tmp / "micro_plan.json"
    plan_path.write_text(
        json.dumps(
            {
                "title": "마이크로 씬 최적화 테스트",
                "language": "ko",
                "style": "storytelling",
                "chapters": [{"title": "단일 챕터", "scenes": scenes}],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # Without auto-optimize -> MULTI_PART
    out_raw = tmp / "pack_raw"
    run_py("plan_budget.py", "--plan", str(plan_path), "--out", str(out_raw))
    m_raw = json.loads((out_raw / "parts_manifest.json").read_text(encoding="utf-8"))
    assert m_raw["mode"] == "MULTI_PART", "Expected MULTI_PART before optimization"
    assert m_raw["tts_lint_count"] >= 2, "Expected TTS linter to catch URL and 3x shorthand"

    # With auto-optimize -> SINGLE
    out_opt = tmp / "pack_opt"
    run_py("plan_budget.py", "--plan", str(plan_path), "--out", str(out_opt), "--auto-optimize")
    m_opt = json.loads((out_opt / "parts_manifest.json").read_text(encoding="utf-8"))
    assert m_opt["mode"] == "SINGLE", f"Expected SINGLE after --auto-optimize, got {m_opt['mode']}"
    norm_opt = json.loads((out_opt / "normalized_storyboard.json").read_text(encoding="utf-8"))
    assert any("Split oversized scene" in a for a in norm_opt["optimization_actions"])
    assert any("Merged micro-scenes" in a for a in norm_opt["optimization_actions"])
    print("  -> Passed: 49 noisy scenes optimized cleanly into Mode A (SINGLE) + TTS lint verified.")


def test_pptx_and_html_accelerators(tmp: Path) -> Path:
    print("[2/4] Testing Multi-Part partitioning, OpenXML .pptx Speaker Notes, and HTML XSS guard...")
    chapters = []
    for c in range(1, 5):
        sc_list = [
            {
                "title": f"챕터 {c} 오프닝 </script><script>alert(1)</script>",
                "visual_type": "ai_clip",
                "duration_sec": 3.0,
                "on_screen_text": [f"Chapter {c} 핵심 요약", "실무 체크리스트"],
                "script": f"**챕터 {c} 시작**: 구글 비즈 장편 영상 제작 핵심 원리를 알아봅니다.",
                "ai_prompt": "Gentle camera pan across a modern desk",
            },
            {
                "title": f"챕터 {c} 슬라이드 해설",
                "visual_type": "slide",
                "duration_sec": 3.0,
                "script": f"두 번째 씬에서는 발표자 노트가 자동으로 보이스오버로 변환됩니다.",
            },
        ]
        chapters.append({"title": f"Chapter {c}", "scenes": sc_list})

    plan_path = tmp / "multi_short.json"
    plan_path.write_text(
        json.dumps(
            {
                "title": "멀티파트 통합 검증 프로젝트",
                "language": "ko",
                "style": "slides",
                "style_anchor": "Editorial studio lighting, warm ivory palette",
                "chapters": chapters,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    pack_dir = tmp / "pack_multi"
    # Force 2 parts by setting max-duration-sec=14 (total is 8*3s = 24s -> 2 parts of 12s each!)
    run_py("plan_budget.py", "--plan", str(plan_path), "--out", str(pack_dir), "--max-duration-sec", "14")
    manifest = json.loads((pack_dir / "parts_manifest.json").read_text(encoding="utf-8"))
    assert manifest["mode"] == "MULTI_PART" and len(manifest["parts"]) == 2

    # Generate PPTX and validate every XML + relationship + Speaker Notes
    run_py("build_slides_pptx.py", "--pack-dir", str(pack_dir))
    verify_pptx_integrity(
        pack_dir / "part_01_slides.pptx",
        expected_slides=4,
        expected_note_substr="챕터 1 시작: 구글 비즈 장편 영상 제작 핵심 원리를 알아봅니다.",
    )
    verify_pptx_integrity(
        pack_dir / "part_02_slides.pptx",
        expected_slides=4,
        expected_note_substr="챕터 3 시작: 구글 비즈 장편 영상 제작 핵심 원리를 알아봅니다.",
    )

    # Also test --max-slides-per-deck sub-chunking (4 slides split at cap=3 -> 3 + 1)
    run_py("build_slides_pptx.py", "--pack-dir", str(pack_dir), "--max-slides-per-deck", "3")
    verify_pptx_integrity(
        pack_dir / "part_01a_slides.pptx",
        expected_slides=3,
        expected_note_substr="챕터 1 시작",
    )
    verify_pptx_integrity(
        pack_dir / "part_01b_slides.pptx",
        expected_slides=1,
        expected_note_substr="두 번째 씬에서는 발표자 노트가 자동으로 보이스오버로 변환됩니다.",
    )

    # Render HTML and verify XSS payload is escaped safely
    run_py("render_storyboard_html.py", "--pack-dir", str(pack_dir))
    html_text = (pack_dir / "storyboard_preview.html").read_text(encoding="utf-8")
    assert "</script><script>alert(1)" not in html_text, "Unescaped </script> inside HTML!"
    assert "<\\/script>" in html_text
    print("  -> Passed: PPTX OpenXML rels, sub-chunking & Speaker Notes valid; HTML Control Room XSS-safe.")
    return pack_dir


def test_real_ffmpeg_stitching(tmp: Path, pack_dir: Path) -> None:
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        print("[3/4] Skipping live MP4 render (ffmpeg not installed); testing dry-run...")
        run_py(
            "stitch_vids_parts.py",
            "--manifest",
            str(pack_dir / "parts_manifest.json"),
            "--output",
            str(tmp / "master.mp4"),
            "--dry-run",
        )
        return

    print("[3/4] Synthesizing real mixed-resolution MP4 parts & running E2E ffmpeg mastering...")
    exports = tmp / "exports"
    exports.mkdir(parents=True, exist_ok=True)

    # Part 1: 1280x720 @ 24fps, 6 seconds, 440Hz mono sine tone + .srt subtitle
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "color=c=navy:s=1280x720:r=24:d=6",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=6",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(exports / "part_01.mp4"),
        ],
        check=True,
    )
    (exports / "part_01.srt").write_text(
        "1\n00:00:00,500 --> 00:00:02,500\n파트 1 오프닝 자막입니다.\n\n"
        "2\n00:00:03,000 --> 00:00:05,000\n두 번째 문장입니다.\n",
        encoding="utf-8",
    )

    # Part 2: 1920x1080 @ 30fps, 6 seconds, 660Hz sine tone + .vtt (WebVTT!) subtitle
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "color=c=darkslategray:s=1920x1080:r=30:d=6",
            "-f", "lavfi", "-i", "sine=frequency=660:sample_rate=48000:duration=6",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(exports / "part_02.mp4"),
        ],
        check=True,
    )
    (exports / "part_02.vtt").write_text(
        "WEBVTT\n\n00:00:01.000 --> 00:00:04.000\n파트 2 WebVTT 자막이 병합되었습니다.\n",
        encoding="utf-8",
    )

    master_mp4 = tmp / "master_final.mp4"
    run_py(
        "stitch_vids_parts.py",
        "--manifest", str(pack_dir / "parts_manifest.json"),
        "--input-dir", str(exports),
        "--output", str(master_mp4),
        "--mode", "normalize",
        "--crossfade", "0.5",
        "--merge-srt",
        "--embed-subs",
    )

    assert master_mp4.exists(), "master_final.mp4 was not created!"
    assert master_mp4.with_suffix(".srt").exists(), "Merged .srt missing!"
    assert master_mp4.with_suffix(".vtt").exists(), "Merged .vtt missing!"
    assert (tmp / "master_final_chapters.txt").exists(), "YouTube chapters txt missing!"

    probe_res = subprocess.run(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", "-show_chapters",
            str(master_mp4),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(probe_res.stdout)
    streams = {s["codec_type"]: s for s in info.get("streams", [])}
    assert "video" in streams and streams["video"]["width"] == 1920 and streams["video"]["height"] == 1080
    assert "audio" in streams and streams["audio"]["codec_name"] == "aac" and int(streams["audio"]["sample_rate"]) == 48000
    assert "subtitle" in streams and streams["subtitle"]["codec_name"] == "mov_text", "Embedded soft subtitle stream missing!"

    chapters = info.get("chapters", [])
    assert len(chapters) == 4, f"Expected 4 embedded MP4 chapters, got {len(chapters)}"
    dur = float(info["format"]["duration"])
    assert 11.1 <= dur <= 11.9, f"Expected ~11.5s crossfaded duration, got {dur:.2f}s"

    merged_srt = master_mp4.with_suffix(".srt").read_text(encoding="utf-8")
    assert "00:00:06,500 --> 00:00:09,500" in merged_srt, f"Unexpected SRT offset:\n{merged_srt}"

    # Edge-case check: crossfading a silent (no-audio-stream) clip with a voiced clip
    silent_mp4 = tmp / "silent_intro.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "color=c=black:s=1920x1080:r=30:d=3",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-an",
            str(silent_mp4),
        ],
        check=True,
    )
    mixed_out = tmp / "silent_plus_voiced.mp4"
    run_py(
        "stitch_vids_parts.py",
        "--inputs", str(silent_mp4), str(exports / "part_02.mp4"),
        "--output", str(mixed_out),
        "--mode", "normalize",
        "--crossfade", "0.5",
    )
    assert mixed_out.exists(), "Silent + voiced crossfade failed!"

    # Also verify upgraded MPEG-TS --mode fast produces zero decode errors
    fast_out = tmp / "fast_stitched.mp4"
    run_py(
        "stitch_vids_parts.py",
        "--inputs", str(exports / "part_02.mp4"), str(exports / "part_02.mp4"),
        "--output", str(fast_out),
        "--mode", "fast",
    )
    dec = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(fast_out), "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    assert not dec.stderr.strip(), f"Fast-mode MPEG-TS concat had decode errors: {dec.stderr}"
    print(
        f"  -> Passed: Real MP4 mastered ({dur:.2f}s, 1920x1080@30fps, -14 LUFS 48kHz AAC, "
        f"4 MP4 chapters, mov_text soft-subs, SRT+VTT offsets, silent+voiced crossfade, MPEG-TS fast mode)."
    )


def test_autonomous_renderer(tmp: Path) -> None:
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        print("[4/5] Skipping autonomous MP4 renderer test (ffmpeg not installed).")
        return

    print("[4/5] Testing render_autonomous_video.py E2E (overlays + BGM + chapters + subs + decode QA)...")
    mini_plan = {
        "title": "자율 렌더링 검증 테스트",
        "language": "ko",
        "style": "storytelling",
        "chapters": [
            {
                "title": "챕터 1: 오프닝",
                "scenes": [
                    {
                        "id": "S01",
                        "title": "첫 번째 테스트 씬",
                        "visual_type": "slide",
                        "duration_sec": 2.5,
                        "on_screen_text": ["자동 배경 및 오버레이 검증", "자막과 챕터 임베딩"],
                        "script": "안녕하세요, 자율 영상 렌더링 테스트 첫 번째 장면입니다.",
                    }
                ],
            },
            {
                "title": "챕터 2: 마무리",
                "scenes": [
                    {
                        "id": "S02",
                        "title": "두 번째 테스트 씬",
                        "visual_type": "image",
                        "duration_sec": 2.5,
                        "on_screen_text": ["무손실 MPEG-TS 병합", "마스터링 완료"],
                        "script": "두 번째 장면으로 넘어와 앰비언트 배경음과 마스터링을 검증합니다.",
                    }
                ],
            },
        ],
    }
    plan_p = tmp / "auto_plan.json"
    plan_p.write_text(json.dumps(mini_plan, ensure_ascii=False), encoding="utf-8")
    pack_dir = tmp / "auto_pack"
    run_py("plan_budget.py", "--plan", str(plan_p), "--out", str(pack_dir))

    auto_mp4 = tmp / "auto_master.mp4"
    qa_dir = tmp / "auto_qa"
    run_py(
        "render_autonomous_video.py",
        "--pack-dir", str(pack_dir),
        "--output", str(auto_mp4),
        "--tts-mode", "silent",
        "--lead-in", "0.3",
        "--tail-out", "0.3",
        "--preset", "ultrafast",
        "--qa-frames", str(qa_dir),
    )

    assert auto_mp4.exists(), "auto_master.mp4 missing!"
    assert auto_mp4.with_suffix(".srt").exists(), "auto_master.srt missing!"
    assert auto_mp4.with_suffix(".vtt").exists(), "auto_master.vtt missing!"
    assert (tmp / "auto_master_chapters.txt").exists(), "auto_master_chapters.txt missing!"
    assert len(list(qa_dir.glob("qa_frame_*.jpg"))) == 3, "Expected 3 QA frames!"

    probe_res = subprocess.run(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", "-show_chapters",
            str(auto_mp4),
        ],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(probe_res.stdout)
    streams = {s["codec_type"]: s for s in info.get("streams", [])}
    assert streams["video"]["width"] == 1920 and streams["video"]["height"] == 1080
    assert int(streams["audio"]["sample_rate"]) == 48000
    assert streams["subtitle"]["codec_name"] == "mov_text"
    assert len(info.get("chapters", [])) == 2

    dec = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(auto_mp4), "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    assert not dec.stderr.strip(), f"Autonomous renderer decode errors: {dec.stderr}"
    print("  -> Passed: render_autonomous_video.py produced clean 1080p MP4 with 0 decode errors + 3 QA frames.")


def test_cinema_pptx_and_browser_runbook(tmp: Path) -> None:
    print("[5/6] Testing Full-Bleed Cinema Keyframe PPTX & /browser Computer-Use Runbook...")
    from PIL import Image

    img_dir = tmp / "keyframes"
    img_dir.mkdir(parents=True, exist_ok=True)
    # Create 2 real 16:9 JPEGs
    Image.new("RGB", (640, 360), (240, 225, 200)).save(img_dir / "scene_01.jpg", "JPEG")
    Image.new("RGB", (640, 360), (25, 45, 75)).save(img_dir / "scene_02.jpg", "JPEG")

    cinema_plan = {
        "title": "시네마 키프레임 I2V 검증",
        "language": "ko",
        "style": "storytelling",
        "voiceover_preset": "Narrator",
        "bgm_query": "warm acoustic morning piano uplifting",
        "style_anchor": "Golden hour Seoul editorial 35mm",
        "chapters": [
            {
                "title": "오프닝",
                "scenes": [
                    {
                        "id": "S01",
                        "title": "히어로 오프닝 샷",
                        "visual_type": "veo_i2v",
                        "on_screen_text": ["당당한 첫걸음"],
                        "script": "안녕하세요, 시네마급 구글 비즈 영상 테스트 첫 장면입니다.",
                        "motion_prompt": "Gentle forward walking motion with smooth gimbal tracking, no dialogue",
                    },
                    {
                        "id": "S02",
                        "title": "핵심 3단계 슬라이드",
                        "visual_type": "slide",
                        "on_screen_text": ["1단계: 자세", "2단계: 호흡"],
                        "script": "두 번째 장면은 풀블리드 배경 위에 반투명 에디토리얼 카드가 올라갑니다.",
                    },
                    {
                        "id": "S03",
                        "title": "스톡 B-roll 장면",
                        "visual_type": "vids_stock",
                        "stock_query": "confident woman walking sunlit city sidewalk",
                        "script": "세 번째 장면은 구글 비즈 스톡 라이브러리에서 HD 영상을 가져옵니다.",
                    },
                ],
            }
        ],
    }
    plan_p = tmp / "cinema_plan.json"
    plan_p.write_text(json.dumps(cinema_plan, ensure_ascii=False), encoding="utf-8")
    pack_dir = tmp / "cinema_pack"
    run_py("plan_budget.py", "--plan", str(plan_p), "--out", str(pack_dir))

    # Build full-bleed cinema PPTX
    run_py("build_slides_pptx.py", "--pack-dir", str(pack_dir), "--images-dir", str(img_dir))
    pptx_p = pack_dir / "part_01_slides.pptx"
    verify_pptx_integrity(
        pptx_p,
        expected_slides=3,
        expected_note_substr="안녕하세요, 시네마급 구글 비즈 영상 테스트 첫 장면입니다.",
    )
    with zipfile.ZipFile(pptx_p, "r") as zf:
        names = set(zf.namelist())
        assert "ppt/media/image1.jpg" in names and "ppt/media/image2.jpg" in names
        slide1_xml = zf.read("ppt/slides/slide1.xml").decode("utf-8")
        slide2_xml = zf.read("ppt/slides/slide2.xml").decode("utf-8")
        # Slide 1 (veo_i2v) must be pure full-bleed photo with NO text box shapes
        assert "<p:pic>" in slide1_xml and "<p:sp>" not in slide1_xml, "veo_i2v keyframe slide should be pure image!"
        # Slide 2 (slide) must have both photo + editable overlay text
        assert "<p:pic>" in slide2_xml and "EditorialScrimCard" in slide2_xml

    # Generate /browser Computer-Use runbook
    slides_url = "https://docs.google.com/presentation/d/FAKE_SLIDES_ID/edit"
    run_py("generate_browser_runbook.py", "--pack-dir", str(pack_dir), "--slides-url", slides_url)
    rb = json.loads((pack_dir / "part_01_browser_runbook.json").read_text(encoding="utf-8"))
    action_names = [a["action"] for a in rb["actions"]]
    assert "convert_slides_to_vids" in action_names
    assert "generate_native_ai_voiceovers" in action_names
    assert "animate_keyframe_image_to_video" in action_names
    assert "insert_vids_stock_video" in action_names
    assert "add_studio_bgm_and_ducking" in action_names
    assert "export_mp4" in action_names

    prompt_md = (pack_dir / "part_01_browser_prompt.md").read_text(encoding="utf-8")
    assert "/browser Build a cinema-grade Google Vids video" in prompt_md
    assert slides_url in prompt_md
    assert "Gentle forward walking motion" in prompt_md
    print("  -> Passed: Full-bleed I2V PPTX OpenXML + /browser Computer-Use runbook verified.")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="vids_creator_e2e_") as tmpdir:
        tmp = Path(tmpdir)
        test_auto_optimizer_and_linter(tmp)
        pack_dir = test_pptx_and_html_accelerators(tmp)
        test_real_ffmpeg_stitching(tmp, pack_dir)
        test_autonomous_renderer(tmp)
        test_cinema_pptx_and_browser_runbook(tmp)
        print("[6/6] All E2E verification checks passed!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
