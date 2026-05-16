from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.openapi import build_openapi, write_openapi_json
from app.dependencies import get_file_store
from app.routes.auth import router as auth_router
from app.routes.events import router as events_router
from app.routes.imports import router as imports_router
from app.routes.jobs import router as jobs_router
from app.routes.plugins import router as plugins_router
from app.routes.search import router as search_router
from app.routes.users import router as users_router
from app.routes.worker import router as worker_router

settings = get_settings()


def prepare_filesystem() -> None:
    store = get_file_store()
    store.ensure_directory(settings.users_dir)
    store.ensure_directory(settings.jobs_dir)
    store.ensure_directory(settings.openapi_dir)
    store.ensure_json_file(settings.plugins_file, {"plugins": []})
    store.ensure_json_file(settings.dedup_index_file, {})

    # Register ListenBrainz plugin
    from app.models.plugins import PluginRecord
    from app.dependencies import get_plugin_service
    plugin_service = get_plugin_service()
    plugin_service.register_plugin(
        PluginRecord(
            name="listenbrainz",
            version="1.0.0",
            description="Import recording recommendations from ListenBrainz",
        )
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    prepare_filesystem()
    build_openapi(app)
    write_openapi_json(app, settings.openapi_file)
    yield


app = FastAPI(
    title="core-api",
    version=settings.app_version,
    description="Filesystem-backed control plane for modular music ingestion.",
    lifespan=lifespan,
)
app.openapi = lambda: build_openapi(app)

origins = [
    "http://localhost:3000",
    "https://mon-application.com", # Votre site en production
]

# 2. Ajouter le middleware à l'application
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,            # Autorise les domaines de la liste
    allow_credentials=True,           # Autorise l'envoi de cookies / headers d'authentification
    allow_methods=["*"],              # Autorise toutes les méthodes HTTP (GET, POST, PUT, DELETE, etc.)
    allow_headers=["*"],              # Autorise tous les headers HTTP
)

app.include_router(users_router)
app.include_router(auth_router)
app.include_router(imports_router)
app.include_router(search_router)
app.include_router(jobs_router)
app.include_router(plugins_router)
app.include_router(events_router)
app.include_router(worker_router)


@app.get("/health", tags=["system"])
def healthcheck() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}
