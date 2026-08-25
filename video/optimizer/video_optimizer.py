#!/usr/bin/env python3
"""
Video Optimizer - Intelligent video compression using FFmpeg

A Pythonic implementation with clean OOP design.
"""

import json
import logging
import subprocess
import shutil
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union, Any
from contextlib import contextmanager
from functools import lru_cache
import enum

# Configure logging with a more Pythonic approach
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class VideoCodec(enum.Enum):
    """Enum for video codecs - more Pythonic than string constants"""
    H264 = 'h264'
    HEVC = 'hevc'
    VP9 = 'vp9'
    AV1 = 'av1'
    
    @classmethod
    def efficient_codecs(cls) -> List['VideoCodec']:
        """Return list of efficient modern codecs"""
        return [cls.H264, cls.HEVC, cls.VP9, cls.AV1]


@dataclass
class VideoInfo:
    """
    Video metadata container using dataclass features.
    
    Python 3.10+ would allow using slots=True for memory efficiency.
    """
    path: Path
    size_mb: float
    duration: float
    width: int
    height: int
    bitrate: int
    codec: str
    fps: float
    
    @property
    def resolution(self) -> Tuple[int, int]:
        """Pythonic property for resolution tuple"""
        return (self.width, self.height)
    
    @property
    def pixels_per_second(self) -> float:
        """Calculate total pixels per second"""
        return self.width * self.height * self.fps
    
    @property
    def bitrate_per_pixel(self) -> float:
        """Calculate bitrate efficiency"""
        return self.bitrate / self.pixels_per_second if self.pixels_per_second > 0 else 0
    
    @property
    def is_efficient_codec(self) -> bool:
        """Check if using an efficient modern codec"""
        return self.codec in [c.value for c in VideoCodec.efficient_codecs()]
    
    def __str__(self) -> str:
        """Human-readable string representation"""
        return f"{self.path.name}: {self.size_mb:.1f}MB @ {self.width}x{self.height} ({self.codec})"


@dataclass
class OptimizationResult:
    """Result of optimization with computed properties"""
    original_size_mb: float
    new_size_mb: float
    optimized: bool
    message: str
    
    @property
    def size_reduction_mb(self) -> float:
        """Amount saved in MB"""
        return self.original_size_mb - self.new_size_mb
    
    @property
    def size_reduction_percent(self) -> float:
        """Percentage reduction"""
        if self.original_size_mb == 0:
            return 0
        return (self.size_reduction_mb / self.original_size_mb) * 100
    
    @property
    def is_significant(self) -> bool:
        """Check if reduction is significant (>5%)"""
        return self.size_reduction_percent > 5


class FFmpegError(Exception):
    """Custom exception for FFmpeg operations"""
    pass


class VideoAnalyzer:
    """
    Video analysis using ffprobe with better error handling.
    
    Using classmethods and staticmethods appropriately.
    """
    
    @staticmethod
    @lru_cache(maxsize=128)
    def _run_ffprobe(file_path: str) -> Dict[str, Any]:
        """
        Cache ffprobe results for repeated calls.
        
        Note: Using str instead of Path for cache key compatibility.
        """
        cmd = [
            'ffprobe', '-v', 'error',
            '-select_streams', 'v:0',
            '-print_format', 'json',
            '-show_format', '-show_streams',
            file_path
        ]
        
        try:
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                check=True,
                timeout=30  # Prevent hanging on corrupted files
            )
            return json.loads(result.stdout)
        except subprocess.TimeoutExpired:
            raise FFmpegError(f"Timeout analyzing {file_path}")
        except subprocess.CalledProcessError as e:
            raise FFmpegError(f"FFprobe failed: {e.stderr}")
        except json.JSONDecodeError:
            raise FFmpegError(f"Invalid ffprobe output for {file_path}")
    
    @classmethod
    def analyze(cls, file_path: Path) -> VideoInfo:
        """
        Analyze video file with Pythonic error handling.
        
        Using classmethod for potential future extension.
        """
        if not file_path.exists():
            raise FileNotFoundError(f"Video file not found: {file_path}")
        
        try:
            data = cls._run_ffprobe(str(file_path))
            
            # Safe dictionary access with defaults
            stream = data.get('streams', [{}])[0]
            format_data = data.get('format', {})
            
            # Parse frame rate more safely
            fps_str = stream.get('r_frame_rate', '0/1')
            try:
                num, den = map(int, fps_str.split('/'))
                fps = num / den if den != 0 else 0
            except (ValueError, ZeroDivisionError):
                fps = 0
            
            return VideoInfo(
                path=file_path,
                size_mb=file_path.stat().st_size / (1024 * 1024),
                duration=float(format_data.get('duration', 0)),
                width=int(stream.get('width', 0)),
                height=int(stream.get('height', 0)),
                bitrate=int(format_data.get('bit_rate', 0)),
                codec=stream.get('codec_name', 'unknown'),
                fps=fps
            )
        except Exception as e:
            logger.error(f"Error analyzing {file_path}: {e}")
            raise


class OptimizationStrategy(ABC):
    """Base strategy with template method pattern"""
    
    @abstractmethod
    def should_optimize(self, video_info: VideoInfo) -> bool:
        """Determine if optimization is needed"""
        
    @abstractmethod
    def get_ffmpeg_params(self, video_info: VideoInfo) -> Dict[str, Any]:
        """Get FFmpeg parameters - renamed for clarity"""
        
    @property
    @abstractmethod
    def name(self) -> str:
        """Strategy name as a property"""
        
    @property
    @abstractmethod
    def description(self) -> str:
        """Strategy description as a property"""
    
    def build_ffmpeg_command(self, input_path: Path, output_path: Path, 
                           video_info: VideoInfo) -> List[str]:
        """
        Template method for building FFmpeg command.
        
        Can be overridden by subclasses for custom behavior.
        """
        params = self.get_ffmpeg_params(video_info)
        cmd = ['ffmpeg', '-i', str(input_path), '-y']
        
        # Use dict.get() for optional parameters
        if codec := params.get('codec'):
            cmd.extend(['-c:v', codec])
        
        if 'width' in params and 'height' in params:
            # Ensure even dimensions using bit manipulation
            width = params['width'] & ~1
            height = params['height'] & ~1
            cmd.extend(['-vf', f'scale={width}:{height}'])
        
        if bitrate := params.get('bitrate'):
            cmd.extend(['-b:v', str(bitrate)])
        
        if crf := params.get('crf'):
            cmd.extend(['-crf', str(crf)])
        
        if preset := params.get('preset'):
            cmd.extend(['-preset', preset])
        
        # Copy audio and subtitles by default
        cmd.extend(['-c:a', 'copy', '-c:s', 'copy'])
        cmd.append(str(output_path))
        
        return cmd


@dataclass
class StandardStrategy(OptimizationStrategy):
    """H.264 optimization using dataclass for configuration"""
    target_bitrate_per_pixel: float = 0.15
    min_size_reduction_percent: float = 10.0
    max_resolution: Tuple[int, int] = (1920, 1080)
    crf: int = 23
    preset: str = 'medium'
    
    @property
    def name(self) -> str:
        return "Standard H.264"
    
    @property
    def description(self) -> str:
        return """Standard H.264 Optimization:
  • Broad compatibility with all devices
  • Smart bitrate calculation
  • Resolution limiting to 1080p
  • Good quality/size balance"""
    
    def should_optimize(self, video_info: VideoInfo) -> bool:
        """Check optimization criteria"""
        # Already efficient codec with good bitrate
        if video_info.is_efficient_codec:
            if video_info.bitrate_per_pixel <= self.target_bitrate_per_pixel:
                return False
        
        # Check resolution limits
        max_width, max_height = self.max_resolution
        if video_info.width > max_width or video_info.height > max_height:
            return True
        
        # Large files always get optimized
        return video_info.size_mb > 100
    
    def get_ffmpeg_params(self, video_info: VideoInfo) -> Dict[str, Any]:
        """Calculate optimization parameters"""
        max_width, max_height = self.max_resolution
        
        # Calculate scaling if needed
        scale_factor = min(
            max_width / video_info.width,
            max_height / video_info.height,
            1.0  # Don't upscale
        )
        
        new_width = int(video_info.width * scale_factor)
        new_height = int(video_info.height * scale_factor)
        
        # Calculate target bitrate
        pixels_per_second = new_width * new_height * video_info.fps
        target_bitrate = int(pixels_per_second * self.target_bitrate_per_pixel)
        
        return {
            'codec': 'libx264',
            'width': new_width,
            'height': new_height,
            'bitrate': target_bitrate,
            'crf': self.crf,
            'preset': self.preset
        }


@dataclass
class HEVCStrategy(OptimizationStrategy):
    """HEVC optimization for maximum compression"""
    crf: int = 28
    preset: str = 'medium'
    min_file_size_mb: float = 50.0
    
    @property
    def name(self) -> str:
        return "HEVC (H.265)"
    
    @property
    def description(self) -> str:
        return """HEVC (H.265) Optimization:
  • 25-50% smaller than H.264
  • Excellent for 4K content
  • Preserves original quality
  • May not work on older devices"""
    
    def should_optimize(self, video_info: VideoInfo) -> bool:
        """Only optimize if not already HEVC and large enough"""
        return (
            video_info.codec != VideoCodec.HEVC.value and 
            video_info.size_mb > self.min_file_size_mb
        )
    
    def get_ffmpeg_params(self, video_info: VideoInfo) -> Dict[str, Any]:
        """HEVC parameters - maintain resolution"""
        return {
            'codec': 'libx265',
            'width': video_info.width,
            'height': video_info.height,
            'crf': self.crf,
            'preset': self.preset
        }


class VideoOptimizer:
    """
    Main optimizer with context managers and better process handling.
    """

    def __init__(self, strategy: OptimizationStrategy, temp_folder: Optional[Path] = None, keep_originals: bool = False):
        self.strategy = strategy
        self.analyzer = VideoAnalyzer()
        self.temp_folder = temp_folder or Path(tempfile.gettempdir())
        self.keep_originals = keep_originals
    
    @contextmanager
    def _temp_output_path(self, input_path: Path):
        """
        Context manager for safe temporary file handling.

        Always uses temp folder (system default or custom).
        """
        # Ensure temp folder exists
        self.temp_folder.mkdir(parents=True, exist_ok=True)
        temp_path = self.temp_folder / f"{input_path.stem}_optimized{input_path.suffix}"

        try:
            yield temp_path
        finally:
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except Exception as e:
                    logger.warning(f"Failed to cleanup temp file: {e}")
    
    def _run_ffmpeg_with_progress(self, cmd: List[str]) -> None:
        """
        Run FFmpeg with real-time progress output.
        
        More Pythonic subprocess handling.
        """
        with subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            bufsize=1  # Line buffered
        ) as process:
            
            # Process stderr for progress
            for line in process.stderr:
                if 'time=' in line and 'speed=' in line:
                    # Extract progress info
                    parts = line.split()
                    time_part = next((p for p in parts if p.startswith('time=')), None)
                    speed_part = next((p for p in parts if p.startswith('speed=')), None)
                    
                    if time_part and speed_part:
                        time_str = time_part.split('=')[1]
                        speed_str = speed_part.split('=')[1]
                        print(f"\r  Progress: {time_str} | Speed: {speed_str}", 
                              end='', flush=True)
            
            # Wait for completion
            return_code = process.wait()
            print()  # New line after progress
            
            if return_code != 0:
                _, stderr = process.communicate()
                raise FFmpegError(f"FFmpeg failed: {stderr}")
    
    def optimize(self, input_path: Path,
                output_path: Optional[Path] = None) -> OptimizationResult:
        """
        Optimize a video file with proper error handling.

        Always uses temp folder workflow: copy to temp, process, copy back.
        """
        try:
            # Analyze input
            video_info = self.analyzer.analyze(input_path)
            logger.info(f"Analyzing {video_info}")

            # Check if optimization needed
            if not self.strategy.should_optimize(video_info):
                return OptimizationResult(
                    original_size_mb=video_info.size_mb,
                    new_size_mb=video_info.size_mb,
                    optimized=False,
                    message="Already optimized or doesn't meet criteria"
                )

            # Copy to temp folder
            self.temp_folder.mkdir(parents=True, exist_ok=True)
            temp_input_path = self.temp_folder / input_path.name
            logger.info(f"Copying to temp folder: {temp_input_path}")
            shutil.copy2(input_path, temp_input_path)

            try:
                # Use context manager for temp output file
                with self._temp_output_path(temp_input_path) as temp_output_path:
                    # Build and run command
                    cmd = self.strategy.build_ffmpeg_command(
                        temp_input_path, temp_output_path, video_info
                    )

                    logger.info(f"Optimizing with {self.strategy.name}...")
                    self._run_ffmpeg_with_progress(cmd)

                    # Check results
                    new_size_mb = temp_output_path.stat().st_size / (1024 * 1024)
                    result = OptimizationResult(
                        original_size_mb=video_info.size_mb,
                        new_size_mb=new_size_mb,
                        optimized=True,
                        message=f"Optimized with {self.strategy.name}"
                    )

                    # Only keep if significant reduction
                    if result.is_significant:
                        # Determine final output path
                        if output_path:
                            final_path = output_path
                        elif self.keep_originals:
                            final_path = input_path.with_stem(f"{input_path.stem}_optimized")
                        else:
                            final_path = input_path

                        # Copy optimized file back to final location
                        logger.info(f"Copying optimized file to: {final_path}")
                        shutil.copy2(temp_output_path, final_path)

                        return result
                    else:
                        return OptimizationResult(
                            original_size_mb=video_info.size_mb,
                            new_size_mb=new_size_mb,
                            optimized=False,
                            message="Minimal size reduction"
                        )
            finally:
                # Clean up temp input file
                if temp_input_path.exists():
                    try:
                        temp_input_path.unlink()
                    except Exception as e:
                        logger.warning(f"Failed to cleanup temp input file: {e}")

        except Exception as e:
            logger.error(f"Optimization failed for {input_path}: {e}")
            raise


class OptimizationHistory:
    """
    Separate class for managing optimization history.
    
    Single Responsibility Principle.
    """
    
    def __init__(self, history_file: Path = Path('.video_optimization_history.json')):
        self.history_file = history_file
        self._cache = self._load()
    
    def _load(self) -> set:
        """Load history from disk"""
        if self.history_file.exists():
            try:
                with self.history_file.open() as f:
                    return set(json.load(f))
            except (json.JSONDecodeError, IOError):
                logger.warning("Failed to load history, starting fresh")
        return set()
    
    def save(self) -> None:
        """Save history to disk"""
        try:
            with self.history_file.open('w') as f:
                json.dump(list(self._cache), f, indent=2)
        except IOError as e:
            logger.error(f"Failed to save history: {e}")
    
    def is_processed(self, file_path: Path) -> bool:
        """Check if file was processed"""
        stat = file_path.stat()
        key = f"{file_path}_{stat.st_size}_{stat.st_mtime}"
        return key in self._cache
    
    def mark_processed(self, file_path: Path) -> None:
        """Mark file as processed"""
        stat = file_path.stat()
        key = f"{file_path}_{stat.st_size}_{stat.st_mtime}"
        self._cache.add(key)
    
    def __enter__(self):
        """Context manager entry"""
        return self
    
    def __exit__(self, *args):
        """Context manager exit - auto-save"""
        self.save()


class DirectoryOptimizer:
    """
    Batch optimization with iterator pattern and context managers.
    """

    def __init__(self, strategy: OptimizationStrategy, temp_folder: Optional[Path] = None, keep_originals: bool = False):
        self.optimizer = VideoOptimizer(strategy, temp_folder, keep_originals)
        self.strategy = strategy
        self.temp_folder = temp_folder
        self.keep_originals = keep_originals
    
    def find_videos(self, directory: Path, 
                   recursive: bool = True,
                   extensions: Tuple[str, ...] = ('.mp4', '.mkv', '.avi')) -> List[Path]:
        """
        Find video files with multiple extension support.
        
        More flexible than hardcoded '*.mp4'.
        """
        pattern = '**/*' if recursive else '*'
        return [
            p for p in directory.glob(pattern)
            if p.suffix.lower() in extensions and p.is_file()
        ]
    
    def optimize_directory(self, directory: Path, 
                         recursive: bool = True,
                         dry_run: bool = False) -> List[Tuple[Path, OptimizationResult]]:
        """
        Optimize all videos in directory with better structure.
        """
        video_files = self.find_videos(directory, recursive)
        logger.info(f"Found {len(video_files)} video files")
        
        if dry_run:
            return self._dry_run_analysis(video_files)
        
        results = []
        
        # Use context manager for history
        with OptimizationHistory() as history:
            for video_file in video_files:
                if history.is_processed(video_file):
                    logger.info(f"Skipping {video_file.name} - already processed")
                    continue
                
                try:
                    result = self.optimizer.optimize(video_file)
                    results.append((video_file, result))
                    
                    if result.optimized:
                        history.mark_processed(video_file)
                        self._log_success(video_file, result)
                    else:
                        logger.info(f"- {video_file.name}: {result.message}")
                        
                except Exception as e:
                    logger.error(f"Failed to optimize {video_file}: {e}")
                    # Continue with next file
        
        return results
    
    def _dry_run_analysis(self, video_files: List[Path]) -> List[Tuple[Path, OptimizationResult]]:
        """Analyze what would happen without optimizing"""
        results = []
        analyzer = VideoAnalyzer()
        
        for video_file in video_files:
            try:
                info = analyzer.analyze(video_file)
                would_optimize = self.strategy.should_optimize(info)
                
                result = OptimizationResult(
                    original_size_mb=info.size_mb,
                    new_size_mb=info.size_mb,
                    optimized=would_optimize,
                    message="Would optimize" if would_optimize else "Would skip"
                )
                
                results.append((video_file, result))
                
                status = "✓" if would_optimize else "-"
                logger.info(f"{status} {video_file.name}: {info}")
                
            except Exception as e:
                logger.error(f"Error analyzing {video_file}: {e}")
        
        return results
    
    def _log_success(self, video_file: Path, result: OptimizationResult) -> None:
        """Log successful optimization with rich formatting"""
        logger.info(
            f"✓ {video_file.name}: "
            f"{result.original_size_mb:.1f}MB → {result.new_size_mb:.1f}MB "
            f"(saved {result.size_reduction_mb:.1f}MB, "
            f"{result.size_reduction_percent:.1f}%)"
        )


# Strategy factory for cleaner CLI
STRATEGIES = {
    'standard': StandardStrategy,
    'hevc': HEVCStrategy,
}


def create_strategy(name: str, **kwargs) -> OptimizationStrategy:
    """Factory function for creating strategies"""
    if name not in STRATEGIES:
        raise ValueError(f"Unknown strategy: {name}")
    
    strategy_class = STRATEGIES[name]
    
    # Filter kwargs to only include valid parameters
    import inspect
    sig = inspect.signature(strategy_class)
    valid_kwargs = {
        k: v for k, v in kwargs.items() 
        if k in sig.parameters
    }
    
    return strategy_class(**valid_kwargs)


def print_strategies() -> None:
    """Print available strategies"""
    print("🎬 Video Optimizer - Available Strategies\n")
    
    for name, strategy_class in STRATEGIES.items():
        instance = strategy_class()
        print(f"{name.upper()}: {instance.name}")
        print(instance.description)
        print()


def main() -> int:
    """Main CLI entry point with cleaner structure"""
    import argparse
    import sys
    
    # Handle help command separately
    if len(sys.argv) > 1 and sys.argv[1] == 'help':
        if len(sys.argv) > 2 and sys.argv[2] == 'strategies':
            print_strategies()
        else:
            print("Usage: video_optimizer.py <directory> [options]")
            print("       video_optimizer.py help strategies")
        return 0
    
    parser = argparse.ArgumentParser(
        description="Optimize video files using FFmpeg",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument('directory', type=Path, help='Directory to process')
    parser.add_argument('-s', '--strategy', choices=STRATEGIES.keys(), default='standard')
    parser.add_argument('--crf', type=int, help='CRF value')
    parser.add_argument('--max-width', type=int, help='Maximum width')
    parser.add_argument('--max-height', type=int, help='Maximum height')
    parser.add_argument('--target-bitrate', type=float, help='Target bitrate per pixel')
    parser.add_argument('--temp-folder', type=Path, help='Temporary folder for processing (default: system temp folder)')
    parser.add_argument('--keep-originals', action='store_true', help='Keep original files and add _optimized suffix')
    parser.add_argument('-r', '--recursive', action='store_true', default=True)
    parser.add_argument('--no-recursive', dest='recursive', action='store_false')
    parser.add_argument('-d', '--dry-run', action='store_true')
    
    args = parser.parse_args()
    
    # Validate directory
    if not args.directory.exists():
        print(f"Error: Directory '{args.directory}' not found")
        return 1
    
    # Build strategy kwargs
    kwargs = {}
    if args.crf is not None:
        kwargs['crf'] = args.crf
    if args.max_width and args.max_height:
        kwargs['max_resolution'] = (args.max_width, args.max_height)
    if args.target_bitrate:
        kwargs['target_bitrate_per_pixel'] = args.target_bitrate
    
    try:
        # Create strategy and optimizer
        strategy = create_strategy(args.strategy, **kwargs)
        optimizer = DirectoryOptimizer(strategy, args.temp_folder, args.keep_originals)

        print(f"🎬 Video Optimizer")
        print(f"Directory: {args.directory.absolute()}")
        print(f"Strategy: {strategy.name}")
        print(f"Mode: {'Dry run' if args.dry_run else 'Optimize'}")
        temp_folder_display = args.temp_folder.absolute() if args.temp_folder else Path(tempfile.gettempdir())
        print(f"Temp folder: {temp_folder_display}")
        if args.keep_originals:
            print(f"Keep originals: Yes (adds _optimized suffix)")
        print("-" * 50)
        
        # Run optimization
        results = optimizer.optimize_directory(
            args.directory,
            recursive=args.recursive,
            dry_run=args.dry_run
        )
        
        # Print summary
        if not args.dry_run:
            optimized = [r for _, r in results if r.optimized]
            if optimized:
                total_saved = sum(r.size_reduction_mb for r in optimized)
                print(f"\n✨ Optimization Complete!")
                print(f"Files optimized: {len(optimized)}/{len(results)}")
                print(f"Space saved: {total_saved:.1f}MB")
        
        return 0
        
    except KeyboardInterrupt:
        print("\n⚠️  Cancelled by user")
        return 1
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        return 1


if __name__ == '__main__':
    exit(main())