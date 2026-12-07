# Agent guide

## Project

Deribit index-price service: periodically collect `btc_usd` and `eth_usd` index prices, persist append-only observations in PostgreSQL, and expose them through a versioned FastAPI API. Runtime stack: Python 3.12, FastAPI/Pydantic v2, SQLAlchemy async + asyncpg, aiohttp, Celery.

## Structure and ownership

- `app/api/`: FastAPI application, dependencies, exception handlers, and HTTP routers. Versioned routes are in `app/api/v1/` and mounted under `/api/v1`.
- `app/core/`: configuration, database setup, domain errors, ORM models, response schemas, Deribit client, repositories, and services.
- `app/workers/`: Celery app and scheduled task. Tasks should delegate to core services rather than implement business logic.
- `tests/`: tests grouped by API, core layers, and workers.
- `README.md`: user-facing setup, API, and deployment documentation.
- `pyproject.toml` and `uv.lock`: dependency metadata and locked development environment. `requirements.txt` lists runtime dependencies; keep it consistent when runtime dependencies change.
- `.github/workflows/ci.yml`: CI lint and PostgreSQL test jobs.

## Coding conventions

- Keep HTTP concerns in `api`, business rules in `core/services`, SQL access in `core/repositories`, and task orchestration in `workers`.
- Put application/domain exceptions in `app/core/errors.py`. Raise them from core code and translate them centrally in `app/api/exception_handlers.py`; do not add business-error `HTTPException` handling to routers.
- Use `aiohttp` for outbound application HTTP calls. `httpx2` is only a test dependency for Starlette's test client.
- Store collected timestamps as integer UNIX seconds. Keep price observations append-only.
- Read tunable URLs, schedules, and timeouts from `app/core/config.py` / environment variables rather than hardcoding them in business logic.
- Preserve the version prefix `/api/v1` and the three GET endpoints unless the requested change explicitly alters the API.

## Development and verification

Tool versions and commands are in `mise.toml`. Usual setup:

```sh
mise install
mise run setup
```

Run checks separately:

```sh
mise run lint
mise run test-db-up
mise run test
mise run test-db-down
```

`mise run lint` runs Ruff checks and formatting validation. `mise run test` runs pytest with coverage reports and enforces at least 90% coverage.

## PostgreSQL test safety

- Tests use the dedicated `deribit_test` PostgreSQL database, normally provided by `docker-compose.test.yml` on port `5433`.
- Test fixtures create/drop schema objects and clear rows. Never point `TEST_DATABASE_URL` at production, staging, or the application's development database.
- Do not replace PostgreSQL tests with SQLite; repository and API tests should exercise PostgreSQL behavior.
- GitHub Actions provisions PostgreSQL 16 as a service and runs the same lint/coverage checks.

## Runtime/deployment constraints

- The main `docker-compose.yml` intentionally has exactly two services: `app` and `db`. API, Celery worker, and Beat share the `app` container.
- Celery uses the filesystem transport to avoid a third broker container. This is a single-container compromise, not a shared broker for horizontal scaling; document any change to this assumption.
- Tables are currently created at API startup. Add/document migrations before introducing deployed schema changes.
- Keep `.env` secrets out of source control; `.env.example` contains local-development defaults only.
