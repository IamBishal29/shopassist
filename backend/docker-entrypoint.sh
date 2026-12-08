#!/bin/sh
# Migrate, then hand PID 1 to uvicorn so it receives SIGTERM and shuts down cleanly.
# Fine for one backend instance; with several replicas, run migrations as a one-off job.
set -eu

alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'
