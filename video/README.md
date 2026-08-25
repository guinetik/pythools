# Video Optimizer 🎬

Intelligent batch video compression using FFmpeg with multiple encoding strategies.

- Reduces file sizes by 30-70% while maintaining quality
- Supports H.264 and HEVC/H.265 encoding
- Always uses temp folder processing for safety
- Idempotent - won't re-process optimized videos

## Installation

```bash
# Install FFmpeg
# Windows: choco install ffmpeg
# Mac: brew install ffmpeg
# Linux: sudo apt install ffmpeg

# No Python dependencies - uses standard library only
```

## Basic Usage

```bash
# Optimize all videos in directory
python optimizer/video_optimizer.py /path/to/videos/

# Preview what would be optimized
python optimizer/video_optimizer.py /path/to/videos/ --dry-run

# Keep originals and create _optimized versions
python optimizer/video_optimizer.py /path/to/videos/ --keep-originals
```
