from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent

env = environ.Env()
environ.Env.read_env(REPO_ROOT / ".env")

DEBUG = env.bool("DEBUG", default=False)
# The fallback only works with DEBUG on, so a deployment without a real key fails to start.
SECRET_KEY = env.str("SECRET_KEY", default="insecure-dev-key" if DEBUG else None)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "rest_framework",
    "drf_spectacular",
    "directory",
    "discovery",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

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

DATABASES = {
    "default": env.db(
        "DATABASE_URL", default="postgis://search:search@localhost:5433/search"
    )
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

GDAL_LIBRARY_PATH = env.str("GDAL_LIBRARY_PATH", default="") or None
GEOS_LIBRARY_PATH = env.str("GEOS_LIBRARY_PATH", default="") or None

LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = REPO_ROOT / "staticfiles"

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "directory.pagination.CappedLimitOffsetPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
}

SPECTACULAR_SETTINGS = {
    "TITLE": "thebest.ink-search API",
    "DESCRIPTION": (
        "Public read-only API over the businesses and professionals that the "
        "discovery pipeline found."
    ),
    "VERSION": "0.1.0",
}

# Celery
CELERY_BROKER_URL = env.str("CELERY_BROKER_URL", default="redis://localhost:6379/0")
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=True)
CELERY_TASK_EAGER_PROPAGATES = True

# Discovery pipeline
MAPS_PROVIDER = env.str("MAPS_PROVIDER", default="demo")
GOOGLE_MAPS_KEY = env.str("GOOGLE_MAPS_KEY", default="")
SCRAPING_PROVIDER = env.str("SCRAPING_PROVIDER", default="demo")
ZYTE_API_KEY = env.str("ZYTE_API_KEY", default="")
SCRAPER_USER_AGENT = env.str(
    "SCRAPER_USER_AGENT", default="thebest.ink-search/0.1 (open source demo)"
)
RESPECT_ROBOTS_TXT = env.bool("RESPECT_ROBOTS_TXT", default=True)
EXTRACTION_MODEL = env.str("EXTRACTION_MODEL", default="openai:gpt-5.1")

# Search, in kilometres
DEFAULT_RADIUS = env.float("DEFAULT_RADIUS", default=30)
MIN_RADIUS = 1
MAX_RADIUS = 300

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
