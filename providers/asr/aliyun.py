from __future__ import annotations

import json
import time
from typing import List

import requests

from .base import ASRProvider, Segment, TranscriptionResult


class AliyunASR(ASRProvider):
    """Aliyun NLS FileTrans minimal client using public REST endpoint.

    Notes:
      - This example uses the FileTrans public demo/token workflow documented by Aliyun.
        In production, prefer official SDK/signature. Here we assume you already have
        an appKey and an access token, and you provide them via options/env.
      - Aliyun does not provide automatic speaker diarization for mixed single-channel.
        For dual-channel recordings, you can process channels separately.
    """

    def __init__(self, app_key: str, access_token: str, endpoint: str = "https://nls-filetrans.cn-shanghai.aliyuncs.com") -> None:
        self._app_key = app_key
        self._access_token = access_token
        self._endpoint = endpoint.rstrip("/")

    def submit(self, audio_url: str, options: dict) -> str:
        url = f"{self._endpoint}/fileTrans/createTask"
        payload = {
            "appkey": self._app_key,
            "file_link": audio_url,
            "version": "4.0",
            # Common useful options
            "enable_punctuation_prediction": True,
            "enable_inverse_text_normalization": True,
            # Format hints
            **({"format": options.get("format")} if options.get("format") else {}),
            **({"sample_rate": options.get("rate")} if options.get("rate") else {}),
        }
        headers = {"X-NLS-Token": self._access_token}
        r = requests.post(url, json=payload, headers=headers, timeout=30)
        r.raise_for_status()
        data = r.json()
        if data.get("StatusText") != "SUCCESS":
            raise RuntimeError(f"Aliyun createTask error: {data}")
        return data["TaskId"]

    def poll(self, task_id: str) -> dict:
        url = f"{self._endpoint}/fileTrans/getTaskResult?taskId={task_id}"
        headers = {"X-NLS-Token": self._access_token}
        r = requests.get(url, headers=headers, timeout=30)
        r.raise_for_status()
        data = r.json()
        return data

    def _convert_segments(self, raw_result: List[dict]) -> List[Segment]:
        segments: List[Segment] = []
        idx = 1
        for item in raw_result:
            # Aliyun 4.0 result example: { "BeginTime": 0, "EndTime": 860, "Text": "..." } (ms)
            text = item.get("Text", "")
            start_ms = item.get("BeginTime", 0)
            end_ms = item.get("EndTime", 0)
            segments.append(
                Segment(
                    index=idx,
                    start=float(start_ms) / 1000.0,
                    end=float(end_ms) / 1000.0,
                    text=text,
                )
            )
            idx += 1
        return segments

    def get_result(self, task_id: str) -> TranscriptionResult:
        data = self.poll(task_id)
        status = data.get("StatusText")
        if status != "SUCCESS":
            raise RuntimeError(f"Aliyun task not completed or failed: {data}")
        result = data.get("Result", {})
        sentences = result.get("Sentences") or result.get("SentencesText", []) or []
        segments = self._convert_segments(sentences)
        meta = {
            "provider": "aliyun",
            "task_id": task_id,
            "language": "zh",
            "diarization": False,
        }
        return TranscriptionResult(segments=segments, meta=meta)

    def transcribe_from_url(self, audio_url: str, options: dict) -> TranscriptionResult:
        task_id = self.submit(audio_url, options)
        poll_interval = options.get("poll_interval", 10)
        timeout = options.get("timeout", 3 * 3600)
        deadline = time.time() + timeout
        while time.time() < deadline:
            info = self.poll(task_id)
            status = info.get("StatusText")
            if status == "SUCCESS":
                return self.get_result(task_id)
            if status in ("FAILURE", "TIMEOUT"):
                raise RuntimeError(f"Aliyun task failed: {info}")
            time.sleep(poll_interval)
        raise TimeoutError(f"Aliyun task timeout after {timeout}s, task_id={task_id}")


