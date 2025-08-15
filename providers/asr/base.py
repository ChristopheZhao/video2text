from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Protocol


@dataclass
class Segment:
    index: int
    start: float
    end: float
    text: str
    speaker: Optional[str] = None
    channel: Optional[int] = None


@dataclass
class TranscriptionResult:
    segments: List[Segment]
    meta: dict


class ASRProvider(Protocol):
    def submit(self, audio_url: str, options: dict) -> str:
        """Submit an async transcription task and return task_id."""

    def poll(self, task_id: str) -> dict:
        """Return task status/progress dict."""

    def get_result(self, task_id: str) -> TranscriptionResult:
        """Fetch final result, raise if not completed."""

    def transcribe_from_url(self, audio_url: str, options: dict) -> TranscriptionResult:
        """Syntactic sugar: submit + poll + get_result."""


