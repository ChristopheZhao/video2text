#!/usr/bin/env python3
"""
FastAPI server with SSE (Server-Sent Events) support for real-time progress updates
"""

import asyncio
import json
import os
import tempfile
import uuid
from pathlib import Path
from typing import Dict, Any, Optional

from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv

from extract_audio import extract_audio
from services.asr_runner import run_oss_transcription

# Load environment variables
load_dotenv()

app = FastAPI(title="Video2Text SSE API")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global task storage
tasks: Dict[str, Dict[str, Any]] = {}

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "ok", "message": "Video2Text SSE API is running"}

@app.post("/transcribe-async")
async def start_transcription(
    file: UploadFile = File(...),
    provider: str = Form("baidu"),
    diarization: bool = Form(False),
    output_format: str = Form("txt")
):
    """Start an asynchronous transcription task"""
    print(f"Starting transcription task - Provider: {provider}, Diarization: {diarization}, Format: {output_format}")
    
    # Generate unique task ID
    task_id = str(uuid.uuid4())
    
    # Initialize task status
    tasks[task_id] = {
        "status": "created",
        "progress": 0,
        "message": "任务已创建",
        "result": None,
        "error": None
    }
    
    # Read file content before starting background task
    file_content = await file.read()
    file_info = {
        "filename": file.filename,
        "content_type": file.content_type,
        "content": file_content
    }
    
    # Start background task
    asyncio.create_task(process_transcription(
        task_id, file_info, provider, diarization, output_format
    ))
    
    return {"task_id": task_id}

@app.get("/progress/{task_id}")
async def stream_progress(task_id: str):
    """Stream progress updates via SSE"""
    print(f"Starting SSE stream for task: {task_id}")
    
    async def event_generator():
        while True:
            if task_id not in tasks:
                yield f"data: {json.dumps({'error': 'Task not found'})}\n\n"
                break
            
            task = tasks[task_id]
            yield f"data: {json.dumps(task)}\n\n"
            
            # If task is completed or failed, stop streaming
            if task["status"] in ["completed", "error"]:
                break
            
            await asyncio.sleep(1)  # Update every second
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "*",
        }
    )

async def process_transcription(
    task_id: str,
    file_info: dict,
    provider: str,
    diarization: bool,
    output_format: str
):
    """Background task to process transcription"""
    try:
        print(f"Processing transcription for task {task_id}")
        
        # Update status: File preprocessing
        tasks[task_id].update({
            "status": "processing",
            "progress": 10,
            "message": "文件预处理中..."
        })
        await asyncio.sleep(0.5)  # Allow SSE to catch the update
        
        # Save uploaded file temporarily
        tmp_dir = Path(os.getenv("VIDEO2TXT_TMP", ".tmp"))
        tmp_dir.mkdir(exist_ok=True)
        
        filename = file_info.get("filename", "unknown")
        file_extension = Path(filename).suffix if filename else ".tmp"
        temp_input = tmp_dir / f"input_{task_id}{file_extension}"
        
        # Write file content
        with open(temp_input, "wb") as f:
            f.write(file_info["content"])
        
        print(f"Saved uploaded file to: {temp_input}")
        print(f"File size: {len(file_info['content'])} bytes")
        print(f"File exists: {temp_input.exists()}")
        
        # Update status: Audio extraction
        tasks[task_id].update({
            "progress": 30,
            "message": "提取音频中..."
        })
        await asyncio.sleep(0.5)  # Allow SSE to catch the update
        
        # Extract audio from video
        audio_path = extract_audio(
            input_video_path=temp_input,
            output_audio_path=None,  # Let it auto-generate
            fmt="mp3",
            start_time=None,
            end_time=None,
            bitrate="64k",
            overwrite=True
        )
        
        print(f"Extracted audio to: {audio_path}")
        
        # Update status: Audio upload
        tasks[task_id].update({
            "progress": 50,
            "message": "上传音频中..."
        })
        await asyncio.sleep(0.5)  # Allow SSE to catch the update
        
        # Update status: Speech recognition
        tasks[task_id].update({
            "progress": 70,
            "message": "语音识别中..."
        })
        await asyncio.sleep(0.5)  # Allow SSE to catch the update
        
        # Run transcription (in executor to avoid blocking)
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None, 
            lambda: run_oss_transcription(
                audio_path=audio_path,
                diarization=diarization,
                format_hint="mp3",
                sample_rate=16000,
                provider=provider,
                task_id=task_id
            )
        )
        
        print(f"Transcription completed for task {task_id}")
        
        # Update status: Completed
        # Convert TranscriptionResult to JSON-serializable format (same as server.py)
        serializable_result = {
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
        
        tasks[task_id].update({
            "status": "completed",
            "progress": 100,
            "message": "转写完成",
            "result": serializable_result
        })
        
        # Clean up temporary files
        try:
            temp_input.unlink(missing_ok=True)
            audio_path.unlink(missing_ok=True)
        except Exception as e:
            print(f"Warning: Failed to clean up temporary files: {e}")
    
    except Exception as e:
        print(f"Error in transcription task {task_id}: {e}")
        tasks[task_id].update({
            "status": "error",
            "progress": 0,
            "message": f"转写过程中出现错误: {str(e)}",
            "error": str(e)
        })

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8003))
    print(f"Starting Video2Text SSE API server on port {port}")
    uvicorn.run(app, host="127.0.0.1", port=port)
