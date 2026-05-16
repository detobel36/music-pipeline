from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import json
from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi


def _sort_openapi(payload: Any) -> Any:
    if isinstance(payload, Mapping):
        return {key: _sort_openapi(payload[key]) for key in sorted(payload)}
    if isinstance(payload, list):
        return [_sort_openapi(item) for item in payload]
    return payload


def build_openapi(app: FastAPI) -> dict[str, Any]:
    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    schema["info"]["x-schema-version"] = app.version
    app.openapi_schema = _sort_openapi(schema)
    return app.openapi_schema


def write_openapi_json(app: FastAPI, destination: Path) -> None:
    schema = build_openapi(app)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as handle:
        json.dump(schema, handle, indent=2, sort_keys=True)
