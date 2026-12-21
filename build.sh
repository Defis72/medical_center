#!/usr/bin/env bash
# Сборка для Render.com (Build Command: ./build.sh)
set -o errexit

pip install -r requirements-prod.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input

if [ "${LOAD_DEMO_DATA:-1}" = "1" ]; then
    python manage.py load_data
fi

if [ -n "$DJANGO_SUPERUSER_USERNAME" ]; then
    python manage.py createsuperuser --no-input || true
fi
