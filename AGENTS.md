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
- `.github/workflows/ci.yml` and `.gitlab-ci.yml`: equivalent CI lint/type-check, PostgreSQL test, and container build jobs.
- `.github/workflows/mirror.yml`: one-way GitHub-to-GitLab branch/tag synchronization; token and destination are supplied by GitHub Actions settings, never committed.

## Coding conventions

- Keep HTTP concerns in `api`, business rules in `core/services`, SQL access in `core/repositories`, and task orchestration in `workers`.
- Put application/domain exceptions in `app/core/errors.py`. Raise them from core code and translate them centrally in `app/api/exception_handlers.py`; do not add business-error `HTTPException` handling to routers.
- Use `aiohttp` for outbound application HTTP calls. `httpx2` is only a test dependency for Starlette's test client.
- Store collected timestamps as database-generated timezone-aware PostgreSQL timestamps and expose ISO-8601 values. Keep price observations append-only and prices finite and positive.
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

`mise run lint` runs Ruff checks, formatting validation, and mypy for `app/`. `mise run test` runs pytest with coverage reports and enforces at least 90% coverage.

## PostgreSQL test safety

- Tests use the dedicated `deribit_test` PostgreSQL database, normally provided by `docker-compose.test.yml` on port `5433`.
- Test fixtures create/drop schema objects and clear rows. Never point `TEST_DATABASE_URL` at production, staging, or the application's development database.
- Fixtures allow local `deribit_test` by default. A different name or non-loopback host requires `TEST_DATABASE_CONFIRM_NAME` matching the exact disposable test database name; application/system database names are always rejected.
- Do not replace PostgreSQL tests with SQLite; repository and API tests should exercise PostgreSQL behavior.
- Both CI providers provision PostgreSQL 16 as a service and run the same lint/coverage checks. GitLab uses service host `postgres:5432` with explicit `TEST_DATABASE_CONFIRM_NAME=deribit_test`; GitHub Actions uses `localhost:5433`.

## Runtime/deployment constraints

- The main `docker-compose.yml` intentionally has exactly two services: `app` and `db`. API, Celery worker, and Beat share the `app` container.
- Celery uses the filesystem transport to avoid a third broker container. This is a single-container compromise, not a shared broker for horizontal scaling; document any change to this assumption.
- Celery results are disabled; all broker/control/Beat files belong under `CELERY_FILESYSTEM_DIR`. Initialize its directories before starting workers.
- Alembic migrations run before API/worker startup. This project has no production deployment yet; do not drop a developer database or change migration history without an explicit request.
- API and worker have separate engine lifecycles: the API reuses its engine until shutdown, while each task creates/disposes its own engine within one event loop.
- Keep list queries bounded and stably ordered. Readiness checks database access and freshness of every configured ticker; liveness does not access the database.
- The app container runs as a non-root user, uses locked runtime dependencies, and has a Docker readiness health check. An unhealthy status alone does not restart a container.
- Keep `.env` secrets out of source control; `.env.example` contains local-development defaults only.
