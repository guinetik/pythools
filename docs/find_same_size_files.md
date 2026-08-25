# Find Same Size Files

A Python utility for identifying files with identical sizes in a directory. This tool helps you locate potential duplicate files by scanning directories and grouping files by their size.

## Overview

Files with identical sizes can indicate:
- Duplicate content
- Redundant backups
- Downloaded files that haven't been renamed
- Potential storage waste

While same-sized files aren't necessarily identical (hash comparison would be needed for certainty), this tool provides a quick first pass at identifying candidates for cleanup.

## Features

- **Fast Scanning**: Quickly scans directories for files with matching sizes
- **Recursive Search**: Option to search through subdirectories
- **Modification Time Tracking**: Shows when each file was last modified
- **Safe Deletion**: Can optionally delete the oldest file in each group
- **Human-Readable Output**: Displays file sizes in KB, MB, GB, etc.
- **Detailed Reporting**: Shows complete file paths and modification dates

## Installation

No special installation required. Just ensure you have Python 3.7+ installed.

```bash
# Clone the repository
git clone <repository-url>
cd pythools

# Run the script
python scripts/find_same_size_files.py <directory>
```

## Usage

### Basic Usage

Find same-sized files in a specific directory:

```bash
python scripts/find_same_size_files.py ~/Downloads
```

### Recursive Search

Search through all subdirectories:

```bash
python scripts/find_same_size_files.py ~/Documents --recursive
```

Or use the short flag:

```bash
python scripts/find_same_size_files.py ~/Documents -r
```

### Delete Mode

**⚠️ WARNING**: This will permanently delete files. Use with caution!

Delete the oldest file in each group of same-sized files:

```bash
python scripts/find_same_size_files.py ~/Downloads --delete --recursive
```

Or use short flags:

```bash
python scripts/find_same_size_files.py ~/Downloads -d -r
```

### Verbose Mode

Get more detailed logging output:

```bash
python scripts/find_same_size_files.py ~/Documents -r -v
```

## Command Line Options

| Option | Short | Description |
|--------|-------|-------------|
| `--recursive` | `-r` | Search subdirectories recursively |
| `--delete` | `-d` | Delete the oldest file in each group |
| `--verbose` | `-v` | Enable verbose logging |

## Output Format

The tool provides detailed output showing:

1. **Scan Configuration**: Directory being scanned and mode
2. **File Groups**: Files grouped by size, largest first
3. **File Details**: Each file's path, modification date, and [OLDEST] marker
4. **Summary Statistics**: Total files found and space analysis

### Example Output

```
2024-01-15 10:30:45 - INFO - Scanning directory: /home/user/Downloads
2024-01-15 10:30:45 - INFO - Mode: Recursive (including subdirectories)
----------------------------------------------------------------------
2024-01-15 10:30:46 - INFO - Found 3 size(s) with multiple files:

Size: 15.23 MB (15,967,234 bytes) - 3 files:
  • /home/user/Downloads/video1.mp4 (modified: 2024-01-10 14:23:15) [OLDEST]
  • /home/user/Downloads/backup/video1.mp4 (modified: 2024-01-12 09:45:00)
  • /home/user/Downloads/video1_copy.mp4 (modified: 2024-01-14 16:30:22)

Size: 2.47 MB (2,591,234 bytes) - 2 files:
  • /home/user/Downloads/photo.jpg (modified: 2024-01-05 11:20:30) [OLDEST]
  • /home/user/Downloads/images/photo.jpg (modified: 2024-01-08 13:15:45)

----------------------------------------------------------------------
Summary: 5 files share the same size across 3 different size(s)
```

## Architecture

The tool follows object-oriented design principles matching the project's standards:

### Classes

#### `FileSizeAnalyzer`
Handles directory scanning and file size analysis.

**Methods:**
- `__init__(directory, recursive)`: Initialize analyzer
- `find_files_with_same_size()`: Scan and group files by size
- `get_duplicates()`: Filter to only duplicate sizes

#### `FileManager`
Manages file operations including deletion.

**Methods:**
- `delete_oldest_files(duplicates)`: Delete oldest file in each group

### Functions

#### `format_size(size_bytes: int) -> str`
Converts bytes to human-readable format (KB, MB, GB, etc.)

#### `display_results(duplicates: Dict) -> None`
Displays formatted results of the scan

#### `display_summary(duplicates: Dict, deleted: List) -> None`
Shows summary statistics

#### `main() -> int`
Main CLI entry point with argument parsing

## Type Hints

The code uses comprehensive type hints for better IDE support and code clarity:

```python
def find_files_with_same_size(self) -> Dict[int, List[Tuple[str, float]]]:
    """Returns dictionary mapping sizes to file info tuples"""
```

## Logging

Uses Python's standard `logging` module instead of print statements:

```python
logger.info("Scanning directory...")
logger.warning("Could not access file...")
logger.error("Operation failed...")
```

## Safety Features

1. **Directory Validation**: Checks if directory exists before scanning
2. **Permission Handling**: Gracefully handles files that can't be accessed
3. **Error Recovery**: Continues processing even if individual files fail
4. **Confirmation Required**: Delete mode shows clear warnings

## Best Practices

### Before Deleting Files

1. **Run without --delete first**: Review what would be deleted
2. **Check the [OLDEST] markers**: Ensure the oldest file is the one you want to remove
3. **Backup important data**: Always have backups before mass deletion
4. **Consider file hashes**: Same size doesn't guarantee identical content

### Performance Tips

1. **Non-recursive for large directories**: Start without `-r` for faster scans
2. **Target specific directories**: Scan smaller subdirectories instead of entire drive
3. **Use with find**: Combine with Unix `find` command for pre-filtering

## Limitations

1. **Size Only**: Does not compare file contents or hashes
2. **No Preview**: Delete mode doesn't show a preview before deletion
3. **Single Criterion**: Only groups by size, not by other attributes
4. **No Undo**: Deleted files are permanently removed

## Use Cases

### Finding Duplicate Downloads
```bash
python scripts/find_same_size_files.py ~/Downloads -r
```

### Cleaning Up Backup Directories
```bash
python scripts/find_same_size_files.py ~/Backups -r -d
```

### Auditing Project Folders
```bash
python scripts/find_same_size_files.py ~/Projects -r > duplicates.txt
```

## Future Enhancements

Potential improvements for future versions:

- [ ] Hash comparison for true duplicate detection
- [ ] Interactive deletion mode
- [ ] Dry-run preview for delete operations
- [ ] Export results to JSON/CSV
- [ ] GUI interface
- [ ] Progress bars for large scans
- [ ] Parallel processing for faster scanning

## Contributing

Follow the project's coding standards:

- Use type hints for all functions and methods
- Use `logging` instead of `print` statements
- Follow PEP 8 style guidelines
- Add comprehensive docstrings
- Include examples in documentation

## Related Tools

- **fdupes**: Command-line tool for finding duplicate files using hashes
- **rmlint**: Fast duplicate file finder with many options
- **czkawka**: GUI tool for finding duplicates and similar files

## License

MIT License - See LICENSE file for details

## Support

For issues or questions, please open an issue on the project repository.



