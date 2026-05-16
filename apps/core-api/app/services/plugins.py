from __future__ import annotations

from fastapi import HTTPException, status

from app.models.plugins import PluginRecord, PluginRegisterRequest, PluginRegistry
from app.services.filesystem import FileStore


class PluginService:
    def __init__(self, registry_file, store: FileStore) -> None:
        self.registry_file = registry_file
        self.store = store

    def list_plugins(self) -> PluginRegistry:
        return PluginRegistry.model_validate(self.store.read_json(self.registry_file))

    def get_plugin(self, plugin_name: str) -> PluginRecord:
        registry = self.list_plugins()
        for plugin in registry.plugins:
            if plugin.name == plugin_name:
                return plugin
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plugin not found")

    def register_plugin(self, request: PluginRegisterRequest) -> PluginRegistry:
        registry = self.list_plugins()
        filtered = [plugin for plugin in registry.plugins if plugin.name != request.plugin.name]
        filtered.append(request.plugin)
        updated = PluginRegistry(plugins=sorted(filtered, key=lambda item: item.name.lower()))
        self.store.write_json(self.registry_file, updated.model_dump(mode="json"))
        return updated
