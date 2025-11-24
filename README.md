# Music Library Deduper & Organizer

This repository contains a small Python tool to find duplicate music files (by checksum + extension), attempt to fix missing metadata using MusicBrainz, organize files into `Artist/Album` folders, and move detected duplicates into a `dupes/Artist/` folder.

There are two GUI frontends included: a PySimpleGUI version (`music_gui_pysimplegui.py`) and a Tkinter version (`music_gui_tkinter.py`). Both use the same core logic in `music_library_manager.py`.

Requirements
- Python 3.8+
- Windows: Tkinter ships with standard Python installations.

Install dependencies (PowerShell / CMD):

```powershell
pip install -r requirements.txt
# Or individually:
pip install mutagen musicbrainzngs pysimplegui
```

Notes about MusicBrainz
- The script uses `musicbrainzngs` for metadata lookup. The first request may be slightly slower while waiting for network responses.
- You can configure the user-agent in `music_library_manager.py` if you want to change the contact email.

Files
- `music_library_manager.py` - core logic: checksum, metadata extraction, MusicBrainz lookup, tagging, organizing, duplicate handling.
- `music_gui_pysimplegui.py` - PySimpleGUI frontend (responsive; uses worker thread and PySimpleGUI thread-safe events).
- `music_gui_tkinter.py` - Tkinter frontend (uses worker thread + queue polled by `root.after`).
- `requirements.txt` - package list for pip.

Running

1. Put all files in the same folder (they already are if you saved the repository here).
2. Open PowerShell or CMD and `cd` to that folder.
3. Install dependencies (see above).

To run the PySimpleGUI GUI:

```powershell
python music_gui_pysimplegui.py
```

To run the Tkinter GUI:

```powershell
python music_gui_tkinter.py
```

Command-line (headless) usage
--------------------------------

You can run the tool from the command-line without a GUI. Example:

```powershell
python music_cli.py --folder "C:\path\to\music" --dry-run
```

- `--dry-run` will report actions instead of moving files or writing tags.
- Omit `--dry-run` to perform real changes.
Additional CLI options
-----------------------

- `--workers N` or `-w N`: precompute checksums with N worker threads (default 1). Using more threads can speed up checksum computation on fast disks/CPUs.
- `--exclude TOKEN` or `-e TOKEN`: exclude directories whose path contains TOKEN. Specify `-e` multiple times to add multiple exclude tokens.

GUI notes
---------

Both GUIs now provide a `Workers` field and an `Exclude` input (comma-separated tokens). These control the same behavior as the CLI flags.

Running tests
----------------

Install `pytest` and run the simple smoke tests:

```powershell
pip install pytest
pytest -q
```

These tests include a checksum consistency test and a metadata fallback test that do not require real audio files.

How to use
- Click "Browse" (or select folder) and choose your music folder.
- Click "Start". The GUI will scan your folder, report progress and messages in the log, and move duplicates to the `dupes/` folder inside the selected folder.

Notes & tips
- This tool uses checksums (SHA-256) + extension to detect duplicates; files with identical audio but different encoding/extension will not be matched.
- Tag writing is best-effort and handles common formats (.mp3, .m4a/.mp4, .flac, .ogg). Some tag formats use different keys; the script attempts sensible defaults.
- If you have many files (thousands), the process may take a while — be patient.

If you want, I can:
- Add a dry-run mode that only logs actions without moving files.
- Add a CLI wrapper for running headless with a progress bar in the terminal.
