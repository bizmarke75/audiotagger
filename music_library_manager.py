import os
import hashlib
import shutil
import concurrent.futures
from typing import Callable, Optional, Tuple, List

from mutagen import File
from mutagen.easyid3 import EasyID3
import mutagen.mp4
import mutagen.flac
import mutagen.oggvorbis
import musicbrainzngs

musicbrainzngs.set_useragent("MusicLibraryFixer", "4.0", "example@example.com")


def get_checksum(filepath: str, chunk_size: int = 8192) -> str:
    hash_sha = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            hash_sha.update(chunk)
    return hash_sha.hexdigest()


def get_audio_metadata(filepath: str) -> dict:
    """Return a dict with keys: artist, album, title, tracknumber.
    Falls back to filename-based title and 'Unknown' for missing fields.
    """
    base_title = os.path.splitext(os.path.basename(filepath))[0]
    try:
        audio = File(filepath)
        tags = audio.tags
        artist = None
        album = None
        title = None
        tracknumber = ""
        if tags is None:
            raise Exception("No tags")

        # MP3 EasyID3
        if isinstance(tags, dict) and hasattr(tags, 'get'):
            # Try common keys
            artist = tags.get('artist') or tags.get('ARTIST') or tags.get('TPE1')
            album = tags.get('album') or tags.get('ALBUM')
            title = tags.get('title') or tags.get('TITLE')
            tracknumber = tags.get('tracknumber') or tags.get('TRACKNUMBER')
            # tags values may be lists
            if isinstance(artist, list):
                artist = artist[0]
            if isinstance(album, list):
                album = album[0]
            if isinstance(title, list):
                title = title[0]
            if isinstance(tracknumber, list):
                tracknumber = tracknumber[0]

        # MP4
        if isinstance(audio, mutagen.mp4.MP4):
            m = audio
            artist = (m.tags.get('\xa9ART') or [None])[0]
            album = (m.tags.get('\xa9alb') or [None])[0]
            title = (m.tags.get('\xa9nam') or [None])[0]
            tr = m.tags.get('trkn')
            if tr:
                try:
                    tracknumber = str(tr[0][0])
                except Exception:
                    tracknumber = ''

        # FLAC / OGG (Vorbis comments)
        if isinstance(audio, mutagen.flac.FLAC) or isinstance(audio, mutagen.oggvorbis.OggVorbis):
            m = audio
            artist = (m.get('artist') or [None])[0]
            album = (m.get('album') or [None])[0]
            title = (m.get('title') or [None])[0]
            tracknumber = (m.get('tracknumber') or [''])[0]

        return {
            'artist': (artist or 'Unknown Artist').strip() if artist else 'Unknown Artist',
            'album': (album or 'Unknown Album').strip() if album else 'Unknown Album',
            'title': (title or base_title).strip() if title else base_title,
            'tracknumber': (tracknumber or '').strip()
        }
    except Exception:
        return {
            'artist': 'Unknown Artist',
            'album': 'Unknown Album',
            'title': base_title,
            'tracknumber': ''
        }


def search_musicbrainz(artist: str, album: str, title: str) -> Optional[dict]:
    """Try to find recording info on MusicBrainz. Returns dict or None."""
    try:
        # musicbrainzngs prefers full parameters: recording=title, artist, release=album
        query = {}
        if title:
            query['recording'] = title
        if artist:
            query['artist'] = artist
        if album:
            query['release'] = album
        results = musicbrainzngs.search_recordings(limit=1, **query)
        if results and results.get('recording-list'):
            rec = results['recording-list'][0]
            release = (rec.get('release-list') or [{}])[0]
            tracknum = ''
            try:
                tracknum = release.get('medium-list', [])[0].get('track-list', [])[0].get('position', '')
            except Exception:
                tracknum = ''
            artist_name = None
            try:
                ac = rec.get('artist-credit') or []
                if ac:
                    artist_name = ac[0]['artist']['name']
            except Exception:
                artist_name = None
            return {
                'artist': artist_name or artist or 'Unknown Artist',
                'album': release.get('title') or album or 'Unknown Album',
                'title': rec.get('title') or title,
                'tracknumber': tracknum or ''
            }
    except Exception:
        pass
    return None


def _set_tags_for_file(path: str, info: dict) -> None:
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == '.mp3':
            try:
                audio = EasyID3(path)
            except Exception:
                audio = File(path, easy=True)
            if audio is not None:
                if info.get('artist'):
                    audio['artist'] = info['artist']
                if info.get('album'):
                    audio['album'] = info['album']
                if info.get('title'):
                    audio['title'] = info['title']
                if info.get('tracknumber'):
                    audio['tracknumber'] = str(info['tracknumber'])
                audio.save()
        elif ext in ('.m4a', '.mp4'):
            m = mutagen.mp4.MP4(path)
            tags = m.tags or {}
            if info.get('artist'):
                tags['\xa9ART'] = [info['artist']]
            if info.get('album'):
                tags['\xa9alb'] = [info['album']]
            if info.get('title'):
                tags['\xa9nam'] = [info['title']]
            if info.get('tracknumber'):
                try:
                    tags['trkn'] = [(int(info['tracknumber']), 0)]
                except Exception:
                    pass
            m.tags = tags
            m.save()
        elif ext == '.flac' or path.lower().endswith('.ogg'):
            m = File(path)
            if m is not None and hasattr(m, 'tags'):
                if info.get('artist'):
                    m['artist'] = info['artist']
                if info.get('album'):
                    m['album'] = info['album']
                if info.get('title'):
                    m['title'] = info['title']
                if info.get('tracknumber'):
                    m['tracknumber'] = str(info['tracknumber'])
                m.save()
        else:
            # Generic fallback
            m = File(path)
            if m is not None and hasattr(m, 'tags') and m.tags is not None:
                try:
                    if info.get('artist'):
                        m.tags['artist'] = info['artist']
                    if info.get('album'):
                        m.tags['album'] = info['album']
                    if info.get('title'):
                        m.tags['title'] = info['title']
                    if info.get('tracknumber'):
                        m.tags['tracknumber'] = str(info['tracknumber'])
                    m.save()
                except Exception:
                    pass
    except Exception:
        # Setting tags is best-effort; don't fail the whole run
        pass


def move_file_to_dupes(path: str, metadata: dict, base_dir: str, dry_run: bool = False) -> None:
    artist = metadata.get('artist', 'Unknown Artist').replace('/', '-').strip() or 'Unknown Artist'
    dupes_dir = os.path.join(base_dir, "dupes", artist)
    filename = os.path.basename(path)
    dest_path = os.path.join(dupes_dir, filename)
    count = 1
    while os.path.exists(dest_path):
        base, ext = os.path.splitext(filename)
        dest_path = os.path.join(dupes_dir, f"{base}_{count}{ext}")
        count += 1
    if dry_run:
        # In dry-run mode, just report the intended move (caller should log it)
        return
    os.makedirs(dupes_dir, exist_ok=True)
    shutil.move(path, dest_path)


def organize_file(path: str, metadata: dict, base_dir: str, dry_run: bool = False) -> None:
    artist = metadata.get('artist', 'Unknown Artist').replace('/', '-').strip() or 'Unknown Artist'
    album = metadata.get('album', 'Unknown Album').replace('/', '-').strip() or 'Unknown Album'
    dest_dir = os.path.join(base_dir, artist, album)
    filename = os.path.basename(path)
    dest_path = os.path.join(dest_dir, filename)
    try:
        if os.path.abspath(path) != os.path.abspath(dest_path):
            if dry_run:
                return
            os.makedirs(dest_dir, exist_ok=True)
            shutil.move(path, dest_path)
    except Exception:
        pass


def fix_library(directory: str,
                organize: bool = True,
                progress_callback: Optional[Callable[[int, int], None]] = None,
                output_callback: Optional[Callable[[str], None]] = None,
                dry_run: bool = False,
                workers: int = 1,
                exclude: Optional[List[str]] = None) -> None:
    """Scan `directory` for audio files, remove duplicates (by checksum+ext),
    attempt metadata fixes via MusicBrainz and organize files.

    progress_callback(done, total)
    output_callback(message)
    """
    supported_types = ('.mp3', '.flac', '.m4a', '.ogg', '.mp4')
    # Collect files, honoring exclude list
    exclude = exclude or []
    files_list = []
    for root, _, files in os.walk(directory):
        # skip excluded directories when root contains any exclude token
        if any(exc and exc in root for exc in exclude):
            continue
        for file in files:
            if file.lower().endswith(supported_types):
                files_list.append(os.path.join(root, file))

    total_files = len(files_list)
    if total_files == 0:
        if output_callback:
            output_callback("No supported audio files found in the directory.")
        if progress_callback:
            progress_callback(0, 0)
        return

    seen_hashes: dict = {}
    processed = 0

    # Precompute checksums (and durations) in parallel if requested
    precomputed: dict = {}
    def _compute_info(path):
        try:
            chk = get_checksum(path)
        except Exception:
            chk = ''
        dur = 0
        try:
            audio_obj = File(path)
            if audio_obj is not None and audio_obj.info is not None:
                dur = int(getattr(audio_obj.info, 'length', 0))
        except Exception:
            dur = 0
        return path, chk, dur

    if workers and workers > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futures = [ex.submit(_compute_info, p) for p in files_list]
            for fut in concurrent.futures.as_completed(futures):
                try:
                    path, chk, dur = fut.result()
                    precomputed[path] = (chk, dur)
                except Exception:
                    pass
    else:
        for p in files_list:
            path, chk, dur = _compute_info(p)
            precomputed[path] = (chk, dur)

    # Iterate files in original order (files_list)
    for path in files_list:
            try:
                # Use precomputed checksum & duration
                checksum, dur = precomputed.get(path, ('', 0))
                file = os.path.basename(path)
                if dur and dur < 5:
                    if output_callback:
                        output_callback(f"Skipping short file: {file}")
                    processed += 1
                    if progress_callback:
                        progress_callback(processed, total_files)
                    continue
                ext = os.path.splitext(file)[1].lower()
                hash_key = (checksum, ext)
                metadata = get_audio_metadata(path)

                if hash_key in seen_hashes:
                    if output_callback:
                        if dry_run:
                            output_callback(f"[DRY-RUN] Duplicate found: {file} -> would move to dupes")
                        else:
                            output_callback(f"Duplicate found: {file} -> moved to dupes")
                    if not dry_run:
                        move_file_to_dupes(path, metadata, directory, dry_run=dry_run)
                    processed += 1
                    if progress_callback:
                        progress_callback(processed, total_files)
                    continue
                else:
                    seen_hashes[hash_key] = path

                # If metadata missing, try MusicBrainz
                if (not metadata.get('artist') or metadata.get('artist') == 'Unknown Artist') \
                        or (not metadata.get('album') or metadata.get('album') == 'Unknown Album') \
                        or (not metadata.get('title') or metadata.get('title') == os.path.splitext(file)[0]):
                    if output_callback:
                        output_callback(f"Attempting metadata lookup for: {file}")
                    result = None
                    try:
                        result = search_musicbrainz(metadata.get('artist', ''), metadata.get('album', ''), metadata.get('title', ''))
                    except Exception:
                        result = None
                    if result:
                        if dry_run:
                            if output_callback:
                                output_callback(f"[DRY-RUN] Would update tags for: {file} -> {result}")
                        else:
                            _set_tags_for_file(path, result)
                            metadata = result
                            if output_callback:
                                output_callback(f"Updated tags for: {file}")
                    else:
                        if output_callback:
                            output_callback(f"No metadata found for: {file}")

                if organize:
                    if dry_run:
                        if output_callback:
                            output_callback(f"[DRY-RUN] Would organize: {file} -> {metadata.get('artist')} / {metadata.get('album')}")
                    else:
                        organize_file(path, metadata, directory)

                processed += 1
                if progress_callback:
                    progress_callback(processed, total_files)
            except Exception as e:
                if output_callback:
                    output_callback(f"Error processing {file}: {e}")
                processed += 1
                if progress_callback:
                    progress_callback(processed, total_files)
