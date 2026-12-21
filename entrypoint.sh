#!/bin/sh
set -e

python manage.py migrate --no-input
python manage.py collectstatic --no-input

if [ "${LOAD_DEMO_DATA:-1}" = "1" ]; then
    python manage.py load_data
fi

# суперпользователь создаётся, если заданы DJANGO_SUPERUSER_USERNAME / _PASSWORD / _EMAIL
if [ -n "$DJANGO_SUPERUSER_USERNAME" ]; then
    python manage.py createsuperuser --no-input || true
fi

exec gunicorn medical_center.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --access-logfile -
