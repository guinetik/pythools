# Video Optimizer API Documentation 🎬

Detailed usage and configuration for the intelligent video compression tool.

## ✨ Core Features

- **Temp Folder Processing**: Always copies to temp, processes, then copies back
- **Smart Analysis**: Only optimizes files that will benefit (>5% reduction)
- **Multiple Strategies**: H.264 (standard) and HEVC/H.265 (maximum compression)
- **Idempotent Processing**: Tracks optimized files to prevent reprocessing
- **Batch Operations**: Handles entire directory trees
- **Progress Monitoring**: Real-time FFmpeg progress display

## 🚀 Quick Start

## 🚀 Prerequisites

- **Python 3.7+**
- **FFmpeg** in system PATH
- **Write access** to temp directory

```bash
# Verify FFmpeg installation
ffmpeg -version
```

## 📝 Command Line API

```bash
python video_optimizer.py <directory> [options]
```

### Core Parameters

```bash
# Basic optimization (uses system temp folder)
python video_optimizer.py /videos/

# Use custom temp folder for processing
python video_optimizer.py /videos/ --temp-folder /fast/nvme/temp

# Keep original files (creates filename_optimized.mp4)
python video_optimizer.py /videos/ --keep-originals

# Preview mode - shows what would be optimized
python video_optimizer.py /videos/ --dry-run
```

## 📖 Detailed Usage

### All Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `directory` | Path | Required | Directory to process |
| `--strategy` | Choice | `standard` | `standard` (H.264) or `hevc` (H.265) |
| `--temp-folder` | Path | System temp | Custom temporary folder for processing |
| `--keep-originals` | Flag | False | Keep originals, create `_optimized` versions |
| `--crf` | Integer | 23 | Quality setting (0-51, lower = better) |
| `--max-width` | Integer | 1920 | Maximum output width |
| `--max-height` | Integer | 1080 | Maximum output height |
| `--target-bitrate` | Float | 0.15 | Target bitrate per pixel |
| `--recursive` | Flag | True | Process subdirectories |
| `--no-recursive` | Flag | False | Only process specified directory |
| `--dry-run` | Flag | False | Preview mode only |

## 🛠️ Optimization Strategies

### Standard (H.264) - Default
- **Compatibility**: Universal (all devices/browsers)
- **Speed**: Fast encoding
- **Compression**: Good (30-50% reduction)
- **Use case**: Web streaming, general purpose

### HEVC (H.265)
- **Compatibility**: Modern devices only
- **Speed**: Slower encoding
- **Compression**: Excellent (40-70% reduction)
- **Use case**: Archive storage, 4K content

```bash
# View available strategies
python video_optimizer.py help strategies
```

## 💡 Usage Examples

```bash
# Web streaming optimization
python video_optimizer.py videos/ --strategy standard --max-width 1920 --crf 23

# Maximum compression for archival
python video_optimizer.py videos/ --strategy hevc --crf 28 --temp-folder /fast/temp

# Mobile-friendly with original preservation
python video_optimizer.py videos/ --max-width 1280 --max-height 720 --keep-originals

# Process single directory only
python video_optimizer.py videos/ --no-recursive

# Safe preview before processing
python video_optimizer.py videos/ --dry-run --strategy hevc
```

## 🔧 Processing Workflow

1. **Copy to Temp**: Original file copied to temp folder (system or custom)
2. **Analysis**: FFprobe examines codec, bitrate, resolution, duration
3. **Decision**: Strategy determines if optimization beneficial (>5% reduction expected)
4. **Processing**: FFmpeg encodes in temp folder with progress display
5. **Validation**: Verifies actual size reduction meets threshold
6. **Copy Back**: Optimized file copied to final location (overwrite or `_optimized`)
7. **Cleanup**: Temp files automatically removed
8. **History**: Tracks processed files in `.video_optimization_history.json`

## 📊 Sample Output

```
🎬 Video Optimizer
Directory: /home/user/videos
Strategy: Standard H.264
Mode: Optimize
Temp folder: /tmp
Keep originals: Yes (adds _optimized suffix)
--------------------------------------------------

🔍 Searching for *.mp4 files...
Found 3 video files to process

Analyzing vacation.mp4: 1523.45MB @ 3840x2160 (h264)
Copying to temp folder: /tmp/vacation.mp4
Optimizing with Standard H.264...
  Progress: 00:02:34.12 | Speed: 1.23x
Copying optimized file to: /home/user/videos/vacation_optimized.mp4
✓ vacation.mp4: 1523.45MB → 423.12MB (saved 1100.33MB, 72.2%)

✨ Optimization Complete!
Files optimized: 2/3
Space saved: 1456.78MB
```

## 🎯 Pro Tips

- **Always preview first**: Use `--dry-run` to see potential savings
- **Custom temp for speed**: Use `--temp-folder` on fastest drive (NVMe SSD)
- **HEVC trade-offs**: Better compression but slower encoding and limited compatibility
- **CRF quality scale**: 18=visually lossless, 23=default, 28=lower quality
- **Preserve originals**: Use `--keep-originals` for safety during testing
- **Batch processing**: Tool automatically skips already-processed files

## 🐛 Troubleshooting

| Issue | Solution |
|-------|----------|
| `FFmpeg not found` | Install FFmpeg and add to system PATH |
| `Permission denied` | Ensure write access to target and temp directories |
| `Out of space` | Free space in temp folder (needs ~2x largest file size) |
| `Process hangs` | Check FFmpeg process, may need to restart |
| `Files not processed` | Check `.video_optimization_history.json` for already-processed files |

## 🧹 Cleanup

Use the PowerShell cleanup script to remove `_optimized` files:

```powershell
# Remove all _optimized.mp4 files
..\..\scripts\cleanup.ps1

# Preview what would be deleted
..\..\scripts\cleanup.ps1 -DryRun

# Clean specific directory
..\..\scripts\cleanup.ps1 -Path C:\Videos
```
