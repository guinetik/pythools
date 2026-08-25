# Pythools 🐍🔧

A collection of Python utilities I built to solve everyday digital computing problems. Started when I needed to compress massive video files eating up storage space, but designed to grow into a comprehensive toolkit.

# Tools

## Video Tools

Video files are storage hogs. Modern phones shoot 4K, security cameras record 24/7, and cloud storage costs add up fast. These tools help you reclaim disk space without losing quality.

### Video Optimizer

Intelligent video compression tool using FFmpeg. Automatically analyzes your videos and applies the optimal compression settings to reduce file sizes by 30-70% while maintaining visual quality.

#### Quick Start

```bash
# Basic optimization (uses system temp folder)
python video/optimizer/video_optimizer.py ~/Videos/

# Preview changes first
python video/optimizer/video_optimizer.py ~/Videos/ --dry-run

# Keep original files (adds _optimized suffix)
python video/optimizer/video_optimizer.py ~/Videos/ --keep-originals

# Use custom temp folder
python video/optimizer/video_optimizer.py ~/Videos/ --temp-folder /fast/temp
```

#### Features

- **Smart optimization**: Only processes files that benefit from compression
- **Multiple strategies**: H.264 (standard) and HEVC/H.265 support
- **Temp folder processing**: Always uses temp storage for safety
- **Batch processing**: Handles entire directories recursively
- **Idempotent**: Won't re-process already optimized videos

## Requirements

- Python 3.7+
- FFmpeg installed and in PATH

See [video optimizer documentation](./video/optimizer/) for detailed usage.

## Android Tools

Getting data off an Android phone should be easy. It isn't — not when the USB link keeps dropping, filenames have accents, or the screen is broken and every retry costs you gigabytes. These tools make it reliable.

### adb Pull (Resilient)

A recursive Android → PC file puller for the worst case. Born from an actual Galaxy Z Fold3 recovery (dead touchscreen, ~39 GB dragged off over a connection that kept dropping mid-transfer). Where plain `adb pull` restarts from zero on every drop, this resumes, self-heals, and verifies.

#### Quick Start

```bash
# Pull folders and verify every file at the end (run from PowerShell/cmd on Windows)
python android/adb/pull.py /sdcard/DCIM /sdcard/Pictures --dest ./backup

# Everything on internal storage
python android/adb/pull.py /sdcard --dest ./backup

# Preview what would be pulled, copy nothing
python android/adb/pull.py /sdcard/DCIM --dest ./backup --dry-run

# Re-check an existing backup against the phone
python android/adb/pull.py /sdcard/DCIM --dest ./backup --verify-only
```

#### Features

- **Resumable**: skips files already on disk with a matching size — a drop costs seconds, not gigabytes
- **Self-healing**: auto `adb reconnect` → `kill-server`/`start-server` when the device vanishes mid-transfer
- **Per-file timeout**: a hung pull is killed and retried instead of freezing the whole run
- **Verified**: compares every file's size on phone vs PC and reports any misses
- **Handles nasty filenames**: accents/spaces, plus Windows trailing-dot normalization, with an on-device ASCII-staging fallback

Requires `adb` in PATH with USB debugging authorized. Standard library only — no pip dependencies.

See [adb pull documentation](./android/adb/) for options, exit codes, and the Git Bash `/sdcard` path caveat.

## Environment Tools

### Gimme Conda

Provisions a conda environment with Jupyter Lab for a project folder: optional Miniconda install, packages from `environment.yml` or a default/minimal set, kernel registration, and a launch script.

```bash
python environment/gimmeconda.py ./my-project
python environment/gimmeconda.py ./my-project --minimal --no-launch
```

See [gimmeconda documentation](./docs/gimmeconda.md) for CLI options, package sets, and troubleshooting.

## License

MIT License
