# Deribit Index Price Service

A small asynchronous service that collects Deribit BTC/USD and ETH/USD index prices once per minute, stores a price history in PostgreSQL, and exposes the stored data through a versioned FastAPI API.

## Features

- Fetches `btc_usd` and `eth_usd` index prices from Deribit's public API using `aiohttp`.
- Uses Celery Beat to schedule collection and a Celery worker to execute it.
- Stores ticker, index price, and database-generated timezone-aware observation time in PostgreSQL.
- Provides read-only GET endpoints for paginated history, latest value, and time-range queries.
- Uses asynchronous SQLAlchemy with `asyncpg`.
- Includes PostgreSQL-backed tests, Ruff lint/format checks, mypy, and a 90% minimum test coverage gate.
- Exposes liveness/readiness checks, including per-ticker observation age and stale-data detection.
- Provides a Docker Compose deployment with two services: `app` and `db`.

## Architecture

```text
app/
├── api/                 # FastAPI app, exception handlers, versioned HTTP routes
│   └── v1/
├── core/                # Config, database, domain errors, models, schemas,
│   │                    # Deribit client, repositories, and services
│   ├── clients/
│   ├── repositories/
│   └── services/
└── workers/              # Celery app and scheduled task

tests/
├── api/
├── core/
└── workers/
```

The API router is mounted under `/api/v1`. The service layer owns business rules, repositories encapsulate database access, and API exception handlers translate application errors into HTTP responses.

## Requirements

For container deployment:

- Docker Engine
- Docker Compose v2

For local development:

- [mise](https://mise.jdx.dev/)
- Docker (the tests use a dedicated PostgreSQL container)

Python 3.12 and uv are managed by mise. The project supports Python 3.11 and newer.

## Quick start with Docker Compose

1. Copy the example environment file and set credentials appropriate for your environment:

   ```sh
   cp .env.example .env
   ```

   The example values are for local development only. In particular, change `POSTGRES_PASSWORD` and update `DATABASE_URL` to use the same username, password, and database name. Do not commit `.env` or use the example credentials in a public deployment.

2. Build and start the application and database:

   ```sh
   docker compose up --build -d
   ```

3. Check service status and logs:

   ```sh
   docker compose ps
   docker compose logs -f app
   ```

   The app waits for PostgreSQL's health check before starting. The API listens on port `8001` both inside the container and on the host; Celery worker and Beat run in the same non-root `app` container. Runtime Python dependencies are installed from `uv.lock` using `uv sync --locked`.

4. Open the API documentation:

   - Swagger UI: <http://localhost:8001/docs>
   - ReDoc: <http://localhost:8001/redoc>
   - OpenAPI schema: <http://localhost:8001/openapi.json>

To stop the application without removing the persisted database volume:

```sh
docker compose down
```

The named `postgres_data` volume preserves price history across container restarts and rebuilds. Removing volumes is destructive and deletes the database data:

```sh
docker compose down -v
```

For routine updates after pulling a new revision:

```sh
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 app
```

Back up the database before upgrades or other maintenance:

```sh
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > deribit-backup.sql
```

The PostgreSQL image uses `POSTGRES_*` variables to initialize a **new** data directory. Changing these variables later does not change credentials or rename the database in an existing `postgres_data` volume; apply database changes deliberately with PostgreSQL tools.

### Production deployment checklist

- Replace all example credentials and keep `.env` out of source control.
- Configure an HTTPS reverse proxy in front of port `8001`; the app container itself does not terminate TLS.
- Restrict access to the API as appropriate. PostgreSQL is published only on host loopback (`127.0.0.1:8002` by default) for local development, not on all host interfaces. For a container-only production deployment, remove the `db.ports` section entirely; the app will still reach PostgreSQL at `db:5432` on the private Compose network.
- Back up `postgres_data` or use regular PostgreSQL dumps and verify restoration procedures.
- Database migrations run once in the container entrypoint before the API and worker start. Review migrations and back up the database before deploying schema changes.
- The API bounds list responses with pagination; consider retention policies as the database grows.
- Both services use `restart: unless-stopped`. The app entrypoint terminates the companion process if API or worker exits; Compose allows 60 seconds for graceful shutdown. Docker marks failed readiness checks as unhealthy, but does not restart a container solely because it is unhealthy; alert on that state.
- Monitor `/health/ready`, including each ticker's `age_seconds`. Missing or stale observations return `503`, even when the API process is alive. Adjust the staleness threshold and health-check startup grace period if collection runs less frequently than the defaults.
- The bundled filesystem Celery broker is for a single app container, not a horizontally scaled deployment. Use a shared Redis or RabbitMQ broker before adding replicas.
- Add and run database migrations before applying schema changes to deployed data.

## Configuration

Docker Compose reads `.env` from the project directory. The following variables are supported:

| Variable | Default | Description |
| --- | --- | --- |
| `POSTGRES_DB` | `deribit` | Database initialized by the PostgreSQL container. |
| `POSTGRES_USER` | `postgres` | PostgreSQL user initialized by the container. |
| `POSTGRES_PASSWORD` | `postgres` | PostgreSQL password. Change this outside local development. |
| `POSTGRES_PORT` | `8002` | Host loopback port used to connect to PostgreSQL at `127.0.0.1`; not exposed on other host interfaces. Do not set it to `8001`, which is reserved for the API. |
| `SUPPORTED_TICKERS` | `["btc_usd", "eth_usd"]` | JSON array of Deribit index tickers to collect and expose. |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@db:5432/deribit` | Async SQLAlchemy URL used by the app. In Compose, use host `db`, not `localhost`. Keep credentials and database name in sync with the PostgreSQL variables. |
| `DATABASE_CONNECT_TIMEOUT_SECONDS` | `10` | PostgreSQL connection timeout. |
| `DATABASE_POOL_TIMEOUT_SECONDS` | `30` | Maximum wait for a connection from the SQLAlchemy pool. |
| `API_DEFAULT_PAGE_SIZE` | `100` | Default number of records per list response; must be positive and no greater than `API_MAX_PAGE_SIZE`. |
| `API_MAX_PAGE_SIZE` | `1000` | Maximum allowed `limit` for list responses; must be positive. |
| `API_MAX_OFFSET` | `100000` | Largest accepted non-negative `offset`; limits expensive deep scans. Pagination bounds must fit PostgreSQL `BIGINT`. |
| `HEALTHCHECK_URL` | `http://127.0.0.1:8001/health/ready` | URL used by the container's health-check command. |
| `HEALTHCHECK_TIMEOUT_SECONDS` | `5` | Positive finite timeout for readiness database checks and health-check HTTP requests. |
| `PRICE_STALENESS_THRESHOLD_SECONDS` | `180` | Maximum acceptable age of the latest observation for every supported ticker. |
| `DERIBIT_URL` | `https://deribit.com` | Base URL for the Deribit public API. |
| `DERIBIT_HTTP_TIMEOUT_SECONDS` | `10` | Timeout for the Deribit HTTP request. |
| `DERIBIT_RETRY_ATTEMPTS` | `3` | Maximum attempts for a Deribit request, including the first attempt. |
| `DERIBIT_RETRY_BACKOFF_SECONDS` | `0.5` | Exponential-jitter retry delay multiplier; zero disables waiting between attempts. |
| `DERIBIT_MAX_CONCURRENT_REQUESTS` | `10` | Maximum concurrent Deribit requests, from 1 to 20. |
| `PRICE_COLLECTION_INTERVAL_SECONDS` | `60` | Celery Beat collection interval. |
| `CELERY_FILESYSTEM_DIR` | `/var/run/celery` | Directory used by Celery's filesystem broker for incoming, outgoing, and processed messages. |
| `CELERY_TASK_SOFT_TIME_LIMIT_SECONDS` | `50` | Celery soft task time limit. |
| `CELERY_TASK_TIME_LIMIT_SECONDS` | `55` | Celery hard task time limit; should exceed the soft limit. |
| `POSTGRES_HEALTHCHECK_TIMEOUT` | `5s` | Docker Compose PostgreSQL health-check timeout. |

Settings can also be supplied as environment variables when running the application directly. For local, non-container execution, the default database URL points to `localhost:5432`.

All application settings listed above are explicitly forwarded by Compose. A `.env` entry is not automatically inherited by a container unless Compose forwards it. The default broker directory is owned by the non-root app user; custom `CELERY_FILESYSTEM_DIR` locations must also be writable by that user (UID `10001`).

Run migrations manually with `uv run alembic upgrade head`. The local API and worker tasks run this command before starting.

## API

All price endpoints are GET requests and require the `ticker` query parameter. Supported values are `btc_usd` and `eth_usd` (case-insensitive).

### Get a page of stored prices

```http
GET /api/v1/prices?ticker=btc_usd&limit=100&offset=0
```

Returns a page of records for the ticker, ordered by observation time ascending (oldest first), then by record ID ascending to break timestamp ties.

Both `/prices` and `/prices/history` accept:

| Parameter | Default | Description |
| --- | --- | --- |
| `limit` | `100` | Records to return, from `1` to `1000` inclusive. Defaults and maximum are configurable using `API_DEFAULT_PAGE_SIZE` and `API_MAX_PAGE_SIZE`. |
| `offset` | `0` | Matching records to skip, from `0` to `API_MAX_OFFSET` (`100000` by default). |

Pagination is applied in PostgreSQL before loading records into application memory. Invalid pagination parameters return `422`. Responses remain JSON arrays; an offset past the last record returns `[]`.

**Behavior change:** requests without pagination parameters now return only the first page, not the complete history. To retrieve subsequent pages, increase `offset` by `limit` until a page contains fewer than `limit` records. Separate requests do not share a database snapshot; concurrent inserts of older observations can shift offsets. Large offsets can also become slower as the database grows.

For ranges beyond the maximum offset, narrow the request using the history time filters. Cursor pagination is not part of this API; the offset cap intentionally prevents arbitrarily deep scans.

### Get the latest price

```http
GET /api/v1/prices/latest?ticker=eth_usd
```

Returns the most recently stored record. Returns `404` if no history exists for the ticker.

### Get prices filtered by time

```http
GET /api/v1/prices/history?ticker=btc_usd&from_time=2023-11-14T22:13:20Z&to_time=2023-11-14T23:13:20Z&limit=100&offset=0
```

`from_time` and `to_time` are optional, inclusive ISO-8601 date-times and must include a timezone (for example, `2023-11-14T22:13:20Z`). Either bound can be provided independently. They are compared directly against the stored timezone-aware timestamps. A range where `from_time > to_time` returns `422`.

Time and ticker filters are applied before pagination. Results use the same ascending time/ID ordering as `/prices`.

Successful responses contain records with this shape:

```json
{
  "ticker": "btc_usd",
  "price": 61234.5,
  "timestamp": "2023-11-14T22:13:20Z"
}
```

Invalid tickers and ranges return `422`. Application errors use a JSON body with `code` and `detail`; unexpected server errors return a generic `500` response and are logged server-side. Deribit upstream failures are represented as `502` errors.

### Health checks

- `GET /health/live`: returns `200` when the API can serve requests; does not access PostgreSQL.
- `GET /health/ready`: queries PostgreSQL for every supported ticker. Returns `200` when all observations are fresh, `503` when any are missing/stale or the database is unavailable. Successful database checks return `status` and a `prices` map containing each ticker's latest `timestamp`, `age_seconds`, and `stale` flag.

Readiness is initially `503` on an empty database until the first successful collection. The Docker health check runs every 30 seconds, with a 120-second startup grace period and three retries. It does not call Deribit directly. Use an external monitor to alert on failed readiness; no external monitoring service is bundled.

## Local development

Install the configured Python and uv versions, then install the project and development dependencies:

```sh
mise install
mise run setup
```

Start the application PostgreSQL service if developing locally:

```sh
docker compose up -d db
```

This publishes PostgreSQL at `127.0.0.1:8002` (or `POSTGRES_PORT` if configured). Set the local `DATABASE_URL` to use that address and your configured credentials; the direct-run default `localhost:5432` does not match the Compose host port. Inside Compose, the app continues to use `db:5432`.

When upgrading an existing local setup, change any `POSTGRES_PORT=8001` override to `POSTGRES_PORT=8002` and update any explicitly configured `HEALTHCHECK_URL` to use port `8001`. Local API/worker database URLs should use the new host database port; the container database URL remains unchanged.

Run the API and worker in separate terminals:

```sh
mise run api
mise run worker
```

The local API also listens at <http://localhost:8001>.

Alternatively, start the same local worker and Beat using this alias (do not run both worker commands simultaneously):

```sh
mise run worker-local
```

`worker-local` is an alias for `worker`. Both use `.local/celery` unless `CELERY_FILESYSTEM_DIR` is exported in the shell, create the broker/control directories, and run migrations before starting. Beat schedules collection at `PRICE_COLLECTION_INTERVAL_SECONDS` (60 seconds by default). Make sure PostgreSQL is running and `DATABASE_URL` is configured first.

Set `DATABASE_URL` in `.env` or the shell to point to the local database. The API's development server reloads on code changes.

## Tests and coverage

Tests use a dedicated PostgreSQL database (`deribit_test`), not SQLite or the application database. The test fixture creates and drops its tables, so never set `TEST_DATABASE_URL` to a production or application database.

Before opening a test connection, fixtures verify the URL. Loopback hosts with database name `deribit_test` are allowed by default. For a different disposable database or a non-loopback host, explicitly set `TEST_DATABASE_CONFIRM_NAME` to the exact database name after checking the target. Application database `deribit` and PostgreSQL system databases are always rejected. Confirmation is not permission to use a production or shared database.

Start the dedicated test database, run tests, and stop the database:

```sh
mise run test-db-up
mise run test
mise run test-db-down
```

The test database is published only on `127.0.0.1:5433`. Override its URL with `TEST_DATABASE_URL` if needed. The test command enforces at least 90% coverage and generates:

- Terminal summary with uncovered lines
- `htmlcov/index.html` (HTML report)
- `coverage.xml` (CI-friendly XML report)

## Linting and formatting

Linting is a separate command and is not included in the test run:

```sh
mise run lint
```

It runs `ruff check`, verifies formatting with `ruff format --check`, and checks all application modules with mypy. Tests include repeated Celery executions against PostgreSQL, partial/complete collection failures, invalid upstream prices, database constraints, pagination boundaries, health checks, and test-database safety guards.

## GitHub Actions

`.github/workflows/ci.yml` runs on pull requests and pushes to `master` only; pushes to other branches or tags do not start GitHub CI checks. It has separate lint/type-check, test, and Docker jobs. The test job starts PostgreSQL 16 as a GitHub Actions service, applies Alembic migrations, runs the test suite with the 90% coverage requirement, and uploads HTML/XML coverage reports. The Docker job builds the locked runtime image and checks the non-root user and broker directory permissions. The separate GitLab mirror workflow still runs on all branch/tag pushes so those refs can be tested by GitLab CI.

### Mirror GitHub to GitLab

`.github/workflows/mirror.yml` maintains a **one-way mirror from GitHub to GitLab** on every branch/tag push, including nested branch names and ref deletions. It can also be started manually with **Run workflow**. Mirror runs are serialized and fetch the current source refs before pushing.

Configure the GitHub repository under **Settings → Secrets and variables → Actions**:

| Type | Name | Value |
| --- | --- | --- |
| Optional repository variable | `GITLAB_REPOSITORY_URL` | Override the default destination `https://gitlab.com/kpavel0206/deribit_client.git`. Subgroups and self-managed GitLab hosts are supported. Do not embed credentials. |
| Repository secret | `GITLAB_TOKEN` | A GitLab personal or project access token with `write_repository` scope and permission to push to the destination project. |

Create the destination GitLab project first, preferably empty. Align its default branch with GitHub's. Configure protected branches/tags to permit the mirroring token's required operations; protected refs can reject updates or deletions, and rewritten branches require force-push permission. The workflow supplies credentials through a temporary askpass helper rather than placing the token in a URL or Git configuration.

**Destructive synchronization:** GitHub is the source of truth. The workflow force-updates branches and tags, and deletes destination branches/tags missing from GitHub. Do not make independent commits in the GitLab mirror. Updates are atomic: a rejected ref prevents the entire push. Only `refs/heads/*` and `refs/tags/*` are mirrored, not GitHub pull-request refs, remote-tracking refs, issues, merge requests, or project settings. This intentionally avoids the broader and potentially unsafe `git push --mirror` behavior.

Mirrored pushes can trigger the GitLab pipeline defined in `.gitlab-ci.yml`. Mirroring is independent of the GitHub CI result; it copies pushed refs even if their CI checks fail.

## GitLab CI/CD

`.gitlab-ci.yml` provides the equivalent pipeline for GitLab. Every push to any branch or tag starts a pipeline, including branches with open merge requests. Merge request events also start pipelines, so a push to a branch with an open merge request can create both a branch pipeline and a merge request pipeline. There are no branch-name filters.

- **`lint`**: Ruff checks, formatting validation, and mypy, matching `mise run lint`.
- **`tests`**: an isolated PostgreSQL 16 service, Alembic migrations, and pytest with the same 90% coverage gate. JUnit results, Cobertura XML coverage, and the HTML coverage report are uploaded even when the job fails, and retained for one week.
- **`docker`**: builds the runtime image from `uv.lock`, verifies its non-root user, and checks that broker directories are writable. It runs after both check jobs succeed. The image is validated locally within the job; it is not pushed to a registry and nothing is deployed.

Python jobs use Python 3.12 and uv `0.13.13`, matching `mise.toml`, and cache uv downloads using `uv.lock` as the cache key. The test database is reached at `postgres:5432`, not `localhost:5433`; `TEST_DATABASE_CONFIRM_NAME=deribit_test` explicitly permits this isolated service. Before migrations, the job validates the target, waits up to 60 seconds for PostgreSQL, and sets `DATABASE_URL` to the same test URL.

### GitLab Runner requirements

Use a Linux runner with the **Docker executor**. The Docker job uses Docker-in-Docker (`docker:29-dind`) and requires privileged service support. For a self-managed, dedicated runner, the standard configuration is:

```toml
[[runners]]
  executor = "docker"
  [runners.docker]
    image = "python:3.12-slim"
    privileged = true
    volumes = ["/cache"]
```

This is an excerpt to merge into the runner's existing `config.toml`, not a replacement for its registration settings. If runners have different capabilities, assign the Docker job an appropriate runner tag. Lint and test jobs do not themselves require privileged mode.

**Security:** privileged runners must be isolated and reserved for trusted code. This configuration deliberately disables Docker daemon TLS only on the private per-job network (`FF_NETWORK_PER_BUILD=true`); do not expose port `2375` publicly or mount the host Docker socket. Runner configuration is outside the repository and cannot be enabled by `.gitlab-ci.yml` alone. Runners without Docker-in-Docker support need a different container-build strategy.

## Design decisions

- **Two runtime containers:** Compose contains only `app` and `db`, as requested. The API, Celery worker, and Celery Beat run together in `app`.
- **Filesystem Celery broker:** A filesystem transport avoids requiring a third Redis/RabbitMQ container. It is suitable for the single-container setup here, but it is not a shared broker for multiple app replicas. For horizontal scaling or a production deployment with independent worker processes, use Redis or RabbitMQ and provision it as a broker service.
- **No task result backend:** Periodic collection ignores results, so unused RPC reply files do not accumulate. Failures still propagate to Celery and are logged. Scheduled tasks expire after one collection interval rather than collecting obsolete backlog; freshness is monitored through readiness.
- **Layered code:** HTTP endpoints stay in `api`; domain/business rules live in `core/services`; database queries live in `core/repositories`; scheduled jobs live in `workers`. Core errors are translated centrally by API exception handlers.
- **Versioned API:** Routes are mounted under `/api/v1` so future API versions can be added independently.
- **Timezone-aware timestamps:** Price observations are stored as PostgreSQL `TIMESTAMPTZ` values and returned as ISO-8601 date-times.
- **Append-only price history:** Each collection stores a new observation instead of overwriting the previous price, preserving historical data.
- **Async I/O:** `aiohttp` handles Deribit requests, while SQLAlchemy's async engine and `asyncpg` handle database operations.
- **Database migrations:** Alembic applies versioned schema changes before API and worker startup; the API factory itself does not connect to the database or create tables.

## License

No license is currently specified for this repository.
