# Deribit Index Price Service

A small asynchronous service that collects Deribit BTC/USD and ETH/USD index prices once per minute, stores a price history in PostgreSQL, and exposes the stored data through a versioned FastAPI API.

## Features

- Fetches `btc_usd` and `eth_usd` index prices from Deribit's public API using `aiohttp`.
- Uses Celery Beat to schedule collection and a Celery worker to execute it.
- Stores ticker, index price, and UNIX timestamp (seconds) in PostgreSQL.
- Provides read-only GET endpoints for full history, latest value, and time-range queries.
- Uses asynchronous SQLAlchemy with `asyncpg`.
- Includes PostgreSQL-backed tests, Ruff lint/format checks, and a 90% minimum test coverage gate.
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

   The app waits for PostgreSQL's health check before starting. The API listens on port `8000`; Celery worker and Beat run in the same `app` container.

4. Open the API documentation:

   - Swagger UI: <http://localhost:8000/docs>
   - ReDoc: <http://localhost:8000/redoc>
   - OpenAPI schema: <http://localhost:8000/openapi.json>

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
- Configure an HTTPS reverse proxy in front of port `8000`; the app container itself does not terminate TLS.
- Restrict access to the API as appropriate. PostgreSQL is not published to the host by the default Compose file, so keep it on the private Compose network.
- Back up `postgres_data` or use regular PostgreSQL dumps and verify restoration procedures.
- The API currently returns full history without pagination; consider pagination/retention policies if the database grows significantly.
- The bundled filesystem Celery broker is for a single app container, not a horizontally scaled deployment. Use a shared Redis or RabbitMQ broker before adding replicas.
- Add and run database migrations before applying schema changes to deployed data.

## Configuration

Docker Compose reads `.env` from the project directory. The following variables are supported:

| Variable | Default | Description |
| --- | --- | --- |
| `POSTGRES_DB` | `deribit` | Database initialized by the PostgreSQL container. |
| `POSTGRES_USER` | `postgres` | PostgreSQL user initialized by the container. |
| `POSTGRES_PASSWORD` | `postgres` | PostgreSQL password. Change this outside local development. |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@db:5432/deribit` | Async SQLAlchemy URL used by the app. In Compose, use host `db`, not `localhost`. Keep credentials and database name in sync with the PostgreSQL variables. |
| `DATABASE_CONNECT_TIMEOUT_SECONDS` | `10` | PostgreSQL connection timeout. |
| `DATABASE_POOL_TIMEOUT_SECONDS` | `30` | Maximum wait for a connection from the SQLAlchemy pool. |
| `DERIBIT_INDEX_PRICE_URL` | `https://deribit.com/api/v2/public/get_index_price` | Deribit public index-price endpoint. |
| `DERIBIT_HTTP_TIMEOUT_SECONDS` | `10` | Timeout for the Deribit HTTP request. |
| `PRICE_COLLECTION_INTERVAL_SECONDS` | `60` | Celery Beat collection interval. |
| `CELERY_TASK_SOFT_TIME_LIMIT_SECONDS` | `50` | Celery soft task time limit. |
| `CELERY_TASK_TIME_LIMIT_SECONDS` | `55` | Celery hard task time limit; should exceed the soft limit. |
| `POSTGRES_HEALTHCHECK_TIMEOUT` | `5s` | Docker Compose PostgreSQL health-check timeout. |

Settings can also be supplied as environment variables when running the application directly. For local, non-container execution, the default database URL points to `localhost:5432`.

## API

All endpoints are GET requests and require the `ticker` query parameter. Supported values are `btc_usd` and `eth_usd` (case-insensitive).

### Get all stored prices

```http
GET /api/v1/prices?ticker=btc_usd
```

Returns all stored records for the ticker in ascending timestamp order.

### Get the latest price

```http
GET /api/v1/prices/latest?ticker=eth_usd
```

Returns the most recently stored record. Returns `404` if no history exists for the ticker.

### Get prices filtered by time

```http
GET /api/v1/prices/history?ticker=btc_usd&from_ts=1700000000&to_ts=1700003600
```

`from_ts` and `to_ts` are optional, inclusive UNIX timestamps in seconds. Either bound can be provided independently. A range where `from_ts > to_ts` returns `422`.

Successful responses contain records with this shape:

```json
{
  "ticker": "btc_usd",
  "price": 61234.5,
  "timestamp": 1700000000
}
```

Invalid tickers and ranges return `422`. Application errors use a JSON body with `code` and `detail`; unexpected server errors return a generic `500` response and are logged server-side. Deribit upstream failures are represented as `502` errors.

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

Run the API and worker in separate terminals:

```sh
mise run api
mise run worker
```

Set `DATABASE_URL` in `.env` or the shell to point to the local database. The API's development server reloads on code changes.

## Tests and coverage

Tests use a dedicated PostgreSQL database (`deribit_test`), not SQLite or the application database. The test fixture creates and drops its tables, so never set `TEST_DATABASE_URL` to a production or application database.

Start the dedicated test database, run tests, and stop the database:

```sh
mise run test-db-up
mise run test
mise run test-db-down
```

The test database is exposed on `localhost:5433`. Override its URL with `TEST_DATABASE_URL` if needed. The test command enforces at least 90% coverage and generates:

- Terminal summary with uncovered lines
- `htmlcov/index.html` (HTML report)
- `coverage.xml` (CI-friendly XML report)

## Linting and formatting

Linting is a separate command and is not included in the test run:

```sh
mise run lint
```

It runs `ruff check` and verifies formatting with `ruff format --check`.

## GitHub Actions

`.github/workflows/ci.yml` runs on pushes and pull requests. It has separate lint and test jobs. The test job starts PostgreSQL 16 as a GitHub Actions service, runs the test suite with the 90% coverage requirement, and uploads HTML/XML coverage reports as a workflow artifact.

## Design decisions

- **Two runtime containers:** Compose contains only `app` and `db`, as requested. The API, Celery worker, and Celery Beat run together in `app`.
- **Filesystem Celery broker:** A filesystem transport avoids requiring a third Redis/RabbitMQ container. It is suitable for the single-container setup here, but it is not a shared broker for multiple app replicas. For horizontal scaling or a production deployment with independent worker processes, use Redis or RabbitMQ and provision it as a broker service.
- **Layered code:** HTTP endpoints stay in `api`; domain/business rules live in `core/services`; database queries live in `core/repositories`; scheduled jobs live in `workers`. Core errors are translated centrally by API exception handlers.
- **Versioned API:** Routes are mounted under `/api/v1` so future API versions can be added independently.
- **UNIX timestamps in seconds:** Stored timestamps use integer seconds, matching the public API contract and simplifying inclusive time-range filtering.
- **Append-only price history:** Each collection stores a new observation instead of overwriting the previous price, preserving historical data.
- **Async I/O:** `aiohttp` handles Deribit requests, while SQLAlchemy's async engine and `asyncpg` handle database operations.
- **Database schema creation:** The current application creates tables on startup. A production migration workflow (for example, Alembic) should be added before evolving the schema in a deployed environment.

## License

No license is currently specified for this repository.
