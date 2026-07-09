# Build guide

## Docker Compose (recommended)

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:8080/

| Endpoint | URL |
|----------|-----|
| Web UI | http://localhost:8080 |
| API health (via nginx) | http://localhost:8080/api/health |
| API direct (debug) | http://localhost:8000/api/health |
| Tsurugi | `tcp://localhost:12345` |
| UDTF gRPC | `localhost:50051` |

On first startup, `plugin-builder` builds UDTF plugins into a shared volume, then Tsurugi loads them before `db-init` runs.

### Services

| Service | Role |
|---------|------|
| `plugin-builder` | Builds Tsurugi UDF plugins from `udtf/proto/` (one-shot) |
| `tsurugi` | Tsurugi DB (`ghcr.io/project-tsurugi/tsurugidb:latest`) |
| `db-init` | Applies DDL/DML and demo data |
| `udtf` | gRPC solve server for `APPLY Solve` |
| `backend` | FastAPI API |
| `frontend` | Vue/Quasar UI (nginx on port 8080) |

### Environment variables (`.env`)

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENAI_API_KEY` | No | Enables AI chat (OpenAI). UI and manual solve work without it |
| `LLM_PROVIDER` | No | Default `openai`. Use `openai` or configure Ollama via `OLLAMA_BASE_URL` |
| `LLM_DEFAULT_MODEL` | No | Default `gpt-4o-mini` |
| `OLLAMA_BASE_URL` | No | Default `http://host.docker.internal:11434` in compose |
| `CORS_ORIGINS` | No | Default `http://localhost:8080` |

`.env` is used mainly for LLM settings. Tsurugi endpoints in compose are set in `docker-compose.yml`.

### Rebuilding UDF plugins

Plugins must be placed **before** Tsurugi starts. After changing `udtf/proto/`:

```bash
docker compose down
docker compose build plugin-builder
docker compose up --build
```

If plugins were updated while Tsurugi was running, restart Tsurugi after rebuilding:

```bash
docker compose restart tsurugi
```

## Manual build (without Docker)

### Prerequisites

- Python 3.12+
- Node.js 20+
- Running Tsurugi on `tcp://127.0.0.1:12345` (recommended on Windows)
- UDTF plugin built and registered (see `udtf/README.md`)

### Steps

```bash
python -m venv wenv
source wenv/bin/activate   # Windows: wenv\Scripts\activate
pip install -e backend[dev]

python tools/db_init.py
cd backend && uvicorn app.main:app --reload

cd frontend && npm install && npm run dev
```

Open http://localhost:5173 (Vite dev server).

## Tsurugi

tsurugi-or uses [Tsurugi](https://github.com/project-tsurugi/tsurugidb). Docker Compose pulls the official image automatically.

## Verification

```bash
python tools/verify_solvers.py
pytest backend/tests/ -m "not integration"
```
