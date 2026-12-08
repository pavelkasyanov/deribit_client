# Локальная разработка

## Установка инструментов

Нужны [mise](https://mise.jdx.dev/) и uv. Версии Python 3.12 и uv задаются в `mise.toml`.

```sh
mise install
mise run setup
```

`mise run setup` создаёт `.venv` и устанавливает проект вместе с тестовыми зависимостями из `uv.lock`.

## Команды

```sh
mise run test-db-up  # поднять отдельную PostgreSQL БД для тестов
mise run test        # тесты + минимум 90% coverage; отчёты в терминале, htmlcov/index.html и coverage.xml
mise run test-db-down # остановить тестовую БД
mise run lint        # Ruff, проверка форматирования и mypy
mise run api     # запустить FastAPI с autoreload
mise run worker  # запустить Celery worker и beat
```

Тесты используют отдельную БД `deribit_test` в контейнере `test-db` на порту `5433`, не SQLite и не базу приложения. Подключение можно переопределить переменной `TEST_DATABASE_URL`. Не указывайте URL production-базы: фикстуры создают/удаляют таблицы и очищают тестовые данные.

Для нестандартного имени или адреса тестовой БД нужно явно задать `TEST_DATABASE_CONFIRM_NAME`, равный имени из URL. База приложения `deribit` и системные базы запрещены независимо от подтверждения.

Для локального запуска API и worker нужна доступная PostgreSQL; адрес БД задаётся через `DATABASE_URL` (см. `.env.example`). Для локальной БД приложения можно запустить `docker compose up db`.

API доступен на `http://localhost:8001`. БД приложения публикуется только на `127.0.0.1:8002`, тестовая — на `127.0.0.1:5433`. Для локального API укажите соответствующий порт в `DATABASE_URL`. Если в `.env` задан `POSTGRES_PORT=8001`, замените его на `8002`, чтобы избежать конфликта с API. `worker` и `worker-local` используют `.local/celery`, если путь не переопределён экспортированной переменной `CELERY_FILESYSTEM_DIR`.

`/health/live` проверяет доступность API; `/health/ready` — БД и свежесть цен по всем тикерам. На пустой базе readiness возвращает `503` до первого сбора. Возраст наблюдений виден в `age_seconds`; порог задаётся через `PRICE_STALENESS_THRESHOLD_SECONDS`.

Внешний HTTP-клиент приложения — aiohttp. `httpx2` используется только как зависимость тестового клиента Starlette/FastAPI.
