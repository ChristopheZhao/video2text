"""
Offline speech-to-text transcription for long audio files using faster-whisper.

- Handles long audio (>40 minutes) with VAD filtering and beam search
- Accepts common formats (mp3/wav/aac/m4a/flac); ffmpeg is required under the hood
- Outputs three artifacts by default: .txt, .srt, .json (with segments)

Install deps:
  pip install faster-whisper imageio-ffmpeg

Notes:
- For best accuracy/performance on Chinese, try model sizes: medium / large-v3
- CPU is supported (slower). On CUDA, we use float16; on CPU, we use int8 for speed
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple


def detect_device() -> Tuple[str, str]:
    """Detect the preferred device and compute_type for faster-whisper.

    Returns (device, compute_type)
    """
    try:
        import torch  # type: ignore

        if torch.cuda.is_available():
            return "cuda", "float16"
        # MPS not supported by faster-whisper; fall back to CPU
        return "cpu", "int8"
    except Exception:
        return "cpu", "int8"


def ensure_ffmpeg_in_path_if_available() -> None:
    """Try to make imageio-ffmpeg's binary discoverable if system ffmpeg is missing.

    This increases the chance that faster-whisper can decode non-wav formats.
    """
    try:
        import shutil
        if shutil.which("ffmpeg"):
            return
        import imageio_ffmpeg  # type: ignore
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        # Prepend directory of the executable to PATH so subprocess can find it
        bin_dir = str(Path(ffmpeg_exe).parent)
        os.environ["PATH"] = bin_dir + os.pathsep + os.environ.get("PATH", "")
    except Exception:
        # Silently ignore; user can still feed WAV which does not require external ffmpeg
        pass


def format_srt_timestamp(seconds: float) -> str:
    millis = int(round(seconds * 1000.0))
    hours = millis // 3_600_000
    millis %= 3_600_000
    minutes = millis // 60_000
    millis %= 60_000
    secs = millis // 1000
    ms = millis % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


@dataclass
class Segment:
    index: int
    start: float
    end: float
    text: str


def transcribe(
    audio_path: Path,
    model_size: str,
    language: Optional[str],
    beam_size: int,
    vad_filter: bool,
    device: Optional[str] = None,
    compute_type: Optional[str] = None,
) -> Tuple[List[Segment], dict]:
    """Run offline transcription and return segments and metadata.

    The returned metadata is the info dict from faster-whisper with extra fields.
    """
    from faster_whisper import WhisperModel  # lazy import to avoid startup cost

    if device is None or compute_type is None:
        auto_device, auto_compute = detect_device()
        device = device or auto_device
        compute_type = compute_type or auto_compute

    # Try to ensure ffmpeg is discoverable for non-wav inputs
    ensure_ffmpeg_in_path_if_available()

    model = WhisperModel(model_size, device=device, compute_type=compute_type)

    segments_iter, info = model.transcribe(
        str(audio_path),
        language=language,
        beam_size=beam_size,
        vad_filter=vad_filter,
        without_timestamps=False,
    )

    segments: List[Segment] = []
    for i, seg in enumerate(segments_iter, start=1):
        text = (seg.text or "").strip()
        segments.append(Segment(index=i, start=seg.start, end=seg.end, text=text))

    meta = {
        "language": info.language,
        "duration": info.duration,
        "device": device,
        "compute_type": compute_type,
        "model_size": model_size,
    }
    return segments, meta


def write_txt(segments: List[Segment], path: Path) -> None:
    text = "\n".join(s.text for s in segments if s.text)
    path.write_text(text, encoding="utf-8")


def write_json(segments: List[Segment], meta: dict, path: Path) -> None:
    payload = {
        "meta": meta,
        "segments": [
            {"index": s.index, "start": s.start, "end": s.end, "text": s.text}
            for s in segments
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_srt(segments: List[Segment], path: Path, max_chars_per_line: int = 42) -> None:
    lines: List[str] = []
    for s in segments:
        start = format_srt_timestamp(s.start)
        end = format_srt_timestamp(s.end)
        # naive line wrapping by characters
        text = s.text
        wrapped: List[str] = []
        while text:
            wrapped.append(text[:max_chars_per_line])
            text = text[max_chars_per_line:]
        if not wrapped:
            wrapped = [""]
        lines.append(str(s.index))
        lines.append(f"{start} --> {end}")
        lines.extend(wrapped)
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Offline transcription with faster-whisper")
    p.add_argument("input", type=Path, help="Path to input audio (mp3/wav/aac/m4a/flac)")
    p.add_argument(
        "--model",
        dest="model_size",
        default="medium",
        help="Model size or local path (e.g., base, small, medium, large-v3)",
    )
    p.add_argument(
        "--language",
        default="zh",
        help="Language code (e.g., zh, en). None for auto-detect.",
    )
    p.add_argument("--beam-size", type=int, default=5, help="Beam size for decoding")
    p.add_argument(
        "--no-vad",
        action="store_true",
        help="Disable VAD filter (not recommended for very long audio)",
    )
    p.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output file prefix. Default: alongside input, using input stem.",
    )
    p.add_argument("--max-chars-per-line", type=int, default=42, help="SRT wrap width")
    p.add_argument(
        "--device",
        choices=["cpu", "cuda"],
        default=None,
        help="Force device (default: auto)",
    )
    p.add_argument(
        "--compute-type",
        choices=["int8", "int8_float16", "int8_float32", "float16", "float32"],
        default=None,
        help="Force compute_type (default: auto)",
    )
    return p


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()

    input_path: Path = args.input
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    output_prefix: Path
    if args.output is None:
        output_prefix = input_path.with_suffix("")
    else:
        if args.output.suffix:
            # treat as full file path with extension removed to become prefix
            output_prefix = args.output.with_suffix("")
        else:
            output_prefix = args.output

    try:
        segments, meta = transcribe(
            audio_path=input_path,
            model_size=args.model_size,
            language=(None if args.language in (None, "", "auto") else args.language),
            beam_size=args.beam_size,
            vad_filter=not args.no_vad,
            device=args.device,
            compute_type=args.compute_type,
        )
    except Exception as e:
        # Provide a helpful hint for common decoding issues
        if input_path.suffix.lower() != ".wav":
            raise RuntimeError(
                f"Transcription failed: {e}\n"
                "Hint: Convert your audio to 16kHz mono PCM WAV first using extract_audio.py,\n"
                "      e.g., python extract_audio.py <video> output.wav --format wav"
            ) from e
        raise

    txt_path = output_prefix.with_suffix(".txt")
    srt_path = output_prefix.with_suffix(".srt")
    json_path = output_prefix.with_suffix(".json")

    write_txt(segments, txt_path)
    write_srt(segments, srt_path, max_chars_per_line=args.max_chars_per_line)
    write_json(segments, meta, json_path)

    print(f"Saved: {txt_path}")
    print(f"Saved: {srt_path}")
    print(f"Saved: {json_path}")


if __name__ == "__main__":
    main()
