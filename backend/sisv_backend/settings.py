import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

_SECRET_DEV = "django-insecure-sisv-dev-no-usar-en-produccion"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", _SECRET_DEV)
# DEBUG fail-closed: sin DJANGO_DEBUG explícito arranca en modo seguro.
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
if DEBUG:
    ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "*").split(",")
else:
    ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
# Producción: exigir DJANGO_SECRET_KEY real.
if not DEBUG and SECRET_KEY == _SECRET_DEV:
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured(
        "Defina DJANGO_SECRET_KEY en producción (no se permite el valor de desarrollo)."
    )
# Las cookies solo viajan por HTTPS fuera de depuración (en desarrollo local van por HTTP).
# En un despliegue en red local por HTTP (p. ej. el contenedor Docker del §47) hay que poner
# DJANGO_COOKIE_SECURE=0, o el navegador no enviará la cookie de sesión y el login fallará.
_cookie_segura = os.environ.get("DJANGO_COOKIE_SECURE")
if _cookie_segura is None:
    SESSION_COOKIE_SECURE = not DEBUG
    CSRF_COOKIE_SECURE = not DEBUG
else:
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = _cookie_segura == "1"



def _ip_local():
    """IP principal del equipo en la red local (para CSRF/CORS al acceder desde el celular)."""
    try:
        import socket

        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except Exception:
        return None


_ip_local = _ip_local()

_origenes_confiables = set(
    os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8000,http://localhost:8000",
    ).split(",")
)
if _ip_local:
    for _puerto in ("5173", "8000"):
        _origenes_confiables.add(f"http://{_ip_local}:{_puerto}")
CSRF_TRUSTED_ORIGINS = sorted(_origenes_confiables)

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_DOMAIN = None

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "catalogos",
    "registros",
    "seguridad",
    "territorio",
    "vigilancia",
    "conciliacion",
    "despacho",
    "registradores",
    "codificacion_oms",
    "legacy",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "sisv_backend.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # 404.html/500.html en español (las de Django vienen en inglés).
        "DIRS": [BASE_DIR / "templates"],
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

WSGI_APPLICATION = "sisv_backend.wsgi.application"

DB_ENGINE = os.environ.get("DJANGO_DB_ENGINE", "postgres")
if DB_ENGINE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", "sis_salud_db"),
            "USER": os.environ.get("DB_USER", "sis_user"),
            "PASSWORD": os.environ.get("DB_PASSWORD", "sis_password"),
            "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
            "PORT": os.environ.get("DB_PORT", "5436"),
            "CONN_MAX_AGE": 60,
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-ve"
TIME_ZONE = "America/Caracas"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Frontend compilado (`npm run build`). En desarrollo se sirve con Vite y esta carpeta no
# existe; en el contenedor Docker (o tras un build local) Django sirve el index.html y los
# assets con WhiteNoise, así el frontend y el API comparten origen y no hay CORS.
FRONTEND_DIST = Path(os.environ.get("SISV_FRONTEND_DIST", BASE_DIR / "frontend_dist"))
if FRONTEND_DIST.is_dir():
    WHITENOISE_ROOT = FRONTEND_DIST
    WHITENOISE_INDEX_FILE = True

# WhiteNoise solo hace falta cuando hay frontend compilado o estáticos recolectados (el
# contenedor). En desarrollo los sirve `runserver`; sin esta condición, WhiteNoise avisa de
# que STATIC_ROOT no existe porque nunca se corrió collectstatic.
if (BASE_DIR / "staticfiles").is_dir() or FRONTEND_DIST.is_dir():
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}

CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
if _ip_local:
    CORS_ALLOWED_ORIGINS += [f"http://{_ip_local}:5173", f"http://{_ip_local}:8000"]
CORS_ALLOW_ALL_ORIGINS = False

FECHA_CORTE_CIE11 = date.fromisoformat(os.environ.get("FECHA_CORTE_CIE11", "2022-01-01"))

# Contenedor local whoicd/icd-api (red interna sisv_net, alias icd-api, puerto 80).
ICD_API_URL = os.environ.get("ICD_API_URL", "http://icd-api:80").rstrip("/")
ICD_API_RELEASE = os.environ.get("ICD_API_RELEASE", "2024-01")
ICD_API_LINEARIZATION = os.environ.get("ICD_API_LINEARIZATION", "mms")
ICD_API_LANGUAGE = os.environ.get("ICD_API_LANGUAGE", "es")
ICD_API_TIMEOUT = float(os.environ.get("ICD_API_TIMEOUT", "15"))
ICD_API_REINTENTOS = int(os.environ.get("ICD_API_REINTENTOS", "2"))