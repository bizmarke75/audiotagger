"""Command-line runner for the music library manager.

Usage examples:
    python music_cli.py --folder "C:\path\to\music" --dry-run
    python music_cli.py --folder "C:\path\to\music"
"""
import argparse
import sys
from music_library_manager import fix_library


def main():
    parser = argparse.ArgumentParser(description='Music library deduper/organizer (CLI)')
    parser.add_argument('--folder', '-f', required=True, help='Path to music folder')
    parser.add_argument('--dry-run', action='store_true', help='Do not move or write tags; only print intended actions')
    parser.add_argument('--workers', '-w', type=int, default=1, help='Number of worker threads to precompute checksums (default: 1)')
    parser.add_argument('--exclude', '-e', action='append', help='Directory name or token to exclude (can be specified multiple times)')
    args = parser.parse_args()

    total = {'done': 0, 'total': 0}

    def progress_cb(done, total_files):
        total['done'] = done
        total['total'] = total_files
        percent = int(done / total_files * 100) if total_files else 100
        print(f"Progress: {done}/{total_files} ({percent}%)", end='\r', flush=True)

    def output_cb(msg):
        print()  # new line before message if progress printed in-place
        print(msg)

    try:
        print(f"Scanning: {args.folder} (dry-run={args.dry_run})")
        fix_library(args.folder, organize=True, progress_callback=progress_cb, output_callback=output_cb, dry_run=args.dry_run, workers=args.workers, exclude=args.exclude)
        print()  # finish progress line
        print("Done.")
    except KeyboardInterrupt:
        print('\nInterrupted by user')
        sys.exit(1)


if __name__ == '__main__':
    main()
