#!/bin/bash
set -eu
celery -A app.workers.celery_app:celery_app worker -B --loglevel=INFO &
celery_pid=$!
uvicorn app.api.main:app --host 0.0.0.0 --port 8000 &
api_pid=$!
trap 'kill "$celery_pid" "$api_pid" 2>/dev/null || true' INT TERM EXIT
wait -n "$celery_pid" "$api_pid"
