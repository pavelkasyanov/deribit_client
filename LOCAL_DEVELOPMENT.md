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
mise run lint        # Ruff lint и проверка форматирования
mise run api     # запустить FastAPI с autoreload
mise run worker  # запустить Celery worker и beat
```

Тесты используют отдельную БД `deribit_test` в контейнере `test-db` на порту `5433`, не SQLite и не базу приложения. Подключение можно переопределить переменной `TEST_DATABASE_URL`. Не указывайте URL production-базы: фикстуры создают/удаляют таблицы и очищают тестовые данные.

Для локального запуска API и worker нужна доступная PostgreSQL; адрес БД задаётся через `DATABASE_URL` (см. `.env.example`). Для локальной БД приложения можно запустить `docker compose up db`.

Внешний HTTP-клиент приложения — aiohttp. `httpx2` используется только как зависимость тестового клиента Starlette/FastAPI.
