"""
Configuración principal de YonkeParts.

Todas las variables sensibles o dependientes del entorno se leen desde
variables de entorno / archivo .env (python-decouple). Ver .env.example.
"""
from datetime import timedelta
from pathlib import Path

import dj_database_url
from decouple import Csv, config

BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Básicos
# ---------------------------------------------------------------------------
SECRET_KEY = config("DJANGO_SECRET_KEY", default="dev-inseguro-cambia-esto-en-produccion")
DEBUG = config("DJANGO_DEBUG", default=True, cast=bool)
ALLOWED_HOSTS = config("DJANGO_ALLOWED_HOSTS", default="localhost,127.0.0.1", cast=Csv())
CSRF_TRUSTED_ORIGINS = config(
    "CSRF_TRUSTED_ORIGINS", default="http://localhost:5173,http://localhost:8080", cast=Csv()
)

# URL pública del frontend (se usa para armar el link que va dentro del QR)
FRONTEND_URL = config("FRONTEND_URL", default="http://localhost:5173").rstrip("/")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Terceros
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    # Apps del proyecto
    "apps.common",
    "apps.accounts",
    "apps.stores",
    "apps.catalog",
    "apps.marketing",
    "apps.orders",
    "apps.reviews",
    "apps.billing",
    "apps.legal",
    "apps.notifications",
    "apps.vehicles",
    "apps.team",
    "apps.leads",
    "apps.ads",
    "apps.wanted",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ---------------------------------------------------------------------------
# Base de datos: SQLite en local, PostgreSQL en producción vía DATABASE_URL
# ---------------------------------------------------------------------------
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}
if DATABASES["default"]["ENGINE"].endswith("sqlite3"):
    # SQLite (desarrollo y pruebas): con muchos usuarios a la vez se bloqueaba («database is locked», lo detectó
    # la prueba de carga). WAL deja leer mientras alguien escribe; IMMEDIATE + timeout hace que las escrituras
    # esperen su turno en lugar de fallar. En producción se usa PostgreSQL, que no tiene este límite.
    DATABASES["default"]["CONN_MAX_AGE"] = 0
    DATABASES["default"]["OPTIONS"] = {
        "timeout": 20,
        "transaction_mode": "IMMEDIATE",
        "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
    }

# ---------------------------------------------------------------------------
# Caché compartida entre los procesos de gunicorn (vistas de anuncios, visitas, límites de peticiones).
# Se guarda en la misma base de datos: no requiere Redis. entrypoint.sh crea la tabla.
# ---------------------------------------------------------------------------
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "yp_cache",
        "TIMEOUT": 60 * 60,
        "OPTIONS": {"MAX_ENTRIES": 50000, "CULL_FREQUENCY": 4},
    }
}

# ---------------------------------------------------------------------------
# Usuarios y contraseñas
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"

# Argon2 primero: es el algoritmo recomendado por OWASP para hashear contraseñas
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

# Sitio de demostración (Render gratis): Argon2 con parámetros mínimos de OWASP para que el
# inicio de sesión sea rápido con 0.1 CPU. Ver apps/common/hashers.py y deploy/demo/.
DEMO_MODE = config("DEMO_MODE", default=False, cast=bool)
if DEMO_MODE:
    PASSWORD_HASHERS = ["apps.common.hashers.DemoArgon2PasswordHasher", *PASSWORD_HASHERS]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Client ID de Google (Google Identity Services). Vacío = botón de Google desactivado.
GOOGLE_OAUTH_CLIENT_ID = config("GOOGLE_OAUTH_CLIENT_ID", default="")

# ---------------------------------------------------------------------------
# Idioma y zona horaria
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "es-mx"
TIME_ZONE = config("TIME_ZONE", default="America/Ciudad_Juarez")
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Archivos estáticos y media
# ---------------------------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
# Las pruebas automáticas usan su propia carpeta (pruebas/.tmp/media) para no mezclar fotos
MEDIA_ROOT = Path(config("MEDIA_ROOT", default=str(BASE_DIR / "media")))

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# Opcional: imágenes en S3 (recomendado si despliegas en Render/Railway sin disco persistente)
USE_S3 = config("USE_S3", default=False, cast=bool)
if USE_S3:
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": config("AWS_STORAGE_BUCKET_NAME"),
            "region_name": config("AWS_S3_REGION_NAME", default="us-east-1"),
            "access_key": config("AWS_ACCESS_KEY_ID"),
            "secret_key": config("AWS_SECRET_ACCESS_KEY"),
            "default_acl": None,
            "querystring_auth": False,
            "file_overwrite": False,
        },
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Límites de subida (las imágenes se validan además por pieza)
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# ---------------------------------------------------------------------------
# Django REST Framework + JWT
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardPagination",
    "PAGE_SIZE": 12,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": config("THROTTLE_ANON", default="200/min"),
        "user": config("THROTTLE_USER", default="600/min"),
        "login": config("THROTTLE_LOGIN", default="10/min"),
        "register": config("THROTTLE_REGISTER", default="10/hour"),
        "payment": config("THROTTLE_PAYMENT", default="20/min"),
        "pickup": config("THROTTLE_PICKUP", default="15/min"),
        "lead": config("THROTTLE_LEAD", default="120/min"),
        "import": config("THROTTLE_IMPORT", default="10/hour"),
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=config("JWT_ACCESS_MINUTES", default=30, cast=int)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=config("JWT_REFRESH_DAYS", default=7, cast=int)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# ---------------------------------------------------------------------------
# CORS (solo necesario si el frontend vive en otro dominio)
# ---------------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = config(
    "CORS_ALLOWED_ORIGINS", default="http://localhost:5173,http://127.0.0.1:5173", cast=Csv()
)

# ---------------------------------------------------------------------------
# Reglas de negocio
# ---------------------------------------------------------------------------
YP = {
    # Destacado pagado: precio en MXN y días que dura
    "BOOST_PRICE": config("BOOST_PRICE", default=29, cast=int),
    "BOOST_DAYS": config("BOOST_DAYS", default=7, cast=int),
    # Intentos fallidos de código de entrega antes de bloquear el pedido
    "MAX_PICKUP_ATTEMPTS": 8,
    # Pago protegido (opcional): tarifa que paga el comprador que lo elige.
    # Interruptor general del Pago protegido. Apagado: todo es contacto directo (sin cobro en la app, sin
    # retenciones de intermediario). Por defecto encendido en desarrollo y apagado en producción.
    "PROTECTED_PAYMENT_ENABLED": config("PROTECTED_PAYMENT_ENABLED", default=DEBUG, cast=bool),
    # Fija. Mercado Pago Link cuesta ~3.49% + $4 + IVA (≈$32 en una pieza de $690);
    # 6% con mínimo $25 cubre la pasarela y deja un margen pequeño también en piezas baratas.
    "PROTECTED_FEE_PERCENT": config("PROTECTED_FEE_PERCENT", default="6"),
    "PROTECTED_FEE_MIN": config("PROTECTED_FEE_MIN", default="25"),
    # Precio de la publicidad por tráfico: visitas por semana al inicio de la ciudad (promedio 28 días)
    # desde las que aplica el precio de crecimiento y el normal; días de aviso antes de subir.
    "AD_TRAFFIC_GROWTH": config("AD_TRAFFIC_GROWTH", default=1500, cast=int),
    "AD_TRAFFIC_NORMAL": config("AD_TRAFFIC_NORMAL", default=6000, cast=int),
    "AD_TIER_NOTICE_DAYS": config("AD_TIER_NOTICE_DAYS", default=7, cast=int),
    # «Busco esta pieza»: respuestas al mes con el plan Gratis (Pro y Yonke sin límite)
    "WANTED_FREE_RESPONSES": config("WANTED_FREE_RESPONSES", default=15, cast=int),
    # Carga masiva: filas máximas por archivo
    "IMPORT_MAX_ROWS": 500,
    "MAX_IMAGES_PER_PART": 8,
    "MAX_IMAGE_MB": 5,
    # Minutos que una orden sin pagar se mantiene antes de cancelarse (expire_pending_orders)
    "PENDING_ORDER_TTL_MINUTES": config("PENDING_ORDER_TTL_MINUTES", default=60, cast=int),
}
PAYMENT_GATEWAY = config("PAYMENT_GATEWAY", default="mock")

# Facturación de los pagos a YonkeParts (apps/billing/invoicing.py).
# "mock" = facturas de prueba sin validez; "facturapi" = timbrado real con FACTURAPI_KEY.
INVOICING = {
    "PROVIDER": config("INVOICING_PROVIDER", default="mock"),
    "FACTURAPI_KEY": config("FACTURAPI_KEY", default=""),
    # Forma de pago del SAT: 04 tarjeta de crédito, 28 tarjeta de débito, 03 transferencia
    "PAYMENT_FORM": config("INVOICING_PAYMENT_FORM", default="04"),
    # Claves de producto/servicio del SAT por tipo de cargo (confírmalas con tu contador)
    "PRODUCT_KEYS": {
        "suscripcion": config("SAT_KEY_PLAN", default="81112100"),  # Servicios de internet
        "destacado": config("SAT_KEY_BOOST", default="82101800"),  # Servicios de publicidad
        "anuncio": config("SAT_KEY_AD", default="82101800"),
        "default": "81112100",
    },
}

# ---------------------------------------------------------------------------
# Correo. En desarrollo los correos se imprimen en la terminal de Django.
# En producción: EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend + datos SMTP
# (Brevo, SendGrid, Amazon SES, Mailgun o Gmail con contraseña de aplicación).
# ---------------------------------------------------------------------------
EMAIL_BACKEND = config("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = config("EMAIL_HOST", default="")
EMAIL_PORT = config("EMAIL_PORT", default=587, cast=int)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = config("EMAIL_USE_TLS", default=True, cast=bool)
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="YonkeParts <no-responder@yonkeparts.mx>")

# ---------------------------------------------------------------------------
# Datos del responsable (aparecen en Términos y Aviso de Privacidad)
# ¡Llénalos con los datos reales antes de publicar el sitio!
# ---------------------------------------------------------------------------
LEGAL = {
    "NAME": config("LEGAL_NAME", default="YonkeParts"),
    "ADDRESS": config("LEGAL_ADDRESS", default="Ciudad Juárez, Chihuahua, México"),
    "PRIVACY_EMAIL": config("LEGAL_PRIVACY_EMAIL", default="privacidad@yonkeparts.mx"),
    "SUPPORT_EMAIL": config("LEGAL_SUPPORT_EMAIL", default="soporte@yonkeparts.mx"),
    "PHONE": config("LEGAL_PHONE", default="656 000 0000"),
    "JURISDICTION": config("LEGAL_JURISDICTION", default="Ciudad Juárez, Chihuahua"),
}

# ---------------------------------------------------------------------------
# Seguridad en producción
# ---------------------------------------------------------------------------
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = config("SECURE_SSL_REDIRECT", default=True, cast=bool)
    SESSION_COOKIE_SECURE = config("SECURE_COOKIES", default=True, cast=bool)
    CSRF_COOKIE_SECURE = config("SECURE_COOKIES", default=True, cast=bool)
    SECURE_HSTS_SECONDS = config("SECURE_HSTS_SECONDS", default=31536000, cast=int)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    # Registro en la lista «preload» de los navegadores: actívalo cuando el dominio tenga HTTPS estable (es difícil de deshacer)
    SECURE_HSTS_PRELOAD = config("SECURE_HSTS_PRELOAD", default=False, cast=bool)
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
    X_FRAME_OPTIONS = "DENY"

# Aviso de errores (opcional): crea un proyecto gratis en sentry.io y pon su DSN en SENTRY_DSN
SENTRY_DSN = config("SENTRY_DSN", default="")
if SENTRY_DSN:
    import sentry_sdk

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=config("SENTRY_ENVIRONMENT", default="produccion"),
        traces_sample_rate=config("SENTRY_TRACES", default=0.05, cast=float),
        send_default_pii=False,  # No mandar IPs, correos ni cookies
    )

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": config("LOG_LEVEL", default="INFO")},
}
