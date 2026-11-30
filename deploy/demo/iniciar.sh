#!/bin/sh
# Arranque del sitio de demostración: Django (gunicorn) por dentro y nginx hacia afuera en $PORT.
set -e

# Render indica el puerto en $PORT (10000 por defecto)
sed -i "s/listen 80;/listen ${PORT:-10000};/" /etc/nginx/conf.d/default.conf

# Por si la imagen trae migraciones nuevas sobre la base horneada (normalmente no hace nada)
su appuser -s /bin/sh -c "python manage.py migrate --noinput" >/dev/null

# Django: 1 proceso con 4 hilos para caber en 512 MB de RAM
gunicorn config.wsgi:application \
  --user appuser \
  --bind 127.0.0.1:8000 \
  --workers 1 --threads 4 --worker-class gthread \
  --timeout 60 &

# nginx en primer plano: si se cae, el contenedor se reinicia
exec nginx -g "daemon off;"
