"""File organization - deterministic filesystem layout."""
from __future__ import annotations

import logging
import re
import shutil
from pathlib import Path

from metadata.canonical import CanonicalMetadata


class FileOrganizer:
    """Organize audio files in deterministic folder structure."""

    def __init__(self, music_dir: Path) -> None:
        self.music_dir = Path(music_dir)
        self.logger = logging.getLogger("worker.organizer")
        self.music_dir.mkdir(parents=True, exist_ok=True)

    def organize(
        self,
        file_path: Path,
        metadata: CanonicalMetadata,
    ) -> Path:
        """Organize file according to metadata.
        
        Structure: /music/Artist/Album/NN - Title.mp3
        
        Args:
            file_path: Current file path
            metadata: Canonical metadata for the file
            
        Returns:
            Final path of organized file
        """
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Build target path
        artist_dir = self._sanitize_name(metadata.artist_string)
        album_dir = self._sanitize_name(metadata.album or "Unknown Album")

        # Construct filename with track number if available
        if metadata.track_number:
            filename = f"{metadata.track_number:02d} - {self._sanitize_filename(metadata.title)}.mp3"
        else:
            filename = f"{self._sanitize_filename(metadata.title)}.mp3"

        target_path = self.music_dir / artist_dir / album_dir / filename

        self.logger.debug(
            "organizing file",
            extra={
                "source": str(file_path),
                "target": str(target_path),
                "artist": artist_dir,
                "album": album_dir,
            },
        )

        # Create directories
        target_path.parent.mkdir(parents=True, exist_ok=True)

        # Move file if different location
        if file_path != target_path:
            if target_path.exists():
                self.logger.warning(
                    "target file already exists, removing old file",
                    extra={"path": str(target_path)},
                )
                target_path.unlink()

            shutil.move(str(file_path), str(target_path))
            self.logger.info(
                "file organized",
                extra={
                    "source": str(file_path),
                    "target": str(target_path),
                },
            )
        else:
            self.logger.debug("file already in correct location")

        return target_path

    def _sanitize_name(self, name: str) -> str:
        """Sanitize directory name for filesystem.
        
        Args:
            name: Original name
            
        Returns:
            Safe filesystem name
        """
        # Remove/replace invalid filesystem characters
        name = name.strip()
        name = re.sub(r'[<>:"/\\|?*]', "_", name)
        name = re.sub(r'\s+', " ", name)  # Normalize whitespace
        
        # Limit length (255 is typical filesystem limit)
        if len(name) > 200:
            name = name[:200].rstrip()
        
        return name or "Unknown"

    def _sanitize_filename(self, filename: str) -> str:
        """Sanitize filename for filesystem.
        
        Args:
            filename: Original filename (without extension)
            
        Returns:
            Safe filesystem filename
        """
        return self._sanitize_name(filename)
