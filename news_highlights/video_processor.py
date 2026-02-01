"""Process videos: extract clips, convert to Shorts format, add overlays."""

import os
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple

from moviepy.editor import (
    VideoFileClip, TextClip, CompositeVideoClip, ColorClip
)

from .highlight_analyzer import Highlight


# Category colors (RGB tuples)
CATEGORY_COLORS = {
    'breaking': (220, 38, 38),      # Red
    'analysis': (37, 99, 235),      # Blue
    'interview': (22, 163, 74),     # Green
    'data': (234, 88, 12),          # Orange
    'human_interest': (147, 51, 234) # Purple
}

CATEGORY_LABELS = {
    'breaking': 'BREAKING',
    'analysis': 'ANALYSIS',
    'interview': 'INTERVIEW',
    'data': 'DATA',
    'human_interest': 'HUMAN INTEREST'
}

# Output dimensions for YouTube Shorts (9:16 aspect ratio)
SHORTS_WIDTH = 1080
SHORTS_HEIGHT = 1920


def get_video_info(video_path: str) -> dict:
    """Get video metadata using ffprobe."""
    cmd = [
        'ffprobe', '-v', 'quiet',
        '-print_format', 'json',
        '-show_format', '-show_streams',
        video_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {result.stderr}")

    import json
    data = json.loads(result.stdout)

    # Find video stream
    video_stream = None
    for stream in data.get('streams', []):
        if stream.get('codec_type') == 'video':
            video_stream = stream
            break

    if not video_stream:
        raise ValueError("No video stream found")

    return {
        'width': int(video_stream.get('width', 1920)),
        'height': int(video_stream.get('height', 1080)),
        'duration': float(data.get('format', {}).get('duration', 0)),
        'fps': eval(video_stream.get('r_frame_rate', '30/1'))
    }


def extract_clip_ffmpeg(video_path: str, output_path: str,
                        start_time: float, end_time: float,
                        target_width: int = SHORTS_WIDTH,
                        target_height: int = SHORTS_HEIGHT) -> None:
    """Extract and crop clip using FFmpeg for clean cuts with re-encoding."""
    duration = end_time - start_time

    # Get source video dimensions
    info = get_video_info(video_path)
    src_width = info['width']
    src_height = info['height']

    # Calculate center crop to achieve 9:16 aspect ratio
    target_ratio = target_width / target_height  # 0.5625 for 9:16
    src_ratio = src_width / src_height

    if src_ratio > target_ratio:
        # Source is wider, crop width (most common for landscape video)
        crop_height = src_height
        crop_width = int(src_height * target_ratio)
        crop_x = (src_width - crop_width) // 2
        crop_y = 0
    else:
        # Source is taller, crop height
        crop_width = src_width
        crop_height = int(src_width / target_ratio)
        crop_x = 0
        crop_y = (src_height - crop_height) // 2

    # Build filter for crop and scale
    filter_complex = (
        f"crop={crop_width}:{crop_height}:{crop_x}:{crop_y},"
        f"scale={target_width}:{target_height}:flags=lanczos"
    )

    cmd = [
        'ffmpeg', '-y',
        '-ss', str(start_time),
        '-i', video_path,
        '-t', str(duration),
        '-vf', filter_complex,
        '-c:v', 'libx264',
        '-preset', 'medium',
        '-crf', '23',
        '-c:a', 'aac',
        '-b:a', '128k',
        '-movflags', '+faststart',
        output_path
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {result.stderr}")


def create_title_overlay(title: str, width: int, duration: float) -> TextClip:
    """Create title text overlay for top of video."""
    # Use a common font that's likely available
    font = 'DejaVu-Sans-Bold'

    title_clip = TextClip(
        title,
        fontsize=64,
        color='white',
        font=font,
        stroke_color='black',
        stroke_width=3,
        size=(width - 80, None),  # Max width with padding
        method='caption',
        align='center'
    )

    title_clip = title_clip.set_position(('center', 80))
    title_clip = title_clip.set_duration(duration)

    return title_clip


def create_category_badge(category: str, width: int, duration: float) -> CompositeVideoClip:
    """Create color-coded category badge."""
    color = CATEGORY_COLORS.get(category, (100, 100, 100))
    label = CATEGORY_LABELS.get(category, category.upper())

    # Use a common font
    font = 'DejaVu-Sans-Bold'

    # Create text first to get dimensions
    text_clip = TextClip(
        f" {label} ",
        fontsize=32,
        color='white',
        font=font
    )

    # Create background rectangle
    padding = 20
    badge_width = text_clip.w + padding * 2
    badge_height = text_clip.h + padding

    background = ColorClip(
        size=(int(badge_width), int(badge_height)),
        color=color
    )

    # Composite text on background
    badge = CompositeVideoClip([
        background,
        text_clip.set_position('center')
    ], size=(int(badge_width), int(badge_height)))

    # Position below title
    badge = badge.set_position(('center', 180))
    badge = badge.set_duration(duration)

    return badge


def create_key_points_overlay(key_points: List[str], width: int, height: int,
                              duration: float) -> List[TextClip]:
    """Create key points that appear sequentially in lower third."""
    clips = []
    font = 'DejaVu-Sans-Bold'

    # Calculate timing for each point
    point_duration = duration / len(key_points) if key_points else duration
    fade_time = 0.3

    for i, point in enumerate(key_points[:3]):  # Max 3 points
        start_time = i * point_duration

        # Create bullet point text
        text = f"• {point}"

        point_clip = TextClip(
            text,
            fontsize=42,
            color='white',
            font=font,
            stroke_color='black',
            stroke_width=2,
            size=(width - 100, None),
            method='caption',
            align='center'
        )

        # Position in lower third (different y for each point to stack)
        y_position = height - 400 + (i * 80)
        point_clip = point_clip.set_position(('center', y_position))

        # Set timing with fade
        point_clip = point_clip.set_start(start_time)
        point_clip = point_clip.set_duration(duration - start_time)
        point_clip = point_clip.crossfadein(fade_time)

        clips.append(point_clip)

    return clips


def add_overlays_moviepy(video_path: str, output_path: str,
                         highlight: Highlight) -> None:
    """Add text overlays to video using moviepy."""
    video = VideoFileClip(video_path)
    duration = video.duration
    width, height = video.size

    overlays = []

    # Add title at top
    try:
        title_clip = create_title_overlay(highlight.title, width, duration)
        overlays.append(title_clip)
    except Exception as e:
        print(f"Warning: Could not create title overlay: {e}")

    # Add category badge
    try:
        badge_clip = create_category_badge(highlight.category, width, duration)
        overlays.append(badge_clip)
    except Exception as e:
        print(f"Warning: Could not create category badge: {e}")

    # Add key points
    try:
        key_point_clips = create_key_points_overlay(
            highlight.key_points, width, height, duration
        )
        overlays.extend(key_point_clips)
    except Exception as e:
        print(f"Warning: Could not create key points overlay: {e}")

    # Composite all layers
    if overlays:
        final = CompositeVideoClip([video] + overlays)
    else:
        final = video

    # Write output
    final.write_videofile(
        output_path,
        codec='libx264',
        audio_codec='aac',
        fps=video.fps,
        preset='medium',
        threads=4,
        logger=None  # Suppress moviepy output
    )

    # Clean up
    video.close()
    final.close()


def process_highlight(video_path: str, highlight: Highlight,
                      output_dir: str, index: int) -> str:
    """Process a single highlight: extract, crop, and add overlays."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Generate safe filename from title
    safe_title = "".join(c if c.isalnum() or c in ' -_' else '' for c in highlight.title)
    safe_title = safe_title.replace(' ', '_')[:30]

    # Temp file for cropped clip (before overlays)
    temp_path = output_dir / f"temp_{index}_{safe_title}.mp4"

    # Final output path
    output_path = output_dir / f"short_{index:02d}_{safe_title}.mp4"

    print(f"  Extracting clip {index + 1}: {highlight.title}")
    print(f"    Time: {highlight.start_time:.1f}s - {highlight.end_time:.1f}s "
          f"(duration: {highlight.duration:.1f}s)")

    # Step 1: Extract and crop clip with FFmpeg
    extract_clip_ffmpeg(
        video_path,
        str(temp_path),
        highlight.start_time,
        highlight.end_time
    )

    print(f"    Adding overlays...")

    # Step 2: Add text overlays with moviepy
    add_overlays_moviepy(str(temp_path), str(output_path), highlight)

    # Clean up temp file
    if temp_path.exists():
        temp_path.unlink()

    print(f"    Created: {output_path.name}")

    return str(output_path)


def process_all_highlights(video_path: str, highlights: List[Highlight],
                           output_dir: str = "shorts_output") -> List[str]:
    """Process all highlights and return list of output paths."""
    print(f"\nProcessing {len(highlights)} highlights from {video_path}")
    print(f"Output directory: {output_dir}\n")

    output_paths = []
    for i, highlight in enumerate(highlights):
        try:
            path = process_highlight(video_path, highlight, output_dir, i)
            output_paths.append(path)
        except Exception as e:
            print(f"  Error processing highlight {i + 1}: {e}")
            continue

    print(f"\nCompleted: {len(output_paths)}/{len(highlights)} shorts created")
    return output_paths
