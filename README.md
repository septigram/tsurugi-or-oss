# tsurugi-or

Combinatorial optimization service using Google OR-Tools through Tsurugi UDTF, with an AI chat UI and visualization widgets.

[日本語](README-ja.md)

FastAPI + Vue/Quasar + Tsurugi + LangGraph. Try scheduling, vehicle routing, and 3D packing demos in the browser. **LLM is optional** — DB, API, manual solve, and widgets work without an API key.

![Screenshot](docs/images/tsurugi-or.png)

## Quick start

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:8080/

Set `OPENAI_API_KEY` in `.env` to enable AI chat. Without it, demo sessions and manual solve still work.

## Features

- Manufacturing line scheduling (job shop) demos
- Basic vehicle routing (VRP) demo
- 3D container packing demo
- AI chat for problem description and input organization (when LLM is configured)
- Table input editing and result widgets (timeline, map, table, 3D)
- Direct `APPLY Solve(...)` via tgsql for verification

## Requirements

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose v2
- AI (optional): `OPENAI_API_KEY` or Ollama on the host (`OLLAMA_BASE_URL` in `.env`)
- Database: [Tsurugi](https://github.com/project-tsurugi/tsurugidb) (included in `docker compose`)

Demo data is loaded automatically on first startup.

## Documentation

| Document | Description |
|----------|-------------|
| [docs/user-manual.md](docs/user-manual.md) | End-user guide (UI operations) |
| [BUILD.md](BUILD.md) | Build, environment variables, plugin rebuild |
| [docs/release-notes.md](docs/release-notes.md) | Release history |
| [udtf/README.md](udtf/README.md) | Solve UDTF arguments and output columns |

## License

Apache License 2.0. See [LICENSE](LICENSE).

## Security

See [SECURITY.md](SECURITY.md).

## Contributing

This repository is a publication mirror. See [CONTRIBUTING.md](CONTRIBUTING.md).
