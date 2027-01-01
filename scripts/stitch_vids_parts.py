#!/usr/bin/env python3
"""
Google Vids Multi-Part MP4 Stitcher & Mastering Pipeline (v2).

Capabilities:
- Seamless multi-part or single-file mastering (`--mode normalize` or `--mode fast`)
- Resolution/FPS/pixel-format normalization (1920x1080 @ 30fps yuv420p)
- EBU R128 loudness normalization (-14 LUFS, -1.5 dBTP) across AI voiceover, avatar, and mic parts
- Safe visual + audio crossfade (`--crossfade`) with automatic short-clip clamping
- Proportional intra-part chapter scaling + embedded MP4 chapter markers + YouTube chapters txt
- Both `.srt` and `.vtt` (WebVTT) subtitle offset merging + optional MP4 soft-subtitle embedding (`--embed-subs`)
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ISO639_MAP = {
    "ko": "kor",
    "en": "eng",
    "ja": "jpn",
    "es": "spa",
    "pt": "por",
    "fr": "fra",
    "de": "deu",
    "it": "ita",
}


def format_youtube_ts(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def format_srt_ts(seconds: float, sep: str = ",") -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{mins:02d}:{secs:02d}{sep}{ms:03d}"


def parse_sub_ts(ts: str) -> float:
    parts = ts.strip().replace(",", ".").split(":")
    if len(parts) == 3:
        h, mi, s = int(parts[0]), int(parts[1]), float(parts[2])
    elif len(parts) == 2:
        h, mi, s = 0, int(parts[0]), float(parts[1])
    else:
        raise ValueError(f"Invalid subtitle timestamp: {ts}")
    return h * 3600 + mi * 60 + s


def find_subtitle_for_video(video_path: Path) -> Optional[Path]:
    for ext in (".srt", ".vtt"):
        cand = video_path.with_suffix(ext)
        if cand.exists():
            return cand
    return None


def merge_subtitle_files(
    sub_entries: List[Tuple[Optional[Path], float]],
    out_srt: Path,
    out_vtt: Optional[Path] = None,
) -> int:
    """Merge per-part .srt or .vtt files shifted by cumulative offsets into clean SRT + WebVTT."""
    cues: List[Tuple[float, float, List[str]]] = []
    ts_pattern = re.compile(
        r"^((?:\d{1,2}:)?\d{2}:\d{2}[,.]\d{3})\s*-->\s*((?:\d{1,2}:)?\d{2}:\d{2}[,.]\d{3})(.*)$"
    )

    for sub_path, offset_sec in sub_entries:
        if not sub_path or not sub_path.exists():
            continue
        raw = sub_path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()
        if not raw:
            continue
        raw = re.sub(r"^WEBVTT[^\n]*\n*", "", raw, flags=re.IGNORECASE).strip()
        blocks = re.split(r"\n{2,}", raw)
        for blk in blocks:
            lines = [ln for ln in blk.split("\n") if ln.strip() != ""]
            if not lines or lines[0].strip().startswith("NOTE"):
                continue
            ts_idx = 0
            for idx, ln in enumerate(lines[:2]):
                if "-->" in ln:
                    ts_idx = idx
                    break
            m = ts_pattern.match(lines[ts_idx].strip())
            if not m:
                continue
            start_s = max(0.0, parse_sub_ts(m.group(1)) + offset_sec)
            end_s = max(start_s + 0.1, parse_sub_ts(m.group(2)) + offset_sec)
            body = lines[ts_idx + 1 :]
            if body:
                cues.append((start_s, end_s, body))

    if not cues:
        return 0

    srt_blocks = [
        f"{i}\n{format_srt_ts(st, ',')} --> {format_srt_ts(en, ',')}\n" + "\n".join(body)
        for i, (st, en, body) in enumerate(cues, start=1)
    ]
    out_srt.parent.mkdir(parents=True, exist_ok=True)
    out_srt.write_text("\n\n".join(srt_blocks) + "\n", encoding="utf-8")

    if out_vtt:
        vtt_blocks = [
            f"{format_srt_ts(st, '.')} --> {format_srt_ts(en, '.')}\n" + "\n".join(body)
            for st, en, body in cues
        ]
        out_vtt.write_text("WEBVTT\n\n" + "\n\n".join(vtt_blocks) + "\n", encoding="utf-8")

    return len(cues)


def probe_media(path: Path) -> Dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(res.stdout)
    v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    duration = float(data.get("format", {}).get("duration", 0.0))

    fps_str = v_stream.get("r_frame_rate", "30/1") if v_stream else "30/1"
    if "/" in fps_str:
        num, den = fps_str.split("/", 1)
        fps = round(float(num) / max(float(den), 1.0), 3)
    else:
        fps = float(fps_str)

    return {
        "path": path,
        "duration_sec": duration,
        "width": int(v_stream.get("width", 0)) if v_stream else 0,
        "height": int(v_stream.get("height", 0)) if v_stream else 0,
        "fps": fps,
        "vcodec": v_stream.get("codec_name", "") if v_stream else "",
        "has_audio": a_stream is not None,
        "acodec": a_stream.get("codec_name", "") if a_stream else "",
        "sample_rate": int(a_stream.get("sample_rate", 0)) if a_stream else 0,
    }


def escape_ffmetadata(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("=", "\\=")
        .replace(";", "\\;")
        .replace("#", "\\#")
        .replace("\n", " ")
    )


def build_ffmetadata(chapters: List[Tuple[float, str]], total_duration: float) -> str:
    lines = [";FFMETADATA1"]
    for idx, (start_s, title) in enumerate(chapters):
        end_s = chapters[idx + 1][0] if idx + 1 < len(chapters) else total_duration
        start_ms = max(0, int(round(start_s * 1000)))
        end_ms = max(start_ms + 1, int(round(end_s * 1000)))
        lines.extend(
            [
                "",
                "[CHAPTER]",
                "TIMEBASE=1/1000",
                f"START={start_ms}",
                f"END={end_ms}",
                f"title={escape_ffmetadata(title)}",
            ]
        )
    return "\n".join(lines) + "\n"


def resolve_inputs(args: argparse.Namespace) -> Tuple[List[Path], Optional[Dict[str, Any]]]:
    manifest_data = None
    if args.manifest:
        if not args.manifest.exists():
            raise FileNotFoundError(f"Manifest not found: {args.manifest}")
        manifest_data = json.loads(args.manifest.read_text(encoding="utf-8"))
        base_dir = args.input_dir or args.manifest.parent
        paths = [base_dir / p["filename"] for p in manifest_data.get("parts", [])]
        return paths, manifest_data
    if args.inputs:
        return [Path(p) for p in args.inputs], None
    raise ValueError("Provide either --inputs <part1.mp4 ...> or --manifest <parts_manifest.json>.")


def compute_timeline(
    probes: List[Dict[str, Any]],
    manifest: Optional[Dict[str, Any]],
    crossfade: float,
) -> Tuple[List[float], List[Tuple[float, str]], float]:
    part_offsets: List[float] = []
    chapters: List[Tuple[float, str]] = []
    cursor = 0.0
    manifest_parts = manifest.get("parts", []) if manifest else []

    for idx, info in enumerate(probes):
        part_offsets.append(cursor)
        if idx < len(manifest_parts) and manifest_parts[idx].get("chapters"):
            est_dur = float(manifest_parts[idx].get("estimated_duration_sec", 0.0))
            scale = (info["duration_sec"] / est_dur) if est_dur > 0 else 1.0
            for ch in manifest_parts[idx]["chapters"]:
                ch_ts = cursor + float(ch.get("offset_in_part_sec", 0.0)) * scale
                chapters.append((ch_ts, ch["title"]))
        else:
            title = (
                manifest_parts[idx]["title"]
                if idx < len(manifest_parts) and manifest_parts[idx].get("title")
                else info["path"].stem
            )
            chapters.append((cursor, title))

        dur = info["duration_sec"]
        if idx < len(probes) - 1 and crossfade > 0:
            cursor += max(0.1, dur - crossfade)
        else:
            cursor += dur

    # Guarantee YouTube requirement: first chapter starts strictly at 00:00
    if chapters and chapters[0][0] > 0:
        chapters[0] = (0.0, chapters[0][1])

    return part_offsets, chapters, cursor


def build_normalize_command(
    probes: List[Dict[str, Any]],
    meta_file: Path,
    sub_file: Optional[Path],
    lang_iso: str,
    output_path: Path,
    width: int,
    height: int,
    fps: int,
    crf: int,
    loudnorm: bool,
    crossfade: float,
) -> List[str]:
    cmd: List[str] = ["ffmpeg", "-y"]
    for info in probes:
        cmd.extend(["-i", str(info["path"])])
    meta_input_idx = len(probes)
    cmd.extend(["-i", str(meta_file)])
    sub_input_idx: Optional[int] = None
    if sub_file and sub_file.exists():
        sub_input_idx = meta_input_idx + 1
        cmd.extend(["-i", str(sub_file)])

    filters: List[str] = []
    v_labels: List[str] = []
    a_labels: List[str] = []

    for i, info in enumerate(probes):
        v_lbl = f"v{i}"
        a_lbl = f"a{i}"
        filters.append(
            f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black,"
            f"fps={fps},format=yuv420p,setsar=1,setpts=PTS-STARTPTS[{v_lbl}]"
        )
        if info["has_audio"]:
            a_steps = [f"[{i}:a]aformat=channel_layouts=stereo"]
            if loudnorm:
                a_steps.append("loudnorm=I=-14:TP=-1.5:LRA=11")
            a_steps.extend(
                [
                    "aresample=48000",
                    "aformat=sample_rates=48000:channel_layouts=stereo",
                    "asetpts=PTS-STARTPTS",
                ]
            )
            filters.append(",".join(a_steps) + f"[{a_lbl}]")
        else:
            filters.append(
                f"anullsrc=channel_layout=stereo:sample_rate=48000:d={info['duration_sec']:.3f}[{a_lbl}]"
            )
        v_labels.append(v_lbl)
        a_labels.append(a_lbl)

    n = len(probes)
    if n == 1:
        v_out, a_out = v_labels[0], a_labels[0]
    elif crossfade > 0:
        curr_v = v_labels[0]
        curr_a = a_labels[0]
        cum_dur = probes[0]["duration_sec"]
        for i in range(1, n):
            offset = max(0.0, cum_dur - crossfade)
            next_v = f"xv{i}" if i < n - 1 else "vout"
            next_a = f"xa{i}" if i < n - 1 else "aout"
            filters.append(
                f"[{curr_v}][{v_labels[i]}]xfade=transition=fade:duration={crossfade:.3f}:offset={offset:.3f}[{next_v}]"
            )
            filters.append(
                f"[{curr_a}][{a_labels[i]}]acrossfade=d={crossfade:.3f}:c1=tri:c2=tri[{next_a}]"
            )
            curr_v, curr_a = next_v, next_a
            cum_dur = offset + probes[i]["duration_sec"]
        v_out, a_out = curr_v, curr_a
    else:
        concat_inputs = "".join(f"[{v_labels[i]}][{a_labels[i]}]" for i in range(n))
        filters.append(f"{concat_inputs}concat=n={n}:v=1:a=1[vout][aout]")
        v_out, a_out = "vout", "aout"

    cmd.extend(
        [
            "-filter_complex",
            ";\n".join(filters),
            "-map",
            f"[{v_out}]",
            "-map",
            f"[{a_out}]",
        ]
    )
    if sub_input_idx is not None:
        cmd.extend(["-map", f"{sub_input_idx}:s:0"])

    cmd.extend(
        [
            "-map_metadata",
            str(meta_input_idx),
            "-map_chapters",
            str(meta_input_idx),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            str(crf),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
        ]
    )
    if sub_input_idx is not None:
        cmd.extend(["-c:s", "mov_text", f"-metadata:s:s:0", f"language={lang_iso}"])

    cmd.extend(["-movflags", "+faststart", str(output_path)])
    return cmd


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Stitch exported Google Vids MP4 parts into one master long-form video."
    )
    parser.add_argument("--inputs", nargs="+", help="Ordered list of exported MP4 files.")
    parser.add_argument("--manifest", type=Path, help="parts_manifest.json generated by plan_budget.py.")
    parser.add_argument("--input-dir", type=Path, help="Directory containing part_XX.mp4 files.")
    parser.add_argument("--output", type=Path, required=True, help="Output master MP4 path.")
    parser.add_argument("--mode", choices=["normalize", "fast"], default="normalize")
    parser.add_argument("--resolution", default="1920x1080", help="Target WxH in normalize mode.")
    parser.add_argument("--fps", type=int, default=30, help="Target FPS in normalize mode.")
    parser.add_argument("--crf", type=int, default=18, help="H.264 CRF quality (18 default).")
    parser.add_argument("--no-loudnorm", action="store_true", help="Disable EBU R128 loudness normalization.")
    parser.add_argument("--crossfade", type=float, default=0.0, help="Crossfade seconds between parts.")
    parser.add_argument("--merge-srt", action="store_true", help="Merge matching part_XX.srt/.vtt subtitle files.")
    parser.add_argument(
        "--embed-subs",
        action="store_true",
        help="Embed merged subtitles as a toggleable MP4 soft-subtitle track (implies --merge-srt).",
    )
    parser.add_argument("--chapters-out", type=Path, help="Path to write YouTube chapter timestamps.")
    parser.add_argument("--dry-run", action="store_true", help="Print plan and ffmpeg command without encoding.")
    args = parser.parse_args()

    if args.embed_subs:
        args.merge_srt = True

    try:
        input_paths, manifest = resolve_inputs(args)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if not input_paths:
        print("Error: No input parts specified.", file=sys.stderr)
        return 1

    has_ffmpeg = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
    if not has_ffmpeg and not args.dry_run:
        print(
            "Error: ffmpeg and ffprobe are required for stitching.\n"
            "Install on Ubuntu/Debian: sudo apt-get update && sudo apt-get install -y ffmpeg\n"
            "Install on macOS:         brew install ffmpeg",
            file=sys.stderr,
        )
        return 1

    if args.mode == "fast" and args.crossfade > 0:
        print("Warning: --crossfade requires --mode normalize; ignoring crossfade in fast mode.")
        args.crossfade = 0.0

    probes: List[Dict[str, Any]] = []
    manifest_parts = manifest.get("parts", []) if manifest else []
    for idx, p in enumerate(input_paths):
        if p.exists() and has_ffmpeg:
            probes.append(probe_media(p))
        elif args.dry_run and idx < len(manifest_parts):
            probes.append(
                {
                    "path": p,
                    "duration_sec": float(manifest_parts[idx].get("estimated_duration_sec", 600.0)),
                    "width": 1920,
                    "height": 1080,
                    "fps": 30.0,
                    "vcodec": "h264",
                    "has_audio": True,
                    "acodec": "aac",
                    "sample_rate": 48000,
                }
            )
        else:
            print(f"Error: Input file not found: {p}", file=sys.stderr)
            return 1

    # Clamp crossfade safely if any input clip is very short
    if args.crossfade > 0 and len(probes) > 1:
        min_dur = min(info["duration_sec"] for info in probes)
        safe_max_xf = round(max(0.0, min_dur / 2.5), 2)
        if args.crossfade > safe_max_xf:
            print(
                f"Warning: Clamping --crossfade from {args.crossfade}s to {safe_max_xf}s "
                f"(shortest input clip is {min_dur:.2f}s)."
            )
            args.crossfade = safe_max_xf

    if args.mode == "fast" and len(probes) > 1:
        sigs = {(x["width"], x["height"], round(x["fps"]), x["vcodec"], x["acodec"]) for x in probes}
        if len(sigs) > 1:
            print(
                "Warning: Input MP4 stream parameters differ across parts. "
                "Re-run with --mode normalize for guaranteed smooth stitching."
            )

    part_offsets, chapters, total_dur = compute_timeline(probes, manifest, args.crossfade)
    chapters_out = args.chapters_out or args.output.with_name(f"{args.output.stem}_chapters.txt")
    raw_lang = (manifest.get("language", "ko") if manifest else "ko").lower()
    lang_iso = ISO639_MAP.get(raw_lang, "und")

    print("=== Stitch Pre-Flight Summary ===")
    for idx, info in enumerate(probes):
        print(
            f"  Part {idx + 1:02d}: {info['path'].name} | "
            f"{info['width']}x{info['height']}@{info['fps']}fps | "
            f"dur={format_youtube_ts(info['duration_sec'])} | start={format_youtube_ts(part_offsets[idx])}"
        )
    print(f"  Final Duration: {format_youtube_ts(total_dur)} | Mode: {args.mode}")

    yt_chapter_lines = [f"{format_youtube_ts(ts)} {title}" for ts, title in chapters]
    print("\n=== Computed YouTube Chapters ===")
    for ln in yt_chapter_lines:
        print(f"  {ln}")

    # Merge SRT / VTT before ffmpeg so --embed-subs can mux soft subtitles in one pass
    merged_srt_path: Optional[Path] = None
    if args.merge_srt:
        sub_entries = [(find_subtitle_for_video(info["path"]), part_offsets[i]) for i, info in enumerate(probes)]
        out_srt = args.output.with_suffix(".srt")
        out_vtt = args.output.with_suffix(".vtt")
        cue_count = merge_subtitle_files(sub_entries, out_srt, out_vtt)
        if cue_count > 0:
            merged_srt_path = out_srt
            print(f"\nMerged {cue_count} subtitle cues -> {out_srt} & {out_vtt}")
        else:
            print("\nNote: --merge-srt enabled, no matching .srt/.vtt files found next to inputs.")

    width_s, height_s = args.resolution.lower().split("x", 1)
    width, height = int(width_s), int(height_s)

    with tempfile.TemporaryDirectory(prefix="vids_stitch_") as tmpdir:
        tmp = Path(tmpdir)
        meta_file = tmp / "chapters.ffmetadata"
        meta_file.write_text(build_ffmetadata(chapters, total_dur), encoding="utf-8")

        embed_sub = merged_srt_path if args.embed_subs else None

        if args.mode == "fast":
            all_h264 = all(info["vcodec"] == "h264" for info in probes)
            all_have_audio = all(info["has_audio"] for info in probes)
            if not args.dry_run and all_h264 and len(probes) > 1:
                # Bulletproof lossless H.264 join via MPEG-TS Annex-B bitstream + clean audio concat
                ts_paths: List[str] = []
                for idx, info in enumerate(probes, start=1):
                    ts_p = tmp / f"v_{idx:02d}.ts"
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-v", "error",
                            "-i", str(info["path"]),
                            "-c:v", "copy", "-an",
                            "-bsf:v", "h264_mp4toannexb",
                            "-f", "mpegts", str(ts_p),
                        ],
                        check=True,
                    )
                    ts_paths.append(str(ts_p))
                clean_vid = tmp / "clean_video.mp4"
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-v", "error",
                        "-i", "concat:" + "|".join(ts_paths),
                        "-c:v", "copy", str(clean_vid),
                    ],
                    check=True,
                )
                cmd = ["ffmpeg", "-y", "-i", str(clean_vid)]
                if all_have_audio:
                    for info in probes:
                        cmd.extend(["-i", str(info["path"])])
                    meta_idx = len(probes) + 1
                else:
                    meta_idx = 1
                cmd.extend(["-i", str(meta_file)])
                sub_idx = None
                if embed_sub:
                    sub_idx = meta_idx + 1
                    cmd.extend(["-i", str(embed_sub)])
                if all_have_audio:
                    a_in = "".join(f"[{i}:a]" for i in range(1, len(probes) + 1))
                    cmd.extend(
                        [
                            "-filter_complex",
                            f"{a_in}concat=n={len(probes)}:v=0:a=1,aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo[aout]",
                            "-map", "0:v", "-map", "[aout]",
                        ]
                    )
                else:
                    cmd.extend(["-map", "0:v"])
                if sub_idx is not None:
                    cmd.extend(["-map", f"{sub_idx}:s:0"])
                cmd.extend(["-map_metadata", str(meta_idx), "-map_chapters", str(meta_idx), "-c:v", "copy"])
                if all_have_audio:
                    cmd.extend(["-c:a", "aac", "-b:a", "192k"])
                if sub_idx is not None:
                    cmd.extend(["-c:s", "mov_text", "-metadata:s:s:0", f"language={lang_iso}"])
                cmd.extend(["-movflags", "+faststart", str(args.output)])
            else:
                concat_file = tmp / "concat.txt"
                concat_lines = [
                    f"file '{str(info['path'].resolve()).replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'"
                    for info in probes
                ]
                concat_file.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
                cmd = [
                    "ffmpeg",
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(concat_file),
                    "-i",
                    str(meta_file),
                ]
                if embed_sub:
                    cmd.extend(["-i", str(embed_sub)])
                cmd.extend(["-map", "0:v", "-map", "0:a?"])
                if embed_sub:
                    cmd.extend(["-map", "2:s:0"])
                cmd.extend(["-map_metadata", "1", "-map_chapters", "1", "-c:v", "copy", "-c:a", "copy"])
                if embed_sub:
                    cmd.extend(["-c:s", "mov_text", "-metadata:s:s:0", f"language={lang_iso}"])
                cmd.extend(["-movflags", "+faststart", str(args.output)])
        else:
            cmd = build_normalize_command(
                probes=probes,
                meta_file=meta_file,
                sub_file=embed_sub,
                lang_iso=lang_iso,
                output_path=args.output,
                width=width,
                height=height,
                fps=args.fps,
                crf=args.crf,
                loudnorm=not args.no_loudnorm,
                crossfade=args.crossfade,
            )

        if args.dry_run:
            print("\n=== Dry-Run FFmpeg Command ===")
            print(" ".join(cmd))
            return 0

        args.output.parent.mkdir(parents=True, exist_ok=True)
        print("\nRunning ffmpeg mastering pipeline...")
        subprocess.run(cmd, check=True)

    chapters_out.write_text("\n".join(yt_chapter_lines) + "\n", encoding="utf-8")
    print(f"Saved YouTube chapters to: {chapters_out}")
    print(f"Done! Master video written to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
