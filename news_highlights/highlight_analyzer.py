"""Analyze transcripts and identify highlights using LLM."""

import json
import subprocess
from dataclasses import dataclass, field
from typing import List, Optional

from .transcript_parser import TranscriptSegment, get_transcript_text, format_timestamp


@dataclass
class Highlight:
    """A video highlight with metadata."""
    start_time: float
    end_time: float
    title: str
    summary: str
    key_points: List[str]
    category: str  # breaking, analysis, interview, data, human_interest

    def to_dict(self) -> dict:
        return {
            "start_time": self.start_time,
            "end_time": self.end_time,
            "title": self.title,
            "summary": self.summary,
            "key_points": self.key_points,
            "category": self.category
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Highlight':
        return cls(
            start_time=float(data['start_time']),
            end_time=float(data['end_time']),
            title=data['title'],
            summary=data['summary'],
            key_points=data['key_points'],
            category=data['category']
        )

    @property
    def duration(self) -> float:
        return self.end_time - self.start_time


ANALYSIS_PROMPT_TEMPLATE = '''You are an expert news video editor tasked with identifying the most engaging highlights from a news video transcript.

## Video Transcript
{transcript}

## Total Video Duration
{duration}

## Your Task
Analyze this transcript and identify 3-5 highlights that would make compelling short-form video clips (YouTube Shorts, TikTok, Instagram Reels).

## Selection Criteria
Look for segments that contain:
1. **Breaking News**: Major announcements, first reports of significant events
2. **Emotional Moments**: Powerful testimonials, reactions, human stories
3. **Surprising Statistics**: Unexpected data, shocking numbers, trend reversals
4. **Quotable Statements**: Memorable quotes, strong opinions, viral-worthy soundbites

## Requirements for Each Highlight
- Duration: 30-60 seconds (optimal for short-form video)
- Must be self-contained (makes sense without context)
- Should have a clear hook in the first 5 seconds
- Must include complete thoughts (don't cut mid-sentence)

## Output Format
Return a JSON array of highlights with this exact structure:
```json
[
  {{
    "start_time": <seconds as number>,
    "end_time": <seconds as number>,
    "title": "<catchy, attention-grabbing title, max 50 chars>",
    "summary": "<1-2 sentence description of what happens>",
    "key_points": ["<point 1>", "<point 2>", "<point 3>"],
    "category": "<one of: breaking, analysis, interview, data, human_interest>"
  }}
]
```

## Category Definitions
- **breaking**: Major news announcements, first reports
- **analysis**: Expert commentary, explanations, context
- **interview**: Q&A segments, testimonials, quotes
- **data**: Statistics, poll results, research findings
- **human_interest**: Personal stories, emotional content, community impact

Return ONLY the JSON array, no additional text.'''


def generate_analysis_prompt(segments: List[TranscriptSegment],
                             video_duration: Optional[float] = None) -> str:
    """Generate the LLM prompt for highlight analysis."""
    transcript_text = get_transcript_text(segments, include_timestamps=True, include_speakers=True)

    if video_duration is None and segments:
        video_duration = segments[-1].end_time

    duration_str = format_timestamp(video_duration) if video_duration else "Unknown"

    return ANALYSIS_PROMPT_TEMPLATE.format(
        transcript=transcript_text,
        duration=duration_str
    )


def parse_highlights_response(response: str) -> List[Highlight]:
    """Parse LLM response into Highlight objects."""
    # Try to extract JSON from response
    response = response.strip()

    # Handle markdown code blocks
    if '```json' in response:
        start = response.find('```json') + 7
        end = response.find('```', start)
        response = response[start:end].strip()
    elif '```' in response:
        start = response.find('```') + 3
        end = response.find('```', start)
        response = response[start:end].strip()

    # Parse JSON
    data = json.loads(response)

    if not isinstance(data, list):
        if 'highlights' in data:
            data = data['highlights']
        else:
            raise ValueError("Expected JSON array of highlights")

    highlights = []
    for item in data:
        # Validate required fields
        required = ['start_time', 'end_time', 'title', 'summary', 'key_points', 'category']
        for field_name in required:
            if field_name not in item:
                raise ValueError(f"Missing required field: {field_name}")

        # Validate category
        valid_categories = ['breaking', 'analysis', 'interview', 'data', 'human_interest']
        if item['category'] not in valid_categories:
            item['category'] = 'analysis'  # default fallback

        # Validate duration
        duration = float(item['end_time']) - float(item['start_time'])
        if duration < 15 or duration > 90:
            print(f"Warning: Highlight '{item['title']}' has unusual duration: {duration:.1f}s")

        highlights.append(Highlight.from_dict(item))

    return highlights


def analyze_with_claude(segments: List[TranscriptSegment],
                        api_key: str,
                        video_duration: Optional[float] = None,
                        model: str = "claude-sonnet-4-20250514") -> List[Highlight]:
    """Analyze transcript using Claude API via curl."""
    prompt = generate_analysis_prompt(segments, video_duration)

    # Build API request
    request_body = json.dumps({
        "model": model,
        "max_tokens": 4096,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ]
    })

    # Call Claude API using curl
    result = subprocess.run(
        [
            'curl', '-s', '-X', 'POST',
            'https://api.anthropic.com/v1/messages',
            '-H', 'Content-Type: application/json',
            '-H', f'x-api-key: {api_key}',
            '-H', 'anthropic-version: 2023-06-01',
            '-d', request_body
        ],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        raise RuntimeError(f"API call failed: {result.stderr}")

    response_data = json.loads(result.stdout)

    if 'error' in response_data:
        raise RuntimeError(f"API error: {response_data['error']}")

    # Extract text from response
    content = response_data.get('content', [])
    if not content:
        raise RuntimeError("Empty response from API")

    response_text = content[0].get('text', '')
    return parse_highlights_response(response_text)


def load_highlights(file_path: str) -> List[Highlight]:
    """Load highlights from JSON file."""
    with open(file_path, 'r') as f:
        data = json.load(f)

    if isinstance(data, list):
        return [Highlight.from_dict(h) for h in data]
    elif 'highlights' in data:
        return [Highlight.from_dict(h) for h in data['highlights']]
    else:
        raise ValueError("Invalid highlights JSON format")


def save_highlights(highlights: List[Highlight], file_path: str) -> None:
    """Save highlights to JSON file."""
    with open(file_path, 'w') as f:
        json.dump([h.to_dict() for h in highlights], f, indent=2)
