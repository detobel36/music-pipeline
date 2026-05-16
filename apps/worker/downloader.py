from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, NamedTuple
import subprocess

from yt_dlp import DownloadError, YoutubeDL


class DownloadResult(NamedTuple):
    """Result from audio download."""

    file_path: Path
    youtube_info: dict[str, Any]


class AudioDownloader:
    def __init__(self, ffmpeg_path: str = "/usr/bin/ffmpeg") -> None:
        self.ffmpeg_path = ffmpeg_path
        self.logger = logging.getLogger("worker.downloader")

    def download(
        self, source_url: str, workspace: Path, output_stem: str
    ) -> DownloadResult:
        """Download audio from URL using yt-dlp.
        
        Args:
            source_url: URL to download from
            workspace: Temporary directory for downloads
            output_stem: Base filename stem
            
        Returns:
            DownloadResult with file path and YouTube metadata
        """
        workspace.mkdir(parents=True, exist_ok=True)
        template = workspace / f"{output_stem}.%(ext)s"
        options = {
            "format": "bestaudio/best",
            "ffmpeg_location": self.ffmpeg_path,
            "noplaylist": True,
            "outtmpl": {"default": str(template)},
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "0",
                }
            ],
            "quiet": True,
            "no_warnings": True,
        }
        try:
            with YoutubeDL(options) as ydl:
                info = ydl.extract_info(source_url, download=True)
                downloaded_path = Path(ydl.prepare_filename(info))
        except DownloadError as exc:
            raise RuntimeError(str(exc)) from exc

        final_path = downloaded_path.with_suffix(".mp3")
        self.logger.info("final path exists", extra={"path": str(final_path)})
        if final_path.exists():
            return DownloadResult(file_path=final_path, youtube_info=info)

        downloaded = self._find_downloaded_file(workspace, output_stem)
        if downloaded.suffix.lower() == ".mp3":
            return DownloadResult(file_path=downloaded, youtube_info=info)

        converted = workspace / f"{output_stem}.mp3"
        self.convert_to_mp3(downloaded, converted)
        downloaded.unlink(missing_ok=True)
        return DownloadResult(file_path=converted, youtube_info=info)

    def convert_to_mp3(self, source: Path, destination: Path) -> Path:
        self.logger.info("converting to mp3" + str(self.ffmpeg_path) + "-y" + "-i" + str(source) + "-vn" +
                         "-codec:a" + "libmp3lame" + "-q:a" + "2" + str(destination))
        self._run(
            [
                self.ffmpeg_path,
                "-y",
                "-i",
                str(source),
                "-vn",
                "-codec:a",
                "libmp3lame",
                "-q:a",
                "2",
                str(destination),
            ],
            cwd=source.parent,
        )
        return destination

    def _find_downloaded_file(self, workspace: Path, output_stem: str) -> Path:
        matches = sorted(workspace.glob(f"{output_stem}.*"))
        if not matches:
            raise RuntimeError("yt-dlp did not produce an output file")
        return matches[0]

    def _run(self, command: list[str], cwd: Path) -> None:
        self.logger.info("running command", extra={"path": str(cwd)})
        completed = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, check=False)
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip()
                               or completed.stdout.strip() or "command failed")
