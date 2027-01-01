#!/usr/bin/env python3
"""
Google Vids Multi-Part MP4 Stitcher & Post-Processor.

Joins multiple exported Google Vids MP4 parts into a single long-form master MP4
with uniform resolution/fps, EBU R128 loudness normalization (-14 LUFS),
optional crossfade transitions, embedded MP4 chapters, YouTube chapters file,
and offset-adjusted SRT subtitle merging.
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


def format_youtube_ts(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def parse_srt_ts(ts: str) -> float:
    m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)", ts.strip())
    if not m:
        raise ValueError(f"Invalid SRT timestamp: {ts}")
    h, mi, s, ms = map(int, m.groups())
    return h * 3600 + mi * 60 + s + ms / 1000.0


def merge_srt_files(srt_entries: List[Tuple[Path, float]], out_srt: Path) -> int:
    """Merge per-part SRT files shifted by exact cumulative offsets."""
    merged_blocks: List[str] = []
    cue_index = 1
    ts_pattern = re.compile(
        r"^(\d{1,2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[,.]\d{3})(.*)$"
    )

    for srt_path, offset_sec in srt_entries:
        if not srt_path or not srt_path.exists():
            continue
        content = srt_path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()
        if not content:
            continue
        blocks = re.split(r"\n{2,}", content)
        for blk in blocks:
            lines = [ln for ln in blk.split("\n") if ln.strip() != ""]
            if not lines:
                continue
            ts_line_idx = 1 if len(lines) >= 2 and lines[0].strip().isdigit() else 0
            if ts_line_idx >= len(lines):
                continue
            m = ts_pattern.match(lines[ts_line_idx].strip())
            if not m:
                continue
            start_s = parse_srt_ts(m.group(1)) + offset_sec
            end_s = parse_srt_ts(m.group(2)) + offset_sec
            suffix = m.group(3)
            body = lines[ts_line_idx + 1 :]
            if not body:
                continue
            merged_blocks.append(
                f"{cue_index}\n{format_srt_ts(start_s)} --> {format_srt_ts(end_s)}{suffix}\n"
                + "\n".join(body)
            )
            cue_index += 1

    if merged_blocks:
        out_srt.write_text("\n\n".join(merged_blocks) + "\n", encoding="utf-8")
    return cue_index - 1


def probe_media(path: Path) -> Dict[str, Any]:
    """Probe MP4 metadata using ffprobe."""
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


def resolve_inputs(
    args: argparse.Namespace,
) -> Tuple[List[Path], Optional[Dict[str, Any]]]:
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
    """Compute exact part start offsets, chapters, and total final duration."""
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

    return part_offsets, chapters, cursor


def build_normalize_command(
    probes: List[Dict[str, Any]],
    meta_file: Path,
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
            a_chain = (
                f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"asetpts=PTS-STARTPTS"
            )
            if loudnorm:
                a_chain += ",loudnorm=I=-14:TP=-1.5:LRA=11"
            filters.append(f"{a_chain}[{a_lbl}]")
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
            "-map_metadata",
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
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    )
    return cmd


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Stitch exported Google Vids MP4 parts into one master long-form video."
    )
    parser.add_argument("--inputs", nargs="+", help="Ordered list of exported MP4 files.")
    parser.add_argument("--manifest", type=Path, help="parts_manifest.json generated by plan_budget.py.")
    parser.add_argument("--input-dir", type=Path, help="Directory containing part_XX.mp4 files (used with --manifest).")
    parser.add_argument("--output", type=Path, required=True, help="Output master MP4 path.")
    parser.add_argument("--mode", choices=["normalize", "fast"], default="normalize")
    parser.add_argument("--resolution", default="1920x1080", help="Target WxH in normalize mode.")
    parser.add_argument("--fps", type=int, default=30, help="Target FPS in normalize mode.")
    parser.add_argument("--crf", type=int, default=18, help="H.264 CRF quality (lower=better, 18 default).")
    parser.add_argument("--no-loudnorm", action="store_true", help="Disable EBU R128 loudness normalization.")
    parser.add_argument("--crossfade", type=float, default=0.0, help="Crossfade seconds between parts (normalize mode).")
    parser.add_argument("--merge-srt", action="store_true", help="Auto-merge matching part_XX.srt subtitle files.")
    parser.add_argument("--chapters-out", type=Path, help="Path to write YouTube chapter timestamps.")
    parser.add_argument("--dry-run", action="store_true", help="Print plan and ffmpeg command without encoding.")
    args = parser.parse_args()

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

    # Probe real files, or fall back to manifest estimates in --dry-run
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

    # Check stream compatibility in fast mode
    if args.mode == "fast" and len(probes) > 1:
        sigs = {(x["width"], x["height"], round(x["fps"]), x["vcodec"], x["acodec"]) for x in probes}
        if len(sigs) > 1:
            print(
                "Warning: Input MP4 stream parameters differ across parts. "
                "Stream-copy (--mode fast) may cause audio desync or glitchy joins; "
                "re-run with --mode normalize for guaranteed smooth stitching."
            )

    part_offsets, chapters, total_dur = compute_timeline(probes, manifest, args.crossfade)
    chapters_out = args.chapters_out or args.output.with_name(f"{args.output.stem}_chapters.txt")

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

    width_s, height_s = args.resolution.lower().split("x", 1)
    width, height = int(width_s), int(height_s)

    with tempfile.TemporaryDirectory(prefix="vids_stitch_") as tmpdir:
        tmp = Path(tmpdir)
        meta_file = tmp / "chapters.ffmetadata"
        meta_file.write_text(build_ffmetadata(chapters, total_dur), encoding="utf-8")

        if args.mode == "fast":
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
                "-map",
                "0",
                "-map_metadata",
                "1",
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(args.output),
            ]
        else:
            cmd = build_normalize_command(
                probes=probes,
                meta_file=meta_file,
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
            if args.merge_srt:
                srt_entries = [(info["path"].with_suffix(".srt"), part_offsets[i]) for i, info in enumerate(probes)]
                existing_srts = [(p, o) for p, o in srt_entries if p.exists()]
                if existing_srts:
                    out_srt = args.output.with_suffix(".srt")
                    cues = merge_srt_files(existing_srts, out_srt)
                    print(f"Dry-run merged {cues} SRT cues into {out_srt}")
            return 0

        args.output.parent.mkdir(parents=True, exist_ok=True)
        print("\nRunning ffmpeg...")
        subprocess.run(cmd, check=True)

    chapters_out.write_text("\n".join(yt_chapter_lines) + "\n", encoding="utf-8")
    print(f"Saved YouTube chapters to: {chapters_out}")

    if args.merge_srt:
        srt_entries = [(info["path"].with_suffix(".srt"), part_offsets[i]) for i, info in enumerate(probes)]
        out_srt = args.output.with_suffix(".srt")
        cue_count = merge_srt_files(srt_entries, out_srt)
        if cue_count > 0:
            print(f"Merged {cue_count} SRT subtitle cues to: {out_srt}")
        else:
            print("Note: --merge-srt requested, but no matching .srt files were found next to inputs.")

    print(f"Done! Master video written to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
