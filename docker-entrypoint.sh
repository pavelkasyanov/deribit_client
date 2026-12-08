#!/bin/bash
set -eu
pids=()

cleanup() {
    trap - EXIT INT TERM
    if [ "${#pids[@]}" -gt 0 ]; then
        kill -TERM "${pids[@]}" 2>/dev/null || true
        wait "${pids[@]}" 2>/dev/null || true
    fi
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

python -m app.workers.runtime
alembic upgrade head
celery -A app.workers.celery_app:celery_app worker -B --loglevel=INFO &
pids+=("$!")
uvicorn app.api.main:create_app --factory --host 0.0.0.0 --port 8001 &
pids+=("$!")
wait -n "${pids[@]}"
