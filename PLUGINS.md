# Plugin Development Guide

This document explains how to create and integrate plugins into the Music Pipeline system.

## Overview

Plugins in Music Pipeline are independent containerized services that extend the system's functionality. They communicate with the `core-api` via HTTP and can react to system events using a Server-Sent Events (SSE) stream.

### Key Principles
- **Isolation**: Each plugin runs in its own container.
- **Connectivity**: Plugins connect to the `core-api` via the internal Docker network.
- **Data Access**: Plugins should avoid directly touching the `/music` folder. If they must, it should be in **read-only** mode.
- **Communication**: Plugins interact with the `core-api` for registration and triggering actions, and consume events for reactive behavior.

---

## Plugin Architecture

A plugin is typically composed of:
1. A **Containerized Service**: (Docker) that runs your plugin logic.
2. **API Interaction**: Using the `core-api` endpoints.
3. **Event Consumption**: Listening to the `/events` SSE stream.

### Interface Definition

The `packages/plugin-sdk` contains TypeScript definitions that can be used to ensure your plugin adheres to the expected data structures.

```typescript
export type PluginConfig = {
  name: string;
  description: string;
  version?: string;
};

export type PluginPayload = {
  userId: string;
  sourceUrl: string;
  fingerprint?: string;
};
```

---

## Getting Started

### 1. Plugin Registration

Every plugin must register itself with the `core-api` to be visible in the system. This is done by sending a `POST` request to `/plugins/register`.

**Endpoint**: `POST /plugins/register`

**Payload**:
```json
{
  "plugin": {
    "name": "my-awesome-plugin",
    "version": "1.0.0",
    "description": "Connects to Navidrome to sync playlists",
    "endpoint": "http://my-awesome-plugin:5000"
  }
}
```

The `endpoint` is where the `core-api` or frontend might reach out to your plugin if you implement custom interactive features.

### 2. Reacting to Events

Plugins can listen to system events (like job completions, new track downloads, etc.) by connecting to the SSE stream.

**Endpoint**: `GET /events`

**Event Format**:
```
event: track.downloaded
data: {"type": "track.downloaded", "payload": {"job_id": "...", "path": "..."}}
```

### 3. Interacting with Core API

Plugins can trigger new import jobs using the following endpoint:

**Endpoint**: `POST /import/plugin/{pluginName}`

This allows a plugin to tell the system "I found a new track at this URL, please download and process it."

### 4. Volume Configuration

If your plugin needs to share data with the system, use Docker volumes. However, remember that:
- Plugins **must not** modify the `/music` directory.
- The `/music` directory should be mounted as **read-only** if needed.

Example `docker-compose.yml` snippet:

```yaml
services:
  my-plugin:
    build: ./my-plugin
    container_name: music-plugin-navidrome
    volumes:
      - ./music:/music:ro  # Read-only access to music
    environment:
      - CORE_API_URL=http://core-api:8000
    networks:
      - music-pipeline
```

---

## Example Scenarios

### Syncing to Navidrome
1. Listen to `track.downloaded` events via `/events`.
2. When a new track is downloaded, get its metadata and path.
3. Use the Navidrome API to update your library or add to a playlist.

### Importing from Deezer
1. Plugin provides an interface (via its own `endpoint`) to browse Deezer playlists.
2. When a user selects a track, the plugin calls `POST /import/plugin/deezer` with the track details.
3. The system creates a job for the worker to download the track.

### MusicBrainz Recommendations
1. Periodically check the library (via `/music` read-only mount or API).
2. Query MusicBrainz for recommendations.
3. Notify the user or automatically trigger imports for recommended tracks.

---

## Best Practices
- **Use the SDK**: If developing in TypeScript, use `@music-pipeline/plugin-sdk`.
- **Error Handling**: Implement retries when connecting to the `core-api` SSE stream.
- **Statelessness**: Try to keep plugins stateless, or use a dedicated volume for their own database/configs.
- **Read-Only**: Always treat shared system folders as read-only to prevent corruption.
