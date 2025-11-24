import os
import tempfile
from music_library_manager import get_checksum, get_audio_metadata


def test_get_checksum_consistent():
    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        tmp.write(b"hello world")
        tmp.flush()
        path = tmp.name
    try:
        c1 = get_checksum(path)
        c2 = get_checksum(path)
        assert c1 == c2
    finally:
        os.unlink(path)


def test_get_audio_metadata_fallback():
    # Create a plain file (not a real audio file) to validate fallback behavior
    with tempfile.NamedTemporaryFile(prefix='song_', suffix='.mp3', delete=False) as tmp:
        tmp.write(b"not a real mp3 content")
        tmp.flush()
        path = tmp.name
    try:
        meta = get_audio_metadata(path)
        # When tags aren't readable, fallback title should be filename without ext
        expected_title = os.path.splitext(os.path.basename(path))[0]
        assert meta['title'] == expected_title
        assert 'artist' in meta and meta['artist'] == 'Unknown Artist'
    finally:
        os.unlink(path)
