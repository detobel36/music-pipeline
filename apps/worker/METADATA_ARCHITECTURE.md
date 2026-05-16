# Worker Service - Metadata Resolution Architecture

## Overview

The worker service has been refactored to replace the opaque beets-based metadata resolution with a **deterministic multi-source metadata resolver** implemented directly inside the worker.

### Key Principles

- **Deterministic**: Same input always produces same output
- **Multi-source**: Queries YouTube, MusicBrainz, and Deezer
- **Transparent**: All decisions logged with confidence scores
- **Modular**: Providers can be extended easily
- **No hidden magic**: All steps are explicit and debuggable

---

## Architecture

```
yt-dlp download
    ↓
Extract YouTube metadata
    ↓
Normalize (remove noise, extract artist/title guesses)
    ↓
Query Multiple Providers
    ├─ YouTube (already extracted)
    ├─ MusicBrainz API (fuzzy search)
    └─ Deezer API (public search)
    ↓
Score All Matches (confidence calculation)
    ↓
Select Best Match
    ↓
Build Canonical Metadata
    ├─ Write ID3 Tags (mutagen)
    ├─ Embed Album Cover
    ├─ Organize File (deterministic path)
    └─ Register Fingerprint (deduplication)
```

---

## Module Structure

```
worker/
├── app.py                          # Initialization and entry point
├── consumer.py                     # Job orchestration (pipeline)
├── downloader.py                   # Audio download (yt-dlp)
├── fingerprint.py                  # Deduplication tracking
├── core_client.py                  # API communication
├── organizer.py                    # File organization
│
├── metadata/                       # Metadata resolution system
│   ├── __init__.py
│   ├── canonical.py               # Canonical metadata object (single source of truth)
│   ├── normalization.py           # Normalize strings, extract artist/title
│   ├── scoring.py                 # Confidence scoring with fuzzy matching
│   ├── resolver.py                # Orchestrator (main resolver)
│   └── providers/
│       ├── __init__.py            # Provider base class
│       ├── youtube.py             # Extract from yt-dlp info
│       ├── musicbrainz.py         # MusicBrainz API queries
│       └── deezer.py              # Deezer API queries
│
└── tagging/                        # Tag writing and cover handling
    ├── __init__.py
    ├── writer.py                  # Write ID3 tags with mutagen
    └── cover.py                   # Download and embed album covers
```

---

## Metadata Resolution Flow

### 1. Download (downloader.py)

Returns `DownloadResult` containing:

- `file_path`: Downloaded MP3 file
- `youtube_info`: Full yt-dlp metadata dictionary

```python
result = downloader.download(url, workspace, stem)
# DownloadResult(
#     file_path=Path(...),
#     youtube_info={
#         'title': str,
#         'uploader': str,
#         'duration': int,
#         'id': str,
#         ...
#     }
# )
```

### 2. Normalization (normalization.py)

Extract artist and title guesses from YouTube title using deterministic rules:

```
"Daft Punk - Around the World (Official Video)"
    ↓
NormalizedMetadata(
    artist_guess="Daft Punk",
    title_guess="Around the World"
)
```

**Noise removal patterns:**

- `(Official Video)`, `[Official Music Video]`
- `(Lyrics)`, `[HD]`
- `(Remastered)`, `(Extended)`, `(Remix)`
- Duplicate artist markers

### 3. Multi-Source Queries (providers/)

#### YouTube Provider

- Source: Already extracted by yt-dlp
- No external API calls
- Returns: Title, uploader, duration

#### MusicBrainz Provider

- API: `https://musicbrainz.org/ws/2/recording`
- Fuzzy search for recordings
- Returns: Title, artists, album, year, ISRC, duration

#### Deezer Provider

- API: `https://api.deezer.com/search`
- Public API (no authentication)
- Returns: Title, artist, album, year, duration, **cover URL**

### 4. Scoring (scoring.py)

Compute confidence score (0.0-1.0) based on:

| Factor             | Weight | Calculation                             |
| ------------------ | ------ | --------------------------------------- |
| Artist similarity  | 40%    | Fuzzy string match (token_sort_ratio)   |
| Title similarity   | 40%    | Fuzzy string match (token_sort_ratio)   |
| Duration proximity | 10%    | Tolerance-based (±5% = 1.0, ±15% = 0.7) |
| Album consistency  | 10%    | High similarity bonus                   |

```python
score = (artist_ratio * 0.40) + (title_ratio * 0.40) +
        (duration_score * 0.10) + (album_bonus * 0.10)
```

### 5. Selection

Select best-scoring match across all providers.

### 6. Canonical Metadata (canonical.py)

Single source of truth containing:

```python
CanonicalMetadata(
    title: str,                    # Track title
    artists: list[str],            # List of artist names
    album: str,                    # Album name
    track_number: int | None,      # Track number on album
    year: int | None,              # Release year
    genres: list[str],             # Genre tags
    isrc: str | None,              # International Standard Recording Code
    cover_url: str | None,         # Album cover URL
    confidence: float,             # Confidence score (0.0-1.0)
    sources: dict,                 # Matched results from each provider
)
```

**High confidence threshold:** `>= 0.80`

---

## Tag Writing (tagging/)

### ID3 Tags (writer.py)

Written to MP3 files using mutagen:

```
TIT2  → Title
TPE1  → Artists (repeatable)
TALB  → Album
TRCK  → Track number
TDRC  → Year
TCON  → Genres (repeatable)
TSRC  → ISRC code
APIC  → Album cover (JPEG/PNG)
```

### Cover Embedding (cover.py)

**Download priority:**

1. **Deezer** (highest quality, pre-sized)
2. **MusicBrainz** (if available)
3. **YouTube thumbnail** (fallback)

**Process:**

- Download from best available source
- Auto-detect MIME type (JPEG/PNG/WebP)
- Embed as APIC frame (type 3 = front cover)
- Non-fatal: Cover embedding failure doesn't fail the job

---

## File Organization (organizer.py)

**Structure:** `/music/{Artist}/{Album}/{NN - Title}.mp3`

**Example:**

```
/music/Daft Punk/Homework/07 - Around the World.mp3
```

**Features:**

- Deterministic naming (no random conflicts)
- Sanitized filesystem names (remove invalid characters)
- Track numbers (zero-padded)
- Handles missing metadata gracefully

---

## Deduplication (fingerprint.py)

**Before processing:**

- Compute fingerprint (from job request)
- Check `.fingerprints.json` index
- Skip if duplicate found

**After processing:**

- Register fingerprint with final file path
- Enables future duplicate detection

**Not based on:** Filenames only (uses fingerprint)

---

## Logging

All operations are logged with structured JSON output:

### Download

```json
{ "level": "INFO", "message": "download completed", "path": "..." }
```

### Metadata Resolution

```json
{
  "level": "INFO",
  "message": "metadata resolved",
  "title": "Around the World",
  "artist": "Daft Punk",
  "confidence": 0.96,
  "sources": {
    "youtube": {...},
    "musicbrainz": {...},
    "deezer": {...}
  }
}
```

### Tag Writing

```json
{ "level": "INFO", "message": "tags written successfully", "path": "..." }
```

### Cover Embedding

```json
{ "level": "INFO", "message": "cover embedded successfully", "cover_size_bytes": 45230 }
```

### File Organization

```json
{ "level": "INFO", "message": "file organized", "source": "...", "target": "..." }
```

---

## Configuration

Environment variables:

```bash
# Download
FFMPEG_BIN=/usr/bin/ffmpeg

# API
CORE_API_URL=http://core-api:8000
CORE_API_TIMEOUT_SECONDS=10

# Metadata providers
MB_TIMEOUT_SECONDS=10           # MusicBrainz timeout
DEEZER_TIMEOUT_SECONDS=10       # Deezer timeout
COVER_TIMEOUT_SECONDS=10        # Cover download timeout

# Job processing
POLL_INTERVAL_SECONDS=5
WORKER_JOB_RETRIES=3
WORKER_RETRY_BACKOFF_SECONDS=2

# Storage
MUSIC_DIR=/music
```

---

## Dependencies

**New:**

- `rapidfuzz==3.8.1` - Fuzzy string matching (token_sort_ratio)

**Existing:**

- `yt-dlp==2026.3.17` - Audio download
- `mutagen==1.46.0` - ID3 tag writing
- `requests==2.32.5` - API calls

**Removed:**

- `beets` - No longer used (was in Dockerfile)

---

## Testing the System

### 1. Verify imports

```bash
python -c "from metadata.resolver import MetadataResolver; print('OK')"
```

### 2. Test normalization

```python
from metadata.normalization import MetadataNormalizer
normalizer = MetadataNormalizer()
result = normalizer.normalize_youtube_title("Daft Punk - Around the World (Official Video)")
print(result)  # NormalizedMetadata(artist_guess='Daft Punk', title_guess='Around the World')
```

### 3. Test scoring

```python
from metadata.scoring import MetadataScorer
scorer = MetadataScorer()
score = scorer.score_metadata_match(
    normalized_title="Around the World",
    normalized_artist="Daft Punk",
    provider_title="Around the World",
    provider_artist="Daft Punk",
)
print(score)  # Should be high (0.8+)
```

### 4. Test resolution (full pipeline)

```python
from metadata.resolver import MetadataResolver
resolver = MetadataResolver()
# Requires actual yt-dlp info dict
metadata = resolver.resolve(youtube_info)
print(metadata)
```

---

## Troubleshooting

### Low confidence score

- Check normalized title/artist extraction
- Verify provider matches with `debug` log level
- May indicate metadata mismatch (e.g., different version/remix)

### Provider timeout

- Increase timeout environment variables
- Check network connectivity
- MusicBrainz: Respect 1s rate limiting between requests

### Missing cover

- Check `get_cover()` logs in cover.py
- Deezer might not have cover for all tracks
- YouTube thumbnail fallback exists

### Wrong file location

- Check sanitization in `organizer._sanitize_name()`
- Verify artist/album metadata before organization
- Check logs for "file organized" entry

---

## Migration Notes

### Removed

- `beets` installation (no longer in Dockerfile)
- `BeetsTagger` class
- Beets auto-import logic
- Hidden beets matching behavior

### Replaced

- Metadata matching: beets → MetadataResolver + multi-source providers
- Tag writing: beets → mutagen (TagWriter)
- Cover embedding: beets → CoverManager + TagWriter
- File organization: beets → FileOrganizer (deterministic)

### Backward Compatibility

- `.fingerprints.json` format unchanged
- Output file structure similar to beets default
- No breaking changes to API or job format

---

## Future Improvements

- [ ] Cache provider results (MusicBrainz, Deezer)
- [ ] Additional providers (Spotify, Last.fm, Discogs)
- [ ] Manual override mechanism for low-confidence matches
- [ ] Batch metadata lookup optimization
- [ ] Metrics collection (confidence distribution)
- [ ] Confidence threshold tuning based on feedback
- [ ] Support for compilation albums/various artists
