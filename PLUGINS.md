# Plugin Development Guide

This document explains how to create and integrate plugins into the Music Pipeline system.

## Overview

Plugins in Music Pipeline are independent containerized services that extend the system's functionality. They communicate with the `core-api` via HTTP, can react to system events using a Server-Sent Events (SSE) stream, and can even provide custom UI components for the frontend.

### Key Principles
- **Isolation**: Each plugin runs in its own container.
- **Connectivity**: Plugins connect to the `core-api` via the internal Docker network.
- **Data Access**: Plugins should avoid directly touching the `/music` folder. If they must, it should be in **read-only** mode.
- **Communication**: Plugins interact with the `core-api` for registration and triggering actions, and consume events for reactive behavior.
- **Frontend Integration**: Plugins can optionally export React components to be rendered within the system's dashboard, import panel, or settings.

---

## Plugin Architecture

A plugin is typically composed of:
1. A **Containerized Service**: (Docker) that runs your plugin logic.
2. **API Interaction**: Using the `core-api` endpoints.
3. **Event Consumption**: Listening to the `/events` SSE stream.
4. **Custom UI (Optional)**: A remote module that exports React components.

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

The `endpoint` is where the `core-api` or frontend might reach out to your plugin. For frontend integration, the system expects to find a remote entry point at this URL.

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
- Plugins **must not** interact with the worker service directly.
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

## Frontend Integration

Plugins can provide custom interfaces that are dynamically loaded by the frontend at runtime. This uses a remote module loading mechanism (Module Federation style).

### Remote Entry Point
The frontend attempts to load a script from the plugin's `endpoint`. By default, it expects:
- **Script URL**: `{endpoint}/remoteEntry.js`
- **Global Scope**: `plugin_{sanitized_name}`
- **Module Path**: `./frontend`

You can customize these via query parameters in the registration `endpoint`:
`http://my-plugin:5000/?scope=custom_scope&module=./other_path`

### Exported Components
Your remote module should export one or more of the following components:

- `DashboardWidget`: Rendered on the main dashboard.
- `ImportPanel`: Rendered in the import section.
- `SettingsPanel`: Rendered in the user settings.
- `default`: Used as a fallback if a specific surface component is missing.

### Plugin Context
Each component receives a `context` prop with the following structure:

```typescript
type PluginContext = {
  userId: string;
  token: string;         // JWT for core-api authentication
  apiBaseUrl: string;    // URL of the core-api
  refreshJobs: () => Promise<void>;
  refreshPlugins: () => Promise<void>;
};
```

Example component:
```tsx
export const DashboardWidget = ({ plugin, context }) => {
  return (
    <div>
      <h3>{plugin.name} Status</h3>
      <button onClick={() => context.refreshJobs()}>Refresh System Jobs</button>
    </div>
  );
};
```

---

## Example Scenarios

### Syncing to Navidrome
1. Listen to `track.downloaded` events via `/events`.
2. When a new track is downloaded, get its metadata and path.
3. Use the Navidrome API to update your library or add to a playlist.

### Importing from Deezer
1. Plugin provides an `ImportPanel` component.
2. User browses Deezer playlists within the system's frontend.
3. When a user selects a track, the plugin's UI calls `POST /import/plugin/deezer` via `context.apiBaseUrl`.
4. The system creates a job for the worker to download the track.

### MusicBrainz Recommendations
1. Periodically check the library (via `/music` read-only mount or API).
2. Query MusicBrainz for recommendations.
3. Provide a `DashboardWidget` to display these recommendations to the user.

---

## Best Practices
- **Use the SDK**: If developing in TypeScript, use `@music-pipeline/plugin-sdk`.
- **Error Handling**: Implement retries when connecting to the `core-api` SSE stream.
- **Isolation**: Ensure your frontend components are styled in a way that doesn't conflict with the main application (e.g., use CSS modules).
- **Statelessness**: Try to keep plugins stateless, or use a dedicated volume for their own database/configs.
- **Read-Only**: Always treat shared system folders as read-only to prevent corruption.
