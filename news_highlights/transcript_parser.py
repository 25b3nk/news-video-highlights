"""Parse transcript files in SRT, VTT, and JSON formats."""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class TranscriptSegment:
    """A single segment of transcript with timing information."""
    index: int
    start_time: float  # seconds
    end_time: float    # seconds
    text: str
    speaker: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "text": self.text,
            "speaker": self.speaker
        }


def parse_timestamp_srt(timestamp: str) -> float:
    """Parse SRT timestamp (HH:MM:SS,mmm) to seconds."""
    # Handle both comma and period as decimal separator
    timestamp = timestamp.replace(',', '.')
    parts = timestamp.split(':')
    hours = int(parts[0])
    minutes = int(parts[1])
    seconds = float(parts[2])
    return hours * 3600 + minutes * 60 + seconds


def parse_timestamp_vtt(timestamp: str) -> float:
    """Parse VTT timestamp (HH:MM:SS.mmm or MM:SS.mmm) to seconds."""
    parts = timestamp.split(':')
    if len(parts) == 3:
        hours = int(parts[0])
        minutes = int(parts[1])
        seconds = float(parts[2])
    else:  # MM:SS.mmm format
        hours = 0
        minutes = int(parts[0])
        seconds = float(parts[1])
    return hours * 3600 + minutes * 60 + seconds


def parse_srt(content: str) -> List[TranscriptSegment]:
    """Parse SRT format transcript."""
    segments = []
    # Split by double newline to get blocks
    blocks = re.split(r'\n\n+', content.strip())

    for block in blocks:
        lines = block.strip().split('\n')
        if len(lines) < 3:
            continue

        try:
            index = int(lines[0].strip())
        except ValueError:
            continue

        # Parse timestamp line
        timestamp_match = re.match(
            r'(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,\.]\d{3})',
            lines[1].strip()
        )
        if not timestamp_match:
            continue

        start_time = parse_timestamp_srt(timestamp_match.group(1))
        end_time = parse_timestamp_srt(timestamp_match.group(2))

        # Join remaining lines as text
        text = ' '.join(lines[2:]).strip()

        # Check for speaker annotation (e.g., "[Speaker Name]:" or "SPEAKER:")
        speaker = None
        speaker_match = re.match(r'\[([^\]]+)\]:\s*(.+)', text)
        if speaker_match:
            speaker = speaker_match.group(1)
            text = speaker_match.group(2)
        else:
            speaker_match = re.match(r'([A-Z][A-Z\s]+):\s*(.+)', text)
            if speaker_match:
                speaker = speaker_match.group(1).strip()
                text = speaker_match.group(2)

        segments.append(TranscriptSegment(
            index=index,
            start_time=start_time,
            end_time=end_time,
            text=text,
            speaker=speaker
        ))

    return segments


def parse_vtt(content: str) -> List[TranscriptSegment]:
    """Parse WebVTT format transcript."""
    segments = []
    # Remove WEBVTT header and metadata
    content = re.sub(r'^WEBVTT.*?\n\n', '', content, flags=re.DOTALL)

    # Split by double newline to get cues
    blocks = re.split(r'\n\n+', content.strip())

    index = 1
    for block in blocks:
        lines = block.strip().split('\n')
        if not lines:
            continue

        # Find the timestamp line
        timestamp_line_idx = 0
        for i, line in enumerate(lines):
            if '-->' in line:
                timestamp_line_idx = i
                break
        else:
            continue

        timestamp_match = re.match(
            r'(\d{1,2}:\d{2}:\d{2}\.\d{3}|\d{2}:\d{2}\.\d{3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}\.\d{3}|\d{2}:\d{2}\.\d{3})',
            lines[timestamp_line_idx].strip()
        )
        if not timestamp_match:
            continue

        start_time = parse_timestamp_vtt(timestamp_match.group(1))
        end_time = parse_timestamp_vtt(timestamp_match.group(2))

        # Text is everything after timestamp line
        text = ' '.join(lines[timestamp_line_idx + 1:]).strip()
        # Remove VTT styling tags
        text = re.sub(r'<[^>]+>', '', text)

        # Check for speaker
        speaker = None
        speaker_match = re.match(r'<v\s+([^>]+)>(.+)', text)
        if speaker_match:
            speaker = speaker_match.group(1)
            text = speaker_match.group(2)

        segments.append(TranscriptSegment(
            index=index,
            start_time=start_time,
            end_time=end_time,
            text=text,
            speaker=speaker
        ))
        index += 1

    return segments


def parse_json_transcript(content: str) -> List[TranscriptSegment]:
    """Parse JSON format transcript."""
    data = json.loads(content)
    segments = []

    # Handle different JSON structures
    if isinstance(data, list):
        items = data
    elif 'segments' in data:
        items = data['segments']
    elif 'transcript' in data:
        items = data['transcript']
    elif 'results' in data:  # AWS Transcribe format
        items = data['results'].get('items', [])
    else:
        raise ValueError("Unknown JSON transcript format")

    for i, item in enumerate(items):
        # Handle various field names
        start_time = item.get('start_time') or item.get('start') or item.get('startTime', 0)
        end_time = item.get('end_time') or item.get('end') or item.get('endTime', 0)
        text = item.get('text') or item.get('content') or item.get('transcript', '')
        speaker = item.get('speaker') or item.get('speaker_label')

        # Convert string times to float
        if isinstance(start_time, str):
            start_time = float(start_time)
        if isinstance(end_time, str):
            end_time = float(end_time)

        if text.strip():
            segments.append(TranscriptSegment(
                index=i + 1,
                start_time=float(start_time),
                end_time=float(end_time),
                text=text.strip(),
                speaker=speaker
            ))

    return segments


def parse_transcript(file_path: str) -> List[TranscriptSegment]:
    """Parse transcript file based on extension."""
    path = Path(file_path)
    content = path.read_text(encoding='utf-8')

    extension = path.suffix.lower()

    if extension == '.srt':
        return parse_srt(content)
    elif extension == '.vtt':
        return parse_vtt(content)
    elif extension == '.json':
        return parse_json_transcript(content)
    else:
        # Try to auto-detect format
        if content.strip().startswith('WEBVTT'):
            return parse_vtt(content)
        elif content.strip().startswith('{') or content.strip().startswith('['):
            return parse_json_transcript(content)
        else:
            return parse_srt(content)


def format_timestamp(seconds: float) -> str:
    """Format seconds as HH:MM:SS."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def get_transcript_text(segments: List[TranscriptSegment],
                        include_timestamps: bool = True,
                        include_speakers: bool = True) -> str:
    """Convert segments to formatted text for LLM analysis."""
    lines = []
    for seg in segments:
        parts = []
        if include_timestamps:
            parts.append(f"[{format_timestamp(seg.start_time)} - {format_timestamp(seg.end_time)}]")
        if include_speakers and seg.speaker:
            parts.append(f"{seg.speaker}:")
        parts.append(seg.text)
        lines.append(' '.join(parts))
    return '\n'.join(lines)
