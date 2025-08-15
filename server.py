from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from services.asr_runner import run_oss_transcription
from extract_audio import extract_audio
from utils.env import env_required

try:
    # Optional: load .env in development
    from dotenv import load_dotenv  # type: ignore

    load_dotenv()
except Exception:
    pass

app = FastAPI(title="video2txt-api", version="0.1.0")

# CORS for local web UI / future desktop wrappers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static demo UI under /web
if Path("web").exists():
    app.mount("/web", StaticFiles(directory="web", html=True), name="web")


@app.get("/health")
def health() -> dict:
    # Check environment variables
    try:
        baidu_key = env_required("BAIDU_API_KEY", required=False)
        oss_endpoint = env_required("OSS_ENDPOINT", required=False)
        return {
            "status": "ok",
            "env_check": {
                "baidu_key_exists": bool(baidu_key),
                "baidu_key_length": len(baidu_key) if baidu_key else 0,
                "oss_endpoint_exists": bool(oss_endpoint)
            }
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


@app.post("/transcribe")
async def transcribe(
    file: UploadFile = File(...),
    provider: str = Form("baidu"),
    diarization: bool = Form(False),
    format_hint: Optional[str] = Form(None),
    sample_rate: Optional[int] = Form(None),
) -> JSONResponse:
    print(f"[Server] 📨 收到音频转写请求")
    print(f"[Server] 📁 文件: {file.filename}, 大小: {file.size} bytes")  
    print(f"[Server] 🔧 参数: provider={provider}, diarization={diarization}")
    
    # Save to a temp directory
    tmp_dir = Path(os.getenv("VIDEO2TXT_TMP", ".tmp"))
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / file.filename
    print(f"[Server] 💾 保存临时文件: {tmp_path}")
    with tmp_path.open("wb") as f:
        f.write(await file.read())

    result = run_oss_transcription(
        audio_path=tmp_path,
        provider=provider,
        diarization=diarization,
        format_hint=format_hint,
        sample_rate=sample_rate,
    )
    
    # Clean up
    print(f"[Server] 🗑️ 清理临时文件: {tmp_path}")
    tmp_path.unlink(missing_ok=True)
    
    print(f"[Server] ✅ 转写完成，返回{len(result.segments)}个片段")
    return JSONResponse(
        {
            "meta": result.meta,
            "segments": [
                {
                    "index": s.index,
                    "start": s.start,
                    "end": s.end,
                    "text": s.text,
                    **({"speaker": s.speaker} if s.speaker else {}),
                    **({"channel": s.channel} if s.channel is not None else {}),
                }
                for s in result.segments
            ],
        }
    )


@app.post("/video2text")
async def video2text(
    file: UploadFile = File(...),
    provider: str = Form("baidu"),
    diarization: bool = Form(False),
    audio_format: str = Form("mp3"),  # mp3 or wav
    bitrate: Optional[str] = Form("96k"),  # for mp3
    sample_rate: Optional[int] = Form(16000),  # for wav
    mono: bool = Form(True),
    task_id: Optional[str] = Form(None),  # Optional task ID for organization
) -> JSONResponse:
    """Complete video-to-text pipeline: video -> audio -> OSS -> ASR -> text files."""
    # Save video to temp directory
    tmp_dir = Path(os.getenv("VIDEO2TXT_TMP", ".tmp"))
    tmp_dir.mkdir(parents=True, exist_ok=True)
    video_path = tmp_dir / file.filename
    with video_path.open("wb") as f:
        f.write(await file.read())
    
    try:
        # Extract audio from video
        audio_path = extract_audio(
            input_video_path=video_path,
            output_audio_path=None,  # Auto-generate alongside video
            fmt=audio_format,
            start_time=None,
            end_time=None,
            bitrate=bitrate if audio_format == "mp3" else None,
            overwrite=True,
        )
        
        # Run transcription on extracted audio
        result = run_oss_transcription(
            audio_path=audio_path,
            provider=provider,
            diarization=diarization,
            format_hint=audio_format,
            sample_rate=sample_rate,
            task_id=task_id,
        )
        
        return JSONResponse(
            {
                "meta": {
                    **result.meta,
                    "video_file": file.filename,
                    "audio_file": audio_path.name,
                    "audio_format": audio_format,
                },
                "segments": [
                    {
                        "index": s.index,
                        "start": s.start,
                        "end": s.end,
                        "text": s.text,
                        **({"speaker": s.speaker} if s.speaker else {}),
                        **({"channel": s.channel} if s.channel is not None else {}),
                    }
                    for s in result.segments
                ],
            }
        )
    finally:
        # Cleanup temp files
        try:
            if video_path.exists():
                video_path.unlink()
            if 'audio_path' in locals() and audio_path.exists():
                audio_path.unlink()
        except Exception:
            pass  # Ignore cleanup errors


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="127.0.0.1", port=8002, reload=False)


