# Music Pipeline Monorepo

**Production-Ready Modular Music Ingestion System**

## Quick Start

```bash
# Generate OpenAPI schema and TypeScript client
npm run gen

# Start all services (core-api, worker, frontend)
npm run dev

# Access services
# Frontend: http://localhost:3000
# Core API: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

---

## Repository Structure

```
music-pipeline/
├── apps/
│   ├── core-api/              # FastAPI backend - control plane
│   │   ├── app/
│   │   │   ├── main.py        # FastAPI app + OpenAPI generation
│   │   │   ├── core/
│   │   │   │   ├── config.py  # Uses DATA_DIR, OPENAPI_DIR env vars
│   │   │   │   └── openapi.py # Persists to /openapi/openapi.json (JSON)
│   │   │   ├── routes/        # All API endpoints
│   │   │   ├── models/        # Pydantic schemas
│   │   │   └── services/      # Business logic
│   │   ├── requirements.txt
│   │   └── Dockerfile
│   │
│   ├── worker/                # Python job consumer (yt-dlp + beets)
│   │   ├── app.py             # Main - polls jobs from core-api
│   │   ├── consumer.py        # Job processing loop
│   │   ├── core_client.py     # HTTP client to core-api
│   │   ├── fingerprint.py     # Deduplication in /music/.fingerprints.json
│   │   ├── requirements.txt
│   │   └── Dockerfile
│   │
│   └── frontend/              # Next.js 15 UI
│       ├── app/               # Routes and pages
│       ├── components/        # React components
│       ├── next.config.ts
│       ├── Dockerfile
│       └── package.json
│
├── packages/
│   ├── openapi-client/        # Auto-generated TypeScript client
│   │   ├── package.json
│   │   ├── openapi.json       # (auto-generated)
│   │   └── src/
│   │       ├── index.ts       # Exports paths, components, operations
│   │       └── core-api.ts    # (auto-generated)
│   │
│   └── plugin-sdk/            # Plugin interface types (optional)
│       ├── package.json
│       └── src/index.ts
│
├── scripts/
│   ├── generate-openapi.sh    # Fetch /openapi.json from running core-api
│   └── generate-clients.sh    # Generate TypeScript from openapi.json
│
├── data/                      # Filesystem state (core-api mount at /data)
│   ├── users/                 # User profiles (JSON)
│   ├── jobs/                  # Job records (JSON)
│   ├── index.json             # Deduplication index
│   └── plugins.json           # Plugin registry
│
├── music/                     # Audio library (worker mount at /music)
│   ├── *.mp3, *.flac, etc
│   └── .fingerprints.json     # Worker fingerprint index
│
├── docker-compose.yml
├── package.json               # Root workspace
└── README.md (this file)
```

---

## Core API (FastAPI)

**Port**: 8000

### Public Endpoints

- `POST /auth/login` – User authentication
- `GET /users/{id}` – Get user profile
- `POST /import/youtube` – Create YouTube import job
- `POST /import/plugin/{pluginName}` – Create plugin import job
- `POST /search/youtube` – Search YouTube
- `GET /jobs/{id}` – Get job status
- `GET /events` – Server-Sent Events stream of job updates
- `GET /plugins` – List registered plugins
- `POST /plugins/register` – Register a new plugin
- `GET /health` – Health check

### Worker-Only Endpoints (require `X-Worker-Token`)

- `GET /worker/jobs/next` – Claim next pending job (204 if none)
- `POST /worker/jobs/{id}/update` – Report job progress/completion
- `POST /worker/events` – Publish job event

### Filesystem State (mounted to `/data`)

- `/data/users/{user_id}.json` – User records
- `/data/jobs/{job_id}.json` – Job records with status, payload, timestamps
- `/data/index.json` – Content hash deduplication index
- `/data/plugins.json` – Registered plugins registry

### OpenAPI Schema (mounted to `/openapi`)

- `/openapi/openapi.json` – Auto-generated on startup (JSON format, not YAML)

---

## Worker (Python)

**Consumes jobs** from core-api every 5s (configurable)

### Job Processing

1. Poll `/worker/jobs/next` → claims next pending job (or 204 if empty)
2. Check fingerprint against `/music/.fingerprints.json` (dedup)
3. If duplicate: update job status to `skipped`, publish event, return
4. Download via yt-dlp to temp directory
5. Tag with beets using track title from job payload
6. Move to `/music/{slug}.mp3` (or `-1`, `-2`, etc. if exists)
7. Register fingerprint in index
8. POST `/worker/jobs/{id}/update` with status=`completed`, path
9. Publish `track.downloaded` event
10. Repeat

### Retries

- 3 attempts (configurable) with exponential backoff
- On final failure: status=`failed`, last_error logged, event published

### Environment

- `CORE_API_URL` (default: `http://core-api:8000`)
- `WORKER_TOKEN` (default: `dev-worker-token`)
- `MUSIC_DIR` (default: `/music`)
- `POLL_INTERVAL_SECONDS` (default: `5`)
- `WORKER_JOB_RETRIES` (default: `3`)

### Data Access

- **Writes to**: `/music/` only
- **Never reads**: `/data/` (state comes via API)
- **Maintains**: `/music/.fingerprints.json` for dedup

---

## Frontend (Next.js 15)

**Port**: 3000

### Features

- User login (bearer token)
- YouTube search and import
- Plugin import
- Job monitoring (SSE stream)
- Dynamic plugin UI loading

### API Client

- Auto-generated from OpenAPI schema
- Imported from `@music-pipeline/openapi-client`
- Fully typed TypeScript paths and operations
- Uses `openapi-fetch` for HTTP client

### Environment

- `NEXT_PUBLIC_CORE_API_URL` (default: `http://localhost:8000`)

---

## Docker Networking

### Volumes

| Mount                       | Service  | Path       | Purpose       |
| --------------------------- | -------- | ---------- | ------------- |
| `./data`                    | core-api | `/data`    | State store   |
| `./packages/openapi-client` | core-api | `/openapi` | Schema output |
| `./music`                   | worker   | `/music`   | Audio library |

### Service-to-Service Calls

```
frontend (localhost:3000)
  browser→ http://localhost:8000 (NEXT_PUBLIC_CORE_API_URL)

worker (container)
  http://core-api:8000 (CORE_API_URL env var)
  uses internal Docker DNS

core-api (container)
  exposed on localhost:8000
```

### Environment Variables at Runtime

**core-api**

```yaml
DATA_DIR: /data
OPENAPI_DIR: /openapi
WORKER_TOKEN: dev-worker-token
WORKER_CLAIM_TIMEOUT_SECONDS: 900
PYTHONUNBUFFERED: 1
```

**worker**

```yaml
CORE_API_URL: http://core-api:8000
MUSIC_DIR: /music
WORKER_TOKEN: dev-worker-token
PYTHONUNBUFFERED: 1
LOG_LEVEL: INFO
```

**frontend**

```yaml
NEXT_PUBLIC_CORE_API_URL: http://localhost:8000
NODE_ENV: production
```

---

## OpenAPI Generation Pipeline

### Step 1: Generate Schema

```bash
npm run gen:openapi
```

- Starts core-api (detached)
- Waits for health check (max 30s)
- Curls `http://127.0.0.1:8000/openapi.json`
- Writes to `packages/openapi-client/openapi.json`
- Stops core-api

### Step 2: Generate Client

```bash
npm run gen:client
```

- Reads `packages/openapi-client/openapi.json`
- Runs `openapi-typescript`
- Outputs to `packages/openapi-client/src/core-api.ts`
- Exports `paths`, `components`, `operations` types

### All at Once

```bash
npm run gen
```

---

## Development Workflow

### Local Setup

1. `git clone <repo>`
2. `npm install`
3. `npm run gen` (generates TypeScript client)
4. `npm run dev` (starts all containers)

### Adding an Endpoint

1. Define route in `apps/core-api/app/routes/`
2. Add models in `apps/core-api/app/models/`
3. Restart or rebuild core-api
4. Run `npm run gen` to regenerate client
5. Frontend automatically has new types via `@music-pipeline/openapi-client`

### Debugging

```bash
# Logs
docker logs music-core-api
docker logs music-worker
docker logs music-frontend

# Enter container
docker exec -it music-core-api bash
docker exec -it music-worker bash

# Check state
cat data/jobs/*.json
cat music/.fingerprints.json
```

---

## Production Deployment

### Pre-Flight Checklist

- [ ] Set strong `WORKER_TOKEN` (not default)
- [ ] Mount `DATA_DIR` to persistent volume (SSD)
- [ ] Mount `MUSIC_DIR` to large persistent volume
- [ ] Configure resource limits (CPU, memory)
- [ ] Set up log aggregation (worker logs JSON)
- [ ] Enable request tracing (X-Request-ID header)
- [ ] Use reverse proxy (nginx) for TLS
- [ ] Configure CORS if frontend on different origin
- [ ] Regular backups of `/data` directory
- [ ] Monitor job queue depth and latency

### Example Docker Run

```bash
docker run -d \
  --name music-core-api \
  -p 8000:8000 \
  -v /persistent/data:/data \
  -v /persistent/openapi:/openapi \
  -e DATA_DIR=/data \
  -e OPENAPI_DIR=/openapi \
  -e WORKER_TOKEN=<strong-random-token> \
  music-pipeline-core-api:latest
```

---

## Troubleshooting

| Issue                       | Cause                    | Fix                                                |
| --------------------------- | ------------------------ | -------------------------------------------------- |
| Worker can't reach core-api | Hardcoded localhost      | Use `CORE_API_URL=http://core-api:8000` in compose |
| OpenAPI gen fails           | Port 8000 not accessible | Ensure core-api is running: `docker ps`            |
| Frontend can't reach API    | Wrong env var or CORS    | Check `NEXT_PUBLIC_CORE_API_URL` in compose        |
| Jobs not being processed    | Worker token mismatch    | Match `WORKER_TOKEN` on both services              |
| Data not persisting         | Volume not mounted       | Verify `./data:/data` in docker-compose.yml        |

---

## Architecture Notes

1. **OpenAPI as source of truth**: All API contracts defined via FastAPI decorators → OpenAPI schema → Generated TypeScript types
2. **Filesystem-only state**: No database; JSON files in `/data/`; simpler to backup/restore
3. **Worker isolation**: No access to `/data/`; stateless consumption via polling
4. **Deduplication**: Content hash fingerprinting prevents duplicate ingestion
5. **Event streaming**: SSE from `/events` allows real-time job monitoring in frontend
6. **Plugin extensibility**: New import sources via `/import/plugin/{pluginName}` route. See [Plugin Development Guide](PLUGINS.md).

---

## References

- [FastAPI Docs](https://fastapi.tiangolo.com/)
- [Next.js Docs](https://nextjs.org/docs)
- [OpenAPI Spec](https://spec.openapis.org/)
- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- [beets](https://beets.io/)
