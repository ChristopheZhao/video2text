from __future__ import annotations

import time
from typing import List, Optional

import requests

from .base import ASRProvider, Segment, TranscriptionResult


class BaiduASR(ASRProvider):
    """Baidu long audio async transcription provider.

    Minimal implementation for: get access_token -> create task -> poll -> fetch result.
    Expects an HTTPS-accessible audio URL (e.g., OSS signed URL).
    """

    def __init__(self, api_key: str, secret_key: str) -> None:
        self._api_key = api_key
        self._secret_key = secret_key

    def _get_access_token(self) -> str:
        url = "https://aip.baidubce.com/oauth/2.0/token"
        params = {
            "grant_type": "client_credentials",
            "client_id": self._api_key,
            "client_secret": self._secret_key,
        }
        r = requests.post(url, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        return data["access_token"]

    def submit(self, audio_url: str, options: dict) -> str:
        print(f"[Baidu ASR] 🚀 开始创建转写任务...")
        print(f"[Baidu ASR] 📁 音频URL: {audio_url}")
        
        access_token = self._get_access_token()
        url = f"https://aip.baidubce.com/rpc/2.0/aasr/v1/create?access_token={access_token}"

        payload = {
            "speech_url": audio_url,
            # Language model: 80001=中文极速版, 80006=中文音视频字幕模型, 1737=英文模型
            "pid": options.get("pid", 80001),
            # Format is required parameter
            "format": options.get("format", "mp3"),
            # Rate is required parameter (固定值16000)
            "rate": options.get("rate", 16000),
            # Speaker diarization on/off (optional)
            **({"diarization": 1} if options.get("diarization", False) else {}),
            # Text smoothing (文本顺滑，只支持pid=80001或80006)
            **({"smooth_text": 1} if options.get("smooth_text", True) else {}),
            # Callback (optional)
            **({"callback": options["callback"]} if options.get("callback") else {}),
        }
        print(f"[Baidu ASR] 📋 请求参数: {payload}")
        
        print(f"[Baidu ASR] 📡 发送请求到百度API...")
        r = requests.post(url, json=payload, timeout=30)
        r.raise_for_status()
        data = r.json()
        print(f"[Baidu ASR] ✅ 收到响应: {data}")
        
        # Check for API errors (err_no field indicates error)
        if "err_no" in data and data.get("err_no") != 0:
            print(f"[Baidu ASR] ❌ API错误: {data}")
            raise RuntimeError(f"Baidu create task error: {data}")
        
        # Success case: task_status='Created' and task_id present
        if "task_id" in data:
            task_id = data["task_id"]
            print(f"[Baidu ASR] 🎯 任务创建成功! Task ID: {task_id}")
            return task_id
        
        # Unexpected response format
        print(f"[Baidu ASR] ⚠️ 意外的响应格式: {data}")
        raise RuntimeError(f"Unexpected Baidu API response: {data}")

    def poll(self, task_id: str) -> dict:
        print(f"[Baidu ASR] 🔍 轮询任务状态: {task_id}")
        
        access_token = self._get_access_token()
        url = f"https://aip.baidubce.com/rpc/2.0/aasr/v1/query?access_token={access_token}"
        r = requests.post(url, json={"task_ids": [task_id]}, timeout=30)
        r.raise_for_status()
        data = r.json()
        
        # Check for API errors (err_no field indicates error)
        if "err_no" in data and data.get("err_no") != 0:
            print(f"[Baidu ASR] ❌ 查询错误: {data}")
            raise RuntimeError(f"Baidu query error: {data}")
        
        # Success case: tasks_info present
        tasks = data.get("tasks_info", [])
        if not tasks:
            print(f"[Baidu ASR] ❌ 未找到任务: {task_id}")
            raise RuntimeError(f"Baidu query returned no tasks for id={task_id}")
        
        task_info = tasks[0]
        status = task_info.get("task_status", "Unknown")
        print(f"[Baidu ASR] 📊 任务状态: {status}")
        
        return task_info

    def _convert_segments(self, task_result: dict) -> List[Segment]:
        """Convert Baidu task_result into unified segments.

        Supports both formats documented by Baidu:
        - detailed_result: list of items with begin_time/end_time/res
        - result: list of dicts with result/start_time/end_time[/spk]
        - result: list of strings (fallback, no timestamps)
        """
        segments: List[Segment] = []
        idx = 1

        detailed = task_result.get("detailed_result")
        if isinstance(detailed, list) and detailed:
            for item in detailed:
                # begin_time/end_time are in ms; res could be list[str] or str
                start_ms = item.get("begin_time", 0)
                end_ms = item.get("end_time", 0)
                res = item.get("res")
                if isinstance(res, list):
                    text = "".join(res) if res else ""
                else:
                    text = str(res) if res is not None else ""
                speaker = None
                if "spk" in item:
                    speaker = str(item.get("spk"))
                elif "speaker" in item:
                    speaker = str(item.get("speaker"))
                segments.append(
                    Segment(
                        index=idx,
                        start=float(start_ms) / 1000.0,
                        end=float(end_ms) / 1000.0,
                        text=text,
                        speaker=speaker,
                    )
                )
                idx += 1
            return segments

        result = task_result.get("result")
        if isinstance(result, list) and result:
            # Case 1: list of dicts with timestamps
            if isinstance(result[0], dict):
                for item in result:
                    text_list = item.get("result", [])
                    text = text_list[0] if (isinstance(text_list, list) and text_list) else (str(text_list) if text_list else "")
                    start_ms = item.get("start_time", 0)
                    end_ms = item.get("end_time", 0)
                    speaker = None
                    if "spk" in item:
                        speaker = str(item.get("spk"))
                    elif "speaker" in item:
                        speaker = str(item.get("speaker"))
                    segments.append(
                        Segment(
                            index=idx,
                            start=float(start_ms) / 1000.0,
                            end=float(end_ms) / 1000.0,
                            text=text,
                            speaker=speaker,
                        )
                    )
                    idx += 1
                return segments
            # Case 2: list of strings, no timestamps available
            for text in result:
                segments.append(
                    Segment(index=idx, start=0.0, end=0.0, text=str(text) if text is not None else "")
                )
                idx += 1
            return segments

        # Fallback: nothing parsable
        return segments

    def get_result(self, task_id: str) -> TranscriptionResult:
        info = self.poll(task_id)
        status = info.get("task_status")
        # Success when status == 9 (int) or "Success" (str)
        is_success = (status == 9) or (isinstance(status, str) and status.lower() == "success")
        if not is_success:
            raise RuntimeError(f"Task not completed, status={status}")
        result = info.get("task_result", {})
        segments = self._convert_segments(result)
        meta = {
            "provider": "baidu",
            "task_id": task_id,
            "language": "zh",
            "diarization": any(s.speaker for s in segments),
        }
        return TranscriptionResult(segments=segments, meta=meta)

    def transcribe_from_url(self, audio_url: str, options: dict) -> TranscriptionResult:
        print(f"[Baidu ASR] 🎬 开始音频转写流程")
        
        task_id = self.submit(audio_url, options)
        # Simple polling loop; in production, use exponential backoff
        poll_interval = options.get("poll_interval", 10)
        timeout = options.get("timeout", 3 * 3600)
        
        print(f"[Baidu ASR] ⏱️ 开始轮询，间隔{poll_interval}秒，超时{timeout//60}分钟")
        
        deadline = time.time() + timeout
        poll_count = 0
        while time.time() < deadline:
            poll_count += 1
            print(f"[Baidu ASR] 🔄 第{poll_count}次轮询...")
            
            info = self.poll(task_id)
            status = info.get("task_status")
            
            if status == 9 or (isinstance(status, str) and status.lower() == "success"):
                elapsed = int(timeout - (deadline - time.time()))
                print(f"[Baidu ASR] 🎉 转写完成! 总耗时: {elapsed}秒")
                result = self.get_result(task_id)
                print(f"[Baidu ASR] 📝 识别了 {len(result.segments)} 个片段")
                return result
            if status in (8, 9103, 9104) or (isinstance(status, str) and status.lower() == "failure"):
                print(f"[Baidu ASR] ❌ 转写失败: {info}")
                raise RuntimeError(f"Baidu task failed: {info}")
            else:
                print(f"[Baidu ASR] ⏳ 继续等待...({poll_interval}秒后重试)")
                
            time.sleep(poll_interval)
            
        elapsed = int(timeout)
        print(f"[Baidu ASR] ⏰ 转写超时! 已等待{elapsed}秒")
        raise TimeoutError(f"Baidu task timeout after {timeout}s, task_id={task_id}")


