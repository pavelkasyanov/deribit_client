FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PATH="/service/.venv/bin:$PATH"
WORKDIR /service
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY app ./app
COPY alembic.ini ./
COPY alembic ./alembic
RUN uv sync --locked --no-dev --no-editable
RUN groupadd --system app \
    && useradd --uid 10001 --gid app --no-create-home --home-dir /service app \
    && mkdir -p /var/run/celery/out /var/run/celery/processed /var/run/celery/control \
    && chown -R app:app /var/run/celery
COPY docker-entrypoint.sh ./
RUN chmod +x ./docker-entrypoint.sh
USER app
EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
    CMD ["python", "-m", "app.healthcheck"]
CMD ["./docker-entrypoint.sh"]
