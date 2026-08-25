#!/usr/bin/env python3
"""
Find Same Size Files - Identify and manage duplicate-sized files

A utility to find files with identical sizes in a directory,
which may indicate duplicates or redundant content.
"""

import argparse
import logging
import os
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class FileSizeAnalyzer:
    """
    Analyzer for finding files with the same size.
    
    Provides methods to scan directories and identify files with identical sizes,
    which can help identify potential duplicates or redundant files.
    """
    
    def __init__(self, directory: Union[str, Path], recursive: bool = False):
        """
        Initialize the analyzer.
        
        Args:
            directory: Path to the directory to scan
            recursive: If True, scan subdirectories as well
        """
        self.directory = Path(directory)
        self.recursive = recursive
        self._validate_directory()
    
    def _validate_directory(self) -> None:
        """
        Validate that the directory exists and is accessible.
        
        Raises:
            FileNotFoundError: If directory doesn't exist
            ValueError: If path is not a directory
        """
        if not self.directory.exists():
            raise FileNotFoundError(f"Directory '{self.directory}' does not exist")
        
        if not self.directory.is_dir():
            raise ValueError(f"'{self.directory}' is not a directory")
    
    def find_files_with_same_size(self) -> Dict[int, List[Tuple[str, float]]]:
        """
        Find files with the same size in the directory.
        
        Returns:
            Dictionary mapping file sizes to lists of tuples (file_path, mtime)
        """
        size_to_files: Dict[int, List[Tuple[str, float]]] = defaultdict(list)
        
        # Get files based on recursive flag
        pattern = '**/*' if self.recursive else '*'
        files = self.directory.glob(pattern)
        
        # Group files by size, storing path and modification time
        for file_path in files:
            if file_path.is_file():
                try:
                    stat_info = file_path.stat()
                    size = stat_info.st_size
                    mtime = stat_info.st_mtime
                    size_to_files[size].append((str(file_path), mtime))
                except (OSError, PermissionError) as e:
                    logger.warning(f"Could not access {file_path}: {e}")
        
        return size_to_files
    
    def get_duplicates(self) -> Dict[int, List[Tuple[str, float]]]:
        """
        Get only files with duplicate sizes (more than one file per size).
        
        Returns:
            Dictionary mapping sizes to lists of files, filtered to only duplicates
        """
        size_to_files = self.find_files_with_same_size()
        return {
            size: files 
            for size, files in size_to_files.items() 
            if len(files) > 1
        }


class FileManager:
    """
    Manager for file operations like deletion.
    
    Handles potentially destructive operations with proper error handling.
    """
    
    @staticmethod
    def delete_oldest_files(duplicates: Dict[int, List[Tuple[str, float]]]) -> List[str]:
        """
        Delete the oldest file in each group of duplicate sizes.
        
        Args:
            duplicates: Dictionary mapping sizes to lists of (file_path, mtime) tuples
        
        Returns:
            List of deleted file paths
        """
        deleted_files: List[str] = []
        
        for size, files in duplicates.items():
            # Sort by modification time (oldest first)
            files_sorted = sorted(files, key=lambda x: x[1])
            oldest_file = files_sorted[0][0]
            
            try:
                os.remove(oldest_file)
                deleted_files.append(oldest_file)
                logger.info(f"✓ Deleted: {oldest_file}")
            except (OSError, PermissionError) as e:
                logger.error(f"✗ Error deleting {oldest_file}: {e}")
        
        return deleted_files


def format_size(size_bytes: int) -> str:
    """
    Convert bytes to human-readable format.
    
    Args:
        size_bytes: Size in bytes
    
    Returns:
        Formatted string with appropriate unit (B, KB, MB, GB, TB, PB)
    """
    size = float(size_bytes)
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"


def display_results(duplicates: Dict[int, List[Tuple[str, float]]]) -> None:
    """
    Display the results in a formatted way.
    
    Args:
        duplicates: Dictionary of duplicate file groups
    """
    if not duplicates:
        logger.info("✓ No files with the same size found")
        return
    
    logger.info(f"Found {len(duplicates)} size(s) with multiple files:\n")
    
    # Sort by size (descending) for better readability
    for size in sorted(duplicates.keys(), reverse=True):
        files = duplicates[size]
        print(f"Size: {format_size(size)} ({size:,} bytes) - {len(files)} files:")
        
        # Sort files by modification time for display
        files_sorted = sorted(files, key=lambda x: x[1])
        
        for i, (file_path, mtime) in enumerate(files_sorted):
            mtime_str = datetime.fromtimestamp(mtime).strftime('%Y-%m-%d %H:%M:%S')
            oldest_marker = " [OLDEST]" if i == 0 else ""
            print(f"  • {file_path} (modified: {mtime_str}){oldest_marker}")
        print()


def display_summary(duplicates: Dict[int, List[Tuple[str, float]]], 
                   deleted: Optional[List[str]] = None) -> None:
    """
    Display summary statistics.
    
    Args:
        duplicates: Dictionary of duplicate file groups
        deleted: Optional list of deleted file paths
    """
    total_duplicate_files = sum(len(files) for files in duplicates.values())
    
    print("-" * 70)
    print(f"Summary: {total_duplicate_files} files share the same size "
          f"across {len(duplicates)} different size(s)")
    
    if deleted:
        remaining = total_duplicate_files - len(deleted)
        print(f"After deletion: {remaining} files remain")


def main() -> int:
    """
    Main CLI entry point.
    
    Returns:
        Exit code (0 for success, 1 for error)
    """
    parser = argparse.ArgumentParser(
        description="Find files with the same size in a directory",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Find duplicates in current directory
  python find_same_size_files.py .

  # Search recursively
  python find_same_size_files.py ~/Documents --recursive

  # Delete oldest files in each group
  python find_same_size_files.py ~/Downloads --delete --recursive

Note: This tool identifies files with identical sizes, which may indicate
duplicates. However, files of the same size are not necessarily identical.
Use with caution when using the --delete option.
        """
    )
    
    parser.add_argument(
        'directory',
        type=Path,
        help='Directory to scan for duplicate-sized files'
    )
    
    parser.add_argument(
        '-r', '--recursive',
        action='store_true',
        help='Search subdirectories recursively'
    )
    
    parser.add_argument(
        '-d', '--delete',
        action='store_true',
        help='Delete the oldest file in each group of same-sized files'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    try:
        # Display configuration
        logger.info(f"Scanning directory: {args.directory}")
        mode = "Recursive (including subdirectories)" if args.recursive else "Non-recursive (current directory only)"
        logger.info(f"Mode: {mode}")
        
        if args.delete:
            logger.warning("⚠️  DELETE MODE: Will delete the oldest file in each group")
        
        print("-" * 70)
        
        # Analyze files
        analyzer = FileSizeAnalyzer(args.directory, args.recursive)
        duplicates = analyzer.get_duplicates()
        
        # Display results
        display_results(duplicates)
        
        # Delete if requested
        deleted: Optional[List[str]] = None
        if args.delete and duplicates:
            print("-" * 70)
            logger.info("Deleting oldest files...\n")
            file_manager = FileManager()
            deleted = file_manager.delete_oldest_files(duplicates)
            logger.info(f"✓ Deleted {len(deleted)} file(s)")
        
        # Display summary
        if duplicates:
            display_summary(duplicates, deleted)
        
        return 0
        
    except (FileNotFoundError, ValueError) as e:
        logger.error(f"❌ {e}")
        return 1
    except KeyboardInterrupt:
        logger.info("❌ Operation cancelled by user")
        return 1
    except Exception as e:
        logger.error(f"💥 Unexpected error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())