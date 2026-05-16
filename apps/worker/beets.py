"""DEPRECATED: Beets-based tagging system.

This module is no longer used. The worker has been refactored to use a
deterministic multi-source metadata resolution pipeline instead.

MIGRATION:
- Metadata resolution: metadata/resolver.py (replaces beets auto-tagging)
- Tag writing: tagging/writer.py (uses mutagen instead of beets)
- File organization: organizer.py (deterministic structure)
- Cover embedding: tagging/cover.py

See app.py for the new pipeline initialization.
"""

import logging

logger = logging.getLogger(__name__)
logger.warning("BeetsTagger is deprecated - use MetadataResolver + TagWriter instead")


class BeetsTagger:
    """DEPRECATED: Use MetadataResolver and TagWriter instead."""

    def __init__(self, music_dir: str) -> None:
        raise RuntimeError(
            "BeetsTagger is deprecated. Use MetadataResolver and TagWriter instead. "
            "See metadata/resolver.py and tagging/writer.py"
        )

