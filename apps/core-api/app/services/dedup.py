from __future__ import annotations

import hashlib

from app.services.filesystem import FileStore


class DeduplicationService:
    def __init__(self, index_file, store: FileStore) -> None:
        self.index_file = index_file
        self.store = store

    def fingerprint_for(self, source: str, source_ref: str) -> str:
        raw = f"{source}:{source_ref}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def find_duplicate(self, fingerprint: str) -> str | None:
        index = self.store.read_json(self.index_file)
        return index.get(fingerprint)

    def register(self, fingerprint: str, job_id: str) -> None:
        index = self.store.read_json(self.index_file)
        if fingerprint in index:
            return
        index[fingerprint] = job_id
        self.store.write_json(self.index_file, index)
