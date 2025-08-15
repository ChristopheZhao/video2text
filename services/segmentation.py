from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple


@dataclass
class AudioSegment:
    """Represents a segment of audio with start/end times."""
    start_seconds: float
    end_seconds: float
    overlap_start: float  # overlap with previous segment
    overlap_end: float    # overlap with next segment
    segment_index: int


def calculate_segments(
    total_duration_seconds: float,
    target_segment_minutes: int = 30,
    overlap_seconds: float = 2.0,
) -> List[AudioSegment]:
    """Calculate optimal audio segments for long files.
    
    Args:
        total_duration_seconds: Total audio duration
        target_segment_minutes: Target length per segment
        overlap_seconds: Overlap between adjacent segments
        
    Returns:
        List of AudioSegment objects with calculated boundaries
    """
    if total_duration_seconds <= target_segment_minutes * 60:
        # No need to segment
        return [AudioSegment(
            start_seconds=0.0,
            end_seconds=total_duration_seconds,
            overlap_start=0.0,
            overlap_end=0.0,
            segment_index=0
        )]
    
    target_duration = target_segment_minutes * 60
    segments: List[AudioSegment] = []
    current_start = 0.0
    segment_index = 0
    
    while current_start < total_duration_seconds:
        # Calculate end point
        current_end = min(current_start + target_duration, total_duration_seconds)
        
        # Calculate overlaps
        overlap_start = overlap_seconds if segment_index > 0 else 0.0
        overlap_end = overlap_seconds if current_end < total_duration_seconds else 0.0
        
        # Extend segment boundaries to include overlaps
        segment_start = max(0.0, current_start - overlap_start)
        segment_end = min(total_duration_seconds, current_end + overlap_end)
        
        segments.append(AudioSegment(
            start_seconds=segment_start,
            end_seconds=segment_end,
            overlap_start=overlap_start,
            overlap_end=overlap_end,
            segment_index=segment_index
        ))
        
        # Move to next segment
        current_start = current_end
        segment_index += 1
    
    return segments


def split_audio_file(
    input_path: Path,
    segments: List[AudioSegment],
    output_dir: Path,
) -> List[Path]:
    """Split audio file into segments using ffmpeg.
    
    Args:
        input_path: Path to input audio file
        segments: List of AudioSegment objects
        output_dir: Directory to save segment files
        
    Returns:
        List of paths to created segment files
        
    Note:
        This function requires ffmpeg to be available in PATH.
        Each segment will be saved as: {output_dir}/segment_{index:03d}.{ext}
    """
    import subprocess
    
    output_dir.mkdir(parents=True, exist_ok=True)
    output_paths: List[Path] = []
    
    for segment in segments:
        output_filename = f"segment_{segment.segment_index:03d}{input_path.suffix}"
        output_path = output_dir / output_filename
        
        # Use ffmpeg to extract segment
        cmd = [
            "ffmpeg", "-y",  # overwrite output
            "-i", str(input_path),
            "-ss", str(segment.start_seconds),
            "-t", str(segment.end_seconds - segment.start_seconds),
            "-c", "copy",  # copy without re-encoding when possible
            str(output_path)
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if result.returncode != 0:
                raise RuntimeError(f"ffmpeg failed: {result.stderr}")
            output_paths.append(output_path)
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            raise RuntimeError(f"Failed to split audio segment {segment.segment_index}: {e}")
    
    return output_paths


def segment_and_upload_audio(
    audio_path: Path,
    task_id: str,
    target_segment_minutes: int = 30,
    audio_dir: str = "audio",
) -> Tuple[List[Path], List[str]]:
    """Segment long audio and prepare for parallel transcription.
    
    Args:
        audio_path: Path to input audio file
        task_id: Task ID for organizing uploads
        target_segment_minutes: Target segment length
        audio_dir: Directory for audio storage in OSS
        
    Returns:
        Tuple of (segment_file_paths, oss_object_keys)
        
    Note:
        This is a placeholder for future parallel processing.
        Currently returns single file as-is.
    """
    # TODO: Implement actual segmentation logic
    # For now, just return the original file
    object_key = f"{audio_dir}/{task_id}/{audio_path.name}"
    return [audio_path], [object_key]
