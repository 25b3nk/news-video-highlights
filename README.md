# News Video Highlights

A CLI tool that automatically identifies and extracts highlights from news videos, converting them into YouTube Shorts format with text overlays.

## Features

- **Transcript Parsing**: Supports SRT, VTT, and JSON transcript formats
- **AI-Powered Analysis**: Uses Claude API to identify the best 3-5 highlights
- **Smart Selection Criteria**: Finds breaking news, emotional moments, surprising stats, and quotable statements
- **YouTube Shorts Format**: Converts clips to 9:16 aspect ratio (1080x1920) via center-cropping
- **Text Overlays**: Adds titles, category badges, and animated key points using moviepy

## Installation

### Prerequisites

- Python 3.8+
- FFmpeg (must be installed and in PATH)
- ImageMagick (for moviepy text rendering)

#### Install FFmpeg

```bash
# Ubuntu/Debian
sudo apt install ffmpeg

# macOS
brew install ffmpeg

# Windows
choco install ffmpeg
```

#### Install ImageMagick

```bash
# Ubuntu/Debian
sudo apt install imagemagick

# macOS
brew install imagemagick

# Windows
choco install imagemagick
```

### Install Package

```bash
# Clone and install
git clone <repository-url>
cd news-video-highlights
pip install -e .

# Or just install dependencies
pip install -r requirements.txt
```

## Usage

### CLI Commands

#### 1. Analyze - Generate LLM Prompt

Generate a prompt for manual LLM analysis:

```bash
# Output prompt to stdout
news-highlights analyze video.mp4 transcript.srt

# Save prompt to file
news-highlights analyze video.mp4 transcript.srt -o prompt.txt
```

You can then paste this prompt into Claude or another LLM to get the highlights JSON.

#### 2. Generate - Create Shorts from Highlights JSON

Create short videos from a pre-made highlights JSON file:

```bash
# Use default output directory (shorts_output/)
news-highlights generate video.mp4 highlights.json

# Specify output directory
news-highlights generate video.mp4 highlights.json -o my_shorts/
```

#### 3. Auto - Full Pipeline with Claude API

Run the complete pipeline automatically:

```bash
# Using --api-key flag
news-highlights auto video.mp4 transcript.srt --api-key YOUR_API_KEY

# Using environment variable
export ANTHROPIC_API_KEY=your_key
news-highlights auto video.mp4 transcript.srt

# Specify output directory and model
news-highlights auto video.mp4 transcript.srt -o output/ --model claude-sonnet-4-20250514
```

### Python API

```python
from news_highlights.transcript_parser import parse_transcript
from news_highlights.highlight_analyzer import (
    generate_analysis_prompt,
    analyze_with_claude,
    load_highlights
)
from news_highlights.video_processor import process_all_highlights

# Parse transcript
segments = parse_transcript("transcript.srt")

# Option 1: Generate prompt for manual analysis
prompt = generate_analysis_prompt(segments, video_duration=300.0)
print(prompt)

# Option 2: Analyze with Claude API
highlights = analyze_with_claude(segments, api_key="your-key")

# Option 3: Load existing highlights
highlights = load_highlights("highlights.json")

# Generate shorts
output_paths = process_all_highlights("video.mp4", highlights, "output/")
```

## File Formats

### Transcript Formats

#### SRT (SubRip)

```srt
1
00:00:00,000 --> 00:00:05,500
[ANCHOR]: Good evening, I'm Sarah Mitchell with breaking news tonight.

2
00:00:05,500 --> 00:00:12,000
[ANCHOR]: We have just received word that the city council has approved a landmark climate initiative.
```

#### VTT (WebVTT)

```vtt
WEBVTT

00:00:00.000 --> 00:00:05.500
<v Anchor>Good evening, I'm Sarah Mitchell with breaking news tonight.

00:00:05.500 --> 00:00:12.000
<v Anchor>We have just received word that the city council has approved a landmark climate initiative.
```

#### JSON

```json
{
  "segments": [
    {
      "start_time": 0.0,
      "end_time": 5.5,
      "text": "Good evening, I'm Sarah Mitchell with breaking news tonight.",
      "speaker": "Anchor"
    }
  ]
}
```

### Highlights JSON Format

```json
[
  {
    "start_time": 0.0,
    "end_time": 48.5,
    "title": "City Approves Historic $500M Climate Plan",
    "summary": "Breaking news coverage of the city council's landmark vote.",
    "key_points": [
      "Council votes 8-1 for $500M climate initiative",
      "Solar panels on all public buildings in 3 years",
      "500 electric buses to replace diesel fleet"
    ],
    "category": "breaking"
  }
]
```

### Categories

| Category | Color | Description |
|----------|-------|-------------|
| `breaking` | Red | Major news announcements, first reports |
| `analysis` | Blue | Expert commentary, explanations |
| `interview` | Green | Q&A segments, testimonials |
| `data` | Orange | Statistics, poll results, research |
| `human_interest` | Purple | Personal stories, emotional content |

## Output

Each highlight generates a short video with:

- **9:16 aspect ratio** (1080x1920) - optimized for YouTube Shorts/TikTok/Reels
- **Title overlay** at top (64pt white text with black stroke)
- **Category badge** below title (color-coded)
- **Key points** appearing sequentially in lower third

Output files are named: `short_01_Title_Here.mp4`

## Examples

See the `samples/` directory for example files:

- `samples/transcript.srt` - Example SRT transcript
- `samples/transcript.vtt` - Example VTT transcript
- `samples/transcript.json` - Example JSON transcript
- `samples/highlights.json` - Example highlights output

## Requirements

- Python 3.8+
- FFmpeg
- ImageMagick
- moviepy >= 1.0.3
- Anthropic API key (for `auto` command)

## License

MIT License
