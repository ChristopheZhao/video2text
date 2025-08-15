from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from providers.asr.base import ASRProvider, TranscriptionResult
from providers.asr.baidu import BaiduASR
from providers.asr.aliyun import AliyunASR
from providers.asr.tencent import TencentASR
from providers.storage.oss import OSSStorage
from services.output import write_json, write_srt, write_txt
from utils.env import env_required


@dataclass
class ASRRunOptions:
    diarization: bool = False
    output_prefix: Optional[Path] = None
    poll_interval: int = 10
    timeout_seconds: int = 3 * 3600
    # audio hints
    format: Optional[str] = None
    rate: Optional[int] = None
    # task organization
    task_id: Optional[str] = None


def build_baidu_provider() -> ASRProvider:
    api_key = env_required("BAIDU_API_KEY")
    secret_key = env_required("BAIDU_SECRET_KEY")
    return BaiduASR(api_key=api_key, secret_key=secret_key)


def build_oss_storage() -> OSSStorage:
    endpoint = env_required("OSS_ENDPOINT")
    bucket = env_required("OSS_BUCKET")
    ak = env_required("OSS_ACCESS_KEY_ID")
    sk = env_required("OSS_ACCESS_KEY_SECRET")
    # Remove prefix parameter since we'll handle full path in object_key
    return OSSStorage(endpoint=endpoint, bucket_name=bucket, access_key_id=ak, access_key_secret=sk, prefix="")


def build_aliyun_provider() -> ASRProvider:
    app_key = env_required("ALIYUN_APP_KEY")
    access_token = env_required("ALIYUN_ACCESS_TOKEN")
    endpoint = env_required("ALIYUN_FILETRANS_ENDPOINT", required=False) or "https://nls-filetrans.cn-shanghai.aliyuncs.com"
    return AliyunASR(app_key=app_key, access_token=access_token, endpoint=endpoint)


def build_tencent_provider() -> ASRProvider:
    secret_id = env_required("TENCENT_SECRET_ID")
    secret_key = env_required("TENCENT_SECRET_KEY")
    region = env_required("TENCENT_REGION", required=False) or "ap-guangzhou"
    return TencentASR(secret_id=secret_id, secret_key=secret_key, region=region)


def upload_and_transcribe(
    audio_path: Path,
    object_key: Optional[str] = None,
    options: Optional[ASRRunOptions] = None,
    provider: str = "baidu",
) -> TranscriptionResult:
    if options is None:
        options = ASRRunOptions()

    storage = build_oss_storage()
    if provider == "baidu":
        asr = build_baidu_provider()
    elif provider == "aliyun":
        asr = build_aliyun_provider()
    elif provider == "tencent":
        asr = build_tencent_provider()
    else:
        raise ValueError(f"Unknown provider: {provider}")

    print(f"[ASR Runner] 🚀 开始音频转写流程")
    print(f"[ASR Runner] 📁 音频文件: {audio_path}")
    print(f"[ASR Runner] 🔧 使用提供商: {provider}")
    
    # Generate task ID and organize under audio/{task_id}/
    if options.task_id is None:
        options.task_id = str(uuid.uuid4())[:8]  # Short task ID
        print(f"[ASR Runner] 🆔 生成任务ID: {options.task_id}")
    
    if object_key is None:
        # Store as: {audio_dir}/{task_id}/{filename}
        audio_dir = env_required("OSS_AUDIO_DIR", required=False) or "audio"
        object_key = f"{audio_dir}/{options.task_id}/{audio_path.name}"

    print(f"[ASR Runner] ⬆️ 上传音频到OSS: {object_key}")
    # TODO: detect content type more robustly
    content_type = "audio/mpeg" if audio_path.suffix.lower() == ".mp3" else "audio/wav"
    storage.put(audio_path, object_key, content_type=content_type)
    url = storage.get_presigned_url(object_key, expires_in_seconds=24 * 3600)
    print(f"[ASR Runner] 🔗 生成访问URL成功")
    
    # Test URL accessibility
    print(f"[ASR Runner] 🧪 测试URL可访问性...")
    try:
        import requests
        response = requests.head(url, timeout=10)
        print(f"[ASR Runner] ✅ URL可访问: {response.status_code}")
    except Exception as e:
        print(f"[ASR Runner] ⚠️ URL测试失败: {e}")

    print(f"[ASR Runner] 🎯 开始语音识别...")
    result = asr.transcribe_from_url(
        url,
        {
            "diarization": options.diarization,
            "format": options.format or "mp3",  # Default to mp3 if not specified
            "rate": options.rate or 16000,      # Default to 16000 if not specified
            "poll_interval": options.poll_interval,
            "timeout": options.timeout_seconds,
        },
    )
    
    # Add task organization info to metadata
    result.meta["task_id"] = options.task_id
    result.meta["oss_object_key"] = object_key
    result.meta["oss_url"] = url

    print(f"[ASR Runner] ✅ 转写完成! 共{len(result.segments)}个片段")
    return result


def save_outputs(result: TranscriptionResult, input_audio_path: Path, output_prefix: Optional[Path]) -> None:
    if output_prefix is None:
        output_prefix = input_audio_path.with_suffix("")
    txt_path = output_prefix.with_suffix(".txt")
    srt_path = output_prefix.with_suffix(".srt")
    json_path = output_prefix.with_suffix(".json")
    write_txt(result.segments, txt_path)
    write_srt(result.segments, srt_path)
    write_json(result.segments, result.meta, json_path)


def run_oss_transcription(
    audio_path: Path,
    output_prefix: Optional[Path] = None,
    diarization: bool = False,
    format_hint: Optional[str] = None,
    sample_rate: Optional[int] = None,
    poll_interval: int = 10,
    timeout_seconds: int = 3 * 3600,
    provider: str = "baidu",
    task_id: Optional[str] = None,
) -> TranscriptionResult:
    """High-level API for desktop apps: upload to OSS, run ASR provider, save outputs.

    Returns the TranscriptionResult. Side effect: saves .txt/.srt/.json alongside input or under output_prefix.
    
    Args:
        task_id: Optional task ID for organizing files. If None, generates a UUID.
                Files will be stored as: audio/{task_id}/{filename}
    """
    options = ASRRunOptions(
        diarization=diarization,
        output_prefix=output_prefix,
        poll_interval=poll_interval,
        timeout_seconds=timeout_seconds,
        format=format_hint,
        rate=sample_rate,
        task_id=task_id,
    )
    result = upload_and_transcribe(audio_path=audio_path, options=options, provider=provider)
    save_outputs(result, input_audio_path=audio_path, output_prefix=output_prefix)
    return result


