from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import get_plugin_service
from app.models.plugins import PluginRegisterRequest, PluginRegistry
from app.services.plugins import PluginService

router = APIRouter(prefix="/plugins", tags=["plugins"])


@router.get("", response_model=PluginRegistry)
def list_plugins(service: PluginService = Depends(get_plugin_service)) -> PluginRegistry:
    return service.list_plugins()


@router.post("/register", response_model=PluginRegistry, status_code=201)
def register_plugin(
    payload: PluginRegisterRequest,
    service: PluginService = Depends(get_plugin_service),
) -> PluginRegistry:
    return service.register_plugin(payload)
