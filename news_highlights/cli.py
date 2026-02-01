"""Command-line interface for news video highlights."""

import argparse
import json
import os
import sys
from pathlib import Path

from .transcript_parser import parse_transcript, get_transcript_text
from .highlight_analyzer import (
    generate_analysis_prompt, analyze_with_claude,
    load_highlights, save_highlights
)
from .video_processor import process_all_highlights, get_video_info


def cmd_analyze(args):
    """Generate LLM prompt for highlight analysis."""
    video_path = args.video
    transcript_path = args.transcript

    # Validate inputs
    if not Path(video_path).exists():
        print(f"Error: Video file not found: {video_path}", file=sys.stderr)
        return 1

    if not Path(transcript_path).exists():
        print(f"Error: Transcript file not found: {transcript_path}", file=sys.stderr)
        return 1

    # Get video duration
    try:
        video_info = get_video_info(video_path)
        duration = video_info['duration']
    except Exception:
        duration = None

    # Parse transcript
    print(f"Parsing transcript: {transcript_path}", file=sys.stderr)
    segments = parse_transcript(transcript_path)
    print(f"Found {len(segments)} transcript segments", file=sys.stderr)

    # Generate prompt
    prompt = generate_analysis_prompt(segments, duration)

    # Output prompt
    if args.output:
        with open(args.output, 'w') as f:
            f.write(prompt)
        print(f"Prompt saved to: {args.output}", file=sys.stderr)
    else:
        print(prompt)

    return 0


def cmd_generate(args):
    """Generate shorts from video using highlights JSON."""
    video_path = args.video
    highlights_path = args.highlights
    output_dir = args.output

    # Validate inputs
    if not Path(video_path).exists():
        print(f"Error: Video file not found: {video_path}", file=sys.stderr)
        return 1

    if not Path(highlights_path).exists():
        print(f"Error: Highlights file not found: {highlights_path}", file=sys.stderr)
        return 1

    # Load highlights
    print(f"Loading highlights from: {highlights_path}")
    highlights = load_highlights(highlights_path)
    print(f"Found {len(highlights)} highlights")

    # Validate highlights against video duration
    try:
        video_info = get_video_info(video_path)
        video_duration = video_info['duration']
        print(f"Video duration: {video_duration:.1f}s")

        # Filter out highlights that exceed video duration
        valid_highlights = []
        for h in highlights:
            if h.end_time <= video_duration:
                valid_highlights.append(h)
            else:
                print(f"Warning: Skipping highlight '{h.title}' "
                      f"(end time {h.end_time:.1f}s exceeds video duration)")
        highlights = valid_highlights
    except Exception as e:
        print(f"Warning: Could not validate video duration: {e}")

    if not highlights:
        print("No valid highlights to process")
        return 1

    # Process highlights
    try:
        output_paths = process_all_highlights(video_path, highlights, output_dir)
        print(f"\nGenerated {len(output_paths)} short videos in: {output_dir}")
        for path in output_paths:
            print(f"  - {Path(path).name}")
        return 0
    except Exception as e:
        print(f"Error generating shorts: {e}", file=sys.stderr)
        return 1


def cmd_auto(args):
    """Full automatic pipeline: analyze transcript and generate shorts."""
    video_path = args.video
    transcript_path = args.transcript
    api_key = args.api_key or os.environ.get('ANTHROPIC_API_KEY')
    output_dir = args.output
    model = args.model

    # Validate API key
    if not api_key:
        print("Error: API key required. Use --api-key or set ANTHROPIC_API_KEY",
              file=sys.stderr)
        return 1

    # Validate inputs
    if not Path(video_path).exists():
        print(f"Error: Video file not found: {video_path}", file=sys.stderr)
        return 1

    if not Path(transcript_path).exists():
        print(f"Error: Transcript file not found: {transcript_path}", file=sys.stderr)
        return 1

    # Get video info
    print(f"Analyzing video: {video_path}")
    try:
        video_info = get_video_info(video_path)
        print(f"  Resolution: {video_info['width']}x{video_info['height']}")
        print(f"  Duration: {video_info['duration']:.1f}s")
    except Exception as e:
        print(f"Warning: Could not get video info: {e}")
        video_info = {'duration': None}

    # Parse transcript
    print(f"\nParsing transcript: {transcript_path}")
    segments = parse_transcript(transcript_path)
    print(f"  Found {len(segments)} segments")

    # Analyze with Claude
    print(f"\nAnalyzing with Claude ({model})...")
    try:
        highlights = analyze_with_claude(
            segments,
            api_key,
            video_info.get('duration'),
            model
        )
        print(f"  Identified {len(highlights)} highlights:")
        for i, h in enumerate(highlights):
            print(f"    {i + 1}. [{h.category}] {h.title} "
                  f"({h.start_time:.1f}s - {h.end_time:.1f}s)")
    except Exception as e:
        print(f"Error analyzing transcript: {e}", file=sys.stderr)
        return 1

    # Save highlights JSON for reference
    highlights_path = Path(output_dir) / "highlights.json"
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    save_highlights(highlights, str(highlights_path))
    print(f"\nSaved highlights to: {highlights_path}")

    # Generate shorts
    print("\nGenerating short videos...")
    try:
        output_paths = process_all_highlights(video_path, highlights, output_dir)
        print(f"\n{'=' * 50}")
        print(f"SUCCESS: Generated {len(output_paths)} short videos")
        print(f"Output directory: {output_dir}")
        print(f"{'=' * 50}")
        return 0
    except Exception as e:
        print(f"Error generating shorts: {e}", file=sys.stderr)
        return 1


def main():
    """Main entry point for CLI."""
    parser = argparse.ArgumentParser(
        description='News Video Highlights - Create shorts from news videos',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  # Generate LLM prompt for manual analysis
  %(prog)s analyze video.mp4 transcript.srt > prompt.txt

  # Generate shorts from pre-made highlights JSON
  %(prog)s generate video.mp4 highlights.json -o shorts/

  # Full automatic pipeline with Claude API
  %(prog)s auto video.mp4 transcript.srt --api-key YOUR_KEY

  # Using environment variable for API key
  export ANTHROPIC_API_KEY=your_key
  %(prog)s auto video.mp4 transcript.srt
'''
    )

    subparsers = parser.add_subparsers(dest='command', help='Commands')

    # Analyze command
    analyze_parser = subparsers.add_parser(
        'analyze',
        help='Generate LLM prompt for highlight analysis'
    )
    analyze_parser.add_argument('video', help='Path to video file (mp4)')
    analyze_parser.add_argument('transcript', help='Path to transcript (srt/vtt/json)')
    analyze_parser.add_argument('-o', '--output', help='Output file for prompt')

    # Generate command
    generate_parser = subparsers.add_parser(
        'generate',
        help='Generate shorts from highlights JSON'
    )
    generate_parser.add_argument('video', help='Path to video file (mp4)')
    generate_parser.add_argument('highlights', help='Path to highlights JSON')
    generate_parser.add_argument(
        '-o', '--output',
        default='shorts_output',
        help='Output directory (default: shorts_output)'
    )

    # Auto command
    auto_parser = subparsers.add_parser(
        'auto',
        help='Full automatic pipeline with Claude API'
    )
    auto_parser.add_argument('video', help='Path to video file (mp4)')
    auto_parser.add_argument('transcript', help='Path to transcript (srt/vtt/json)')
    auto_parser.add_argument(
        '--api-key',
        help='Anthropic API key (or set ANTHROPIC_API_KEY env var)'
    )
    auto_parser.add_argument(
        '-o', '--output',
        default='shorts_output',
        help='Output directory (default: shorts_output)'
    )
    auto_parser.add_argument(
        '--model',
        default='claude-sonnet-4-20250514',
        help='Claude model to use (default: claude-sonnet-4-20250514)'
    )

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return 1

    if args.command == 'analyze':
        return cmd_analyze(args)
    elif args.command == 'generate':
        return cmd_generate(args)
    elif args.command == 'auto':
        return cmd_auto(args)

    return 0


if __name__ == '__main__':
    sys.exit(main())
