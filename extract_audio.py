"""
Extract audio from a video file and save it as an audio file.

Features:
- Support output formats: mp3, wav, aac, m4a, flac
- Optional clip range: --start, --end (in seconds or HH:MM:SS)
- Custom bitrate for compressed formats (e.g., mp3, aac, m4a)
- Safe overwrite handling

Dependencies:
  pip install moviepy imageio-ffmpeg

Note:
- moviepy will use ffmpeg under the hood. imageio-ffmpeg can auto-provide ffmpeg on first use.
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
import re
import sys
from pathlib import Path
from typing import Optional, Tuple


def parse_time_to_seconds(value: Optional[str]) -> Optional[float]:
    """Parse a time string (seconds or HH:MM:SS[.ms]) into seconds as float."""
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    # Try simple float seconds first
    try:
        return float(value)
    except ValueError:
        pass

    # Parse HH:MM:SS(.ms)
    parts = value.split(":")
    if not 1 <= len(parts) <= 3:
        raise argparse.ArgumentTypeError(
            f"Invalid time format: {value}. Use seconds or HH:MM:SS[.ms]."
        )
    parts = [float(p) for p in parts]
    while len(parts) < 3:
        parts.insert(0, 0.0)
    hours, minutes, seconds = parts
    return hours * 3600.0 + minutes * 60.0 + seconds


@dataclass
class OutputSpec:
    path: Path
    codec: Optional[str]
    bitrate: Optional[str]
    fps: Optional[int]


def normalize_windows_path_for_wsl(path_like: Path) -> Path:
    """Convert a Windows-style path (e.g., C:\\Users\\...) to WSL (/mnt/c/...) if applicable.

    Only converts when:
    - Running on a POSIX system (e.g., WSL/Linux), and
    - The string looks like a Windows drive path, and
    - The path does not already exist as-is.
    """
    raw = str(path_like)
    if os.name == "posix" and re.match(r"^[A-Za-z]:\\", raw) and not Path(raw).exists():
        drive_letter = raw[0].lower()
        converted = "/mnt/" + drive_letter + "/" + raw[3:].replace("\\", "/")
        return Path(converted)
    return path_like


def determine_output_spec(
    input_video: Path,
    output_path: Optional[Path],
    fmt: Optional[str],
    bitrate: Optional[str],
) -> OutputSpec:
    ext_codec_map = {
        "mp3": ("libmp3lame", bitrate or "192k", None),
        "wav": ("pcm_s16le", None, 44100),
        "aac": ("aac", bitrate or "192k", None),
        "m4a": ("aac", bitrate or "192k", None),
        "flac": ("flac", None, 44100),
    }

    if output_path is not None and output_path.suffix:
        ext = output_path.suffix.lower().lstrip(".")
        if ext not in ext_codec_map:
            raise ValueError(
                f"Unsupported output extension: .{ext}. Choose from {list(ext_codec_map.keys())}."
            )
        codec, btr, fps = ext_codec_map[ext]
        return OutputSpec(path=output_path, codec=codec, bitrate=btr, fps=fps)

    # Determine extension based on fmt or default to mp3
    chosen_fmt = (fmt or "mp3").lower()
    if chosen_fmt not in ext_codec_map:
        raise ValueError(
            f"Unsupported format: {chosen_fmt}. Choose from {list(ext_codec_map.keys())}."
        )

    codec, btr, fps = ext_codec_map[chosen_fmt]
    if output_path is None:
        output_path = input_video.with_suffix(f".{chosen_fmt}")
    elif not output_path.suffix:
        output_path = output_path.with_suffix(f".{chosen_fmt}")

    return OutputSpec(path=output_path, codec=codec, bitrate=btr, fps=fps)


def extract_audio(
    input_video_path: Path,
    output_audio_path: Optional[Path],
    fmt: Optional[str],
    start_time: Optional[float],
    end_time: Optional[float],
    bitrate: Optional[str],
    overwrite: bool,
) -> Path:
    # MoviePy import compatibility across versions
    try:
        from moviepy import VideoFileClip  # MoviePy >= 2.0
    except Exception:
        try:
            # Some 2.x/edge cases or direct module path
            from moviepy.video.io.VideoFileClip import VideoFileClip  # type: ignore
        except Exception as exc1:
            try:
                # MoviePy < 2.0
                from moviepy.editor import VideoFileClip  # type: ignore
            except Exception as exc2:
                raise RuntimeError(
                    "moviepy is required and could not be imported in a compatible way. "
                    "Install/upgrade with: pip install -U moviepy imageio-ffmpeg"
                ) from exc2

    if not input_video_path.exists():
        raise FileNotFoundError(f"Input video not found: {input_video_path}")

    out_spec = determine_output_spec(input_video_path, output_audio_path, fmt, bitrate)

    if out_spec.path.exists() and not overwrite:
        raise FileExistsError(
            f"Output file already exists: {out_spec.path}. Use --overwrite to replace it."
        )

    # Ensure output directory exists
    if out_spec.path.parent and not out_spec.path.parent.exists():
        out_spec.path.parent.mkdir(parents=True, exist_ok=True)

    video_clip = None
    audio_clip = None
    try:
        video_clip = VideoFileClip(str(input_video_path))

        # Apply subclip if requested
        if start_time is not None or end_time is not None:
            s = start_time or 0
            e = end_time if end_time is not None else video_clip.duration
            if e <= s:
                raise ValueError("end time must be greater than start time")
            sub = video_clip.subclip(s, e)
        else:
            sub = video_clip

        if sub.audio is None:
            raise ValueError("No audio track found in the input video")

        audio_clip = sub.audio

        write_kwargs = {}
        if out_spec.codec:
            write_kwargs["codec"] = out_spec.codec
        if out_spec.bitrate:
            write_kwargs["bitrate"] = out_spec.bitrate
        if out_spec.fps:
            write_kwargs["fps"] = out_spec.fps

        audio_clip.write_audiofile(str(out_spec.path), **write_kwargs)
        return out_spec.path
    finally:
        # Explicitly close to avoid Windows file locks
        if audio_clip is not None:
            try:
                audio_clip.close()
            except Exception:
                pass
        if video_clip is not None:
            try:
                video_clip.close()
            except Exception:
                pass


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extract audio from a video file and save as an audio file.",
    )
    parser.add_argument(
        "input",
        type=Path,
        help="Path to input video file",
    )
    parser.add_argument(
        "output",
        nargs="?",
        type=Path,
        default=None,
        help=(
            "Optional output audio path. If omitted, use the video name with the chosen format. "
            "You may omit extension if using --format."
        ),
    )
    parser.add_argument(
        "--format",
        dest="fmt",
        choices=["mp3", "wav", "aac", "m4a", "flac"],
        default=None,
        help="Output format (default: mp3)",
    )
    parser.add_argument(
        "--start",
        type=parse_time_to_seconds,
        default=None,
        help="Start time (seconds or HH:MM:SS[.ms])",
    )
    parser.add_argument(
        "--end",
        type=parse_time_to_seconds,
        default=None,
        help="End time (seconds or HH:MM:SS[.ms])",
    )
    parser.add_argument(
        "--bitrate",
        type=str,
        default=None,
        help="Bitrate for compressed formats (e.g., 192k). Applies to mp3/aac/m4a.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite the output file if it exists",
    )
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()

    normalized_input = normalize_windows_path_for_wsl(args.input)

    output_path = extract_audio(
        input_video_path=normalized_input,
        output_audio_path=args.output,
        fmt=args.fmt,
        start_time=args.start,
        end_time=args.end,
        bitrate=args.bitrate,
        overwrite=args.overwrite,
    )
    print(f"Saved audio to: {output_path}")


if __name__ == "__main__":
    main()


