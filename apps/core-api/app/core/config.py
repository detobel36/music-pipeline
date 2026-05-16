from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    app_name: str = "core-api"
    app_version: str = "1.0.0"
    data_dir: Path = Path(os.getenv("DATA_DIR", "/data"))
    users_dir: Path = data_dir / "users"
    jobs_dir: Path = data_dir / "jobs"
    openapi_dir: Path = Path(os.getenv("OPENAPI_DIR", "/openapi"))
    openapi_file: Path = openapi_dir / "openapi.json"
    plugins_file: Path = data_dir / "plugins.json"
    dedup_index_file: Path = data_dir / "index.json"
    worker_token: str = os.getenv("WORKER_TOKEN", "dev-worker-token")
    worker_claim_timeout_seconds: int = int(os.getenv("WORKER_CLAIM_TIMEOUT_SECONDS", "900"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
