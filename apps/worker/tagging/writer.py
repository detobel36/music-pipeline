"""Tag writing using mutagen - direct MP3 metadata writing."""
from __future__ import annotations

import logging
from pathlib import Path

from mutagen.id3 import (
    ID3,
    TALB,
    TPE1,
    TIT2,
    TRCK,
    TDRC,
    TCON,
    TSRC,
    APIC,
)

from metadata.canonical import CanonicalMetadata


class TagWriter:
    """Write ID3 tags to MP3 files using mutagen."""

    def __init__(self) -> None:
        self.logger = logging.getLogger("worker.tagging.writer")

    def write_tags(self, file_path: Path, metadata: CanonicalMetadata) -> None:
        """Write canonical metadata to MP3 file as ID3 tags.
        
        Args:
            file_path: Path to MP3 file
            metadata: CanonicalMetadata object to write
        """
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if file_path.suffix.lower() != ".mp3":
            raise ValueError(f"Expected MP3 file, got: {file_path.suffix}")

        self.logger.debug(f"writing tags to {file_path}")

        try:
            # Load or create ID3 tags
            try:
                tags = ID3(file_path)
            except Exception:
                self.logger.debug("creating new ID3 header")
                tags = ID3()

            # Write basic metadata
            tags["TIT2"] = TIT2(encoding=3, text=[metadata.title])
            tags["TPE1"] = TPE1(encoding=3, text=metadata.artists)
            tags["TALB"] = TALB(encoding=3, text=[metadata.album])

            # Write track number if available
            if metadata.track_number is not None:
                tags["TRCK"] = TRCK(encoding=3, text=[str(metadata.track_number)])

            # Write year if available
            if metadata.year is not None:
                tags["TDRC"] = TDRC(encoding=3, text=[str(metadata.year)])

            # Write genres if available
            if metadata.genres:
                tags["TCON"] = TCON(encoding=3, text=metadata.genres)

            # Write ISRC if available
            if metadata.isrc:
                tags["TSRC"] = TSRC(encoding=3, text=[metadata.isrc])

            # Save tags
            tags.save(file_path, v2_version=3)

            self.logger.info(
                "tags written successfully",
                extra={
                    "path": str(file_path),
                    "title": metadata.title,
                    "artist": metadata.artist_string,
                },
            )

        except Exception as exc:
            self.logger.error(
                f"failed to write tags: {exc}",
                extra={"path": str(file_path)},
            )
            raise

    def write_cover(
        self, file_path: Path, cover_data: bytes, cover_mime: str = "image/jpeg"
    ) -> None:
        """Embed album cover into MP3 file.
        
        Args:
            file_path: Path to MP3 file
            cover_data: Binary image data
            cover_mime: MIME type of image (e.g., "image/jpeg", "image/png")
        """
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if file_path.suffix.lower() != ".mp3":
            raise ValueError(f"Expected MP3 file, got: {file_path.suffix}")

        self.logger.debug(f"embedding cover into {file_path}")

        try:
            # Load or create ID3 tags
            try:
                tags = ID3(file_path)
            except Exception:
                tags = ID3()

            # Remove existing cover if any
            tags.delall("APIC")

            # Add new cover
            tags["APIC"] = APIC(
                encoding=3,
                mime=cover_mime,
                type=3,  # 3 = front cover
                desc="Cover",
                data=cover_data,
            )

            # Save tags
            tags.save(file_path, v2_version=3)

            self.logger.info(
                "cover embedded successfully",
                extra={
                    "path": str(file_path),
                    "cover_size_bytes": len(cover_data),
                },
            )

        except Exception as exc:
            self.logger.error(
                f"failed to embed cover: {exc}",
                extra={"path": str(file_path)},
            )
            # Don't raise - cover embedding failure shouldn't fail the whole job
            self.logger.warning("continuing without cover embedding")
