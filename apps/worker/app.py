from __future__ import annotations

import json
import logging
import os
import sys

from consumer import JobConsumer
from core_client import CoreApiClient
from downloader import AudioDownloader
from fingerprint import FingerprintStore
from metadata.resolver import MetadataResolver
from tagging.writer import TagWriter
from tagging.cover import CoverManager
from organizer import FileOrganizer


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
        }
        for key in ("job_id", "user_id", "event_type", "attempt", "path"):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, sort_keys=True)


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(), handlers=[handler], force=True)


def main() -> None:
    configure_logging()
    logger = logging.getLogger("worker.app")
    
    logger.info("worker service starting")
    
    music_dir = os.getenv("MUSIC_DIR", "/music")
    core_api_url = os.getenv("CORE_API_URL", "http://core-api:8000")
    worker_token = os.getenv("WORKER_TOKEN", "dev-worker-token")
    
    logger.info(
        "configuration loaded",
        extra={
            "music_dir": music_dir,
            "core_api_url": core_api_url,
            "log_level": os.getenv("LOG_LEVEL", "INFO"),
        },
    )
    
    logger.info("initializing CoreApiClient")
    client = CoreApiClient(
        base_url=core_api_url,
        worker_token=worker_token,
        timeout_seconds=float(os.getenv("CORE_API_TIMEOUT_SECONDS", "10")),
    )
    logger.info("CoreApiClient initialized")
    
    # Initialize metadata resolution pipeline
    logger.info("initializing MetadataResolver")
    metadata_resolver = MetadataResolver(
        musicbrainz_timeout_sec=float(os.getenv("MB_TIMEOUT_SECONDS", "10")),
        deezer_timeout_sec=float(os.getenv("DEEZER_TIMEOUT_SECONDS", "10")),
    )
    logger.info("MetadataResolver initialized")
    
    # Initialize tagging components
    logger.info("initializing tagging components")
    tag_writer = TagWriter()
    cover_manager = CoverManager(timeout_sec=float(os.getenv("COVER_TIMEOUT_SECONDS", "10")))
    logger.info("tagging components initialized")
    
    # Initialize file organizer
    logger.info("initializing FileOrganizer", extra={"music_dir": music_dir})
    organizer = FileOrganizer(music_dir=music_dir)
    logger.info("FileOrganizer initialized")
    
    # Initialize consumer with new pipeline
    logger.info("initializing JobConsumer")
    consumer = JobConsumer(
        client=client,
        downloader=AudioDownloader(ffmpeg_path=os.getenv("FFMPEG_BIN", "/usr/bin/ffmpeg")),
        metadata_resolver=metadata_resolver,
        tag_writer=tag_writer,
        cover_manager=cover_manager,
        organizer=organizer,
        fingerprints=FingerprintStore(music_dir=music_dir),
        music_dir=music_dir,
        poll_interval_seconds=float(os.getenv("POLL_INTERVAL_SECONDS", "5")),
        max_job_attempts=int(os.getenv("WORKER_JOB_RETRIES", "3")),
        retry_backoff_seconds=float(os.getenv("WORKER_RETRY_BACKOFF_SECONDS", "2")),
    )
    logger.info("JobConsumer initialized, starting worker loop")
    consumer.run_forever()


if __name__ == "__main__":
    main()
