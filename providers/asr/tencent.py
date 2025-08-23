from __future__ import annotations

import time
from typing import List

try:
    from tencentcloud.asr.v20190614 import asr_client, models  # type: ignore
    from tencentcloud.common import credential  # type: ignore
    TENCENT_AVAILABLE = True
except ImportError:
    TENCENT_AVAILABLE = False
    asr_client = None
    models = None
    credential = None

from .base import ASRProvider, Segment, TranscriptionResult


class TencentASR(ASRProvider):
    """Tencent Cloud ASR: CreateRecTask + DescribeTaskStatus.

    Requires environment credentials passed in by caller when constructing.
    """

    def __init__(self, secret_id: str, secret_key: str, region: str = "ap-guangzhou") -> None:
        if not TENCENT_AVAILABLE:
            raise ImportError("tencentcloud-sdk-python is not installed. Please install it to use Tencent ASR.")
        cred = credential.Credential(secret_id, secret_key)
        self._client = asr_client.AsrClient(cred, region)

    def submit(self, audio_url: str, options: dict) -> str:
        req = models.CreateRecTaskRequest()
        # EngineModelType examples: 16k_zh, 16k_zh_video, 16k_zh-PY, etc.
        engine = options.get("engine_model_type", "16k_zh")
        diar = 1 if options.get("diarization", False) else 0
        req.EngineModelType = engine
        req.ChannelNum = int(options.get("channel_num", 1))
        req.ResTextFormat = int(options.get("res_text_format", 1))  # 1: JSON result
        req.SourceType = 0  # 0: URL
        req.Url = audio_url
        req.SpeakerDiarization = diar
        # Optional filters
        if "filter_dirty" in options:
            req.FilterDirty = int(bool(options["filter_dirty"]))
        if "filter_modal" in options:
            req.FilterModal = int(bool(options["filter_modal"]))
        if "filter_punc" in options:
            req.FilterPunc = int(bool(options["filter_punc"]))

        resp = self._client.CreateRecTask(req)
        task_id = str(resp.Data.TaskId)
        return task_id

    def poll(self, task_id: str) -> dict:
        req = models.DescribeTaskStatusRequest()
        req.TaskId = int(task_id)
        resp = self._client.DescribeTaskStatus(req)
        # Convert to dict-like
        return {
            "Status": resp.Data.Status,  # 0 waiting, 1 success, 2 failed, 3 processing
            "StatusStr": resp.Data.StatusStr,
            "Result": resp.Data.Result,
            "ResultDetail": [r.__dict__ for r in (resp.Data.ResultDetail or [])],
        }

    def _convert_segments(self, result_detail: List[dict]) -> List[Segment]:
        segments: List[Segment] = []
        idx = 1
        for item in result_detail:
            # Fields: FinalSentence, StartMs, EndMs, SpeakerId
            text = item.get("FinalSentence") or item.get("Sentence", "")
            start_ms = item.get("StartMs", 0)
            end_ms = item.get("EndMs", 0)
            speaker = item.get("SpeakerId")
            segments.append(
                Segment(
                    index=idx,
                    start=float(start_ms) / 1000.0,
                    end=float(end_ms) / 1000.0,
                    text=text,
                    speaker=(str(speaker) if speaker is not None else None),
                )
            )
            idx += 1
        return segments

    def get_result(self, task_id: str) -> TranscriptionResult:
        info = self.poll(task_id)
        status = info.get("Status")
        if status != 1:
            raise RuntimeError(f"Task not completed, status={status}, info={info.get('StatusStr')}")
        detail = info.get("ResultDetail") or []
        segments = self._convert_segments(detail)
        meta = {
            "provider": "tencent",
            "task_id": task_id,
            "language": "zh",
            "diarization": any(s.speaker for s in segments),
        }
        return TranscriptionResult(segments=segments, meta=meta)

    def transcribe_from_url(self, audio_url: str, options: dict) -> TranscriptionResult:
        task_id = self.submit(audio_url, options)
        poll_interval = options.get("poll_interval", 10)
        timeout = options.get("timeout", 3 * 3600)
        deadline = time.time() + timeout
        while time.time() < deadline:
            info = self.poll(task_id)
            status = info.get("Status")
            if status == 1:
                return self.get_result(task_id)
            if status == 2:
                raise RuntimeError(f"Tencent task failed: {info}")
            time.sleep(poll_interval)
        raise TimeoutError(f"Tencent task timeout after {timeout}s, task_id={task_id}")


