# Sentinelle

Competitive intelligence platform: describe what to watch, collect public data responsibly, and get comparisons, trends and reports where every figure links back to the page it came from.

**Status:** version 2, phases 0 to 3 of 8 (up to sources and scheduling), waiting for review. See the [roadmap](docs/roadmap-v2.md) for what exists and what is planned.

## Run it

Needs Docker Desktop.

```powershell
docker compose up -d --build --wait            # first build: about 10 minutes
docker compose exec backend python -m app.seed --run
```

| What | Where |
|---|---|
| Application | http://localhost:5183 (`demo@sentinelle.ma` / `Demo2026!`) |
| API documentation | http://localhost:8010/docs |
| File storage | http://localhost:9111 (`minioadmin` / `minioadmin`) |
| Demo shops | http://localhost:8775/novatel.html |

Version 1 uses other ports, so both can run on the same computer. All ports accept connections from this computer only.

Without Docker, on Windows: `.\scripts\dev-no-docker.ps1` (SQLite, one user, no Redis).

## Documentation

- [User guide](docs/guide/user.md)
- [Administration](docs/guide/admin.md): settings, database roles, upgrade from version 1
- [Development](docs/guide/developer.md): repository layout, tests, conventions
- [Architecture](docs/architecture-v2.md), [decisions](docs/adr/README.md), [phase reports](docs/phases/phase-2.md)

`.\scripts\run-tests.ps1` runs the same checks as CI.

Sentinelle started as a group project at INPT (course Web Analysis and Competitive Intelligence). The original team is listed in [TEAM.md](TEAM.md).
