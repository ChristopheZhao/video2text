from __future__ import annotations

import json
from pathlib import Path
from typing import List

from providers.asr.base import Segment


def write_txt(segments: List[Segment], path: Path) -> None:
    text = "\n".join(s.text for s in segments if s.text)
    path.write_text(text, encoding="utf-8")


def format_srt_timestamp(seconds: float) -> str:
    millis = int(round(seconds * 1000.0))
    hours = millis // 3_600_000
    millis %= 3_600_000
    minutes = millis // 60_000
    millis %= 60_000
    secs = millis // 1000
    ms = millis % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def write_srt(segments: List[Segment], path: Path, max_chars_per_line: int = 42) -> None:
    lines: List[str] = []
    for s in segments:
        start = format_srt_timestamp(s.start)
        end = format_srt_timestamp(s.end)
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


def write_json(segments: List[Segment], meta: dict, path: Path) -> None:
    payload = {
        "meta": meta,
        "segments": [
            {
                "index": s.index,
                "start": s.start,
                "end": s.end,
                "text": s.text,
                **({"speaker": s.speaker} if s.speaker is not None else {}),
                **({"channel": s.channel} if s.channel is not None else {}),
            }
            for s in segments
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


