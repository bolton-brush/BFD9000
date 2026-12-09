#!/usr/bin/env bash
set -e

echo "Running database migrations..."
python manage.py migrate --noinput

# Threaded workers keep one slow upload from blocking the application, and the longer
# timeout lets uploads over slow connections finish (#128). Gunicorn's defaults are a
# single synchronous worker that is restarted after 30 seconds.
echo "Starting gunicorn..."
exec gunicorn BFD9000.wsgi:application --bind 0.0.0.0:9000 \
  --worker-class gthread \
  --workers "${GUNICORN_WORKERS:-2}" \
  --threads "${GUNICORN_THREADS:-4}" \
  --timeout "${GUNICORN_TIMEOUT:-300}"
