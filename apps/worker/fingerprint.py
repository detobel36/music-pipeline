from __future__ import annotations

import json
from pathlib import Path
from tempfile import NamedTemporaryFile


class FingerprintStore:
    def __init__(self, music_dir: str) -> None:
        self.music_dir = Path(music_dir)
        self.index_path = self.music_dir / ".fingerprints.json"
        self.music_dir.mkdir(parents=True, exist_ok=True)
        if not self.index_path.exists():
            self._write({})

    def contains(self, fingerprint: str) -> bool:
        index = self._read()
        path = index.get(fingerprint)
        if not path:
            return False
        if not (self.music_dir / path).exists():
            del index[fingerprint]
            self._write(index)
            return False
        return True

    def register(self, fingerprint: str, file_path: Path) -> None:
        index = self._read()
        index[fingerprint] = file_path.relative_to(self.music_dir).as_posix()
        self._write(index)

    def _read(self) -> dict[str, str]:
        with self.index_path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def _write(self, payload: dict[str, str]) -> None:
        with NamedTemporaryFile("w", dir=self.music_dir, delete=False, encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            temp_path = Path(handle.name)
        temp_path.replace(self.index_path)
