#!/bin/sh
# Prepara la app antes de arrancar: migraciones, archivos estáticos y catálogo base.
set -e

python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py seed_catalog

exec "$@"
