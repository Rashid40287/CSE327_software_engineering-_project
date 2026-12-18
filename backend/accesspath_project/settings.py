"""
Django settings for AccessPath.

Database: PostgreSQL (as in the proposal) when DB_ENGINE=postgres,
otherwise SQLite so the project runs out of the box for development.
"""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
# Needed when the app is opened through a proxy (Google Colab, GitHub Codespaces),
# e.g. DJANGO_CSRF_TRUSTED_ORIGINS="https://*.googleusercontent.com,https://*.app.github.dev"
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    # AccessPath apps
    "campus",     # campus map: buildings, layers, nodes, paths, lifts, obstacles
    "accounts",   # users' personal data: mobility profile, favourites, reports
    "routing",    # routing engine (pure Python, no models)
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

ROOT_URLCONF = "accesspath_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "accesspath_project.wsgi.application"

if os.environ.get("DB_ENGINE", "sqlite") == "postgres":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", "accesspath"),
            "USER": os.environ.get("DB_USER", "accesspath"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

# the in-app 3D campus page is shown in a same-site frame
X_FRAME_OPTIONS = "SAMEORIGIN"

STATIC_URL = "static/"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",   # React app
        "rest_framework.authentication.SessionAuthentication",  # browsable API
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    # brute-force protection on sign-in and password reset
    "DEFAULT_THROTTLE_RATES": {"auth": "10000/min" if "test" in sys.argv else os.environ.get("AUTH_THROTTLE", "10/min")},
}

# Accounts: only NSU email addresses can register
NSU_EMAIL_DOMAIN = "northsouth.edu"
# Password-reset emails print in the terminal during development (no mail server needed)
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = "AccessPath <no-reply@accesspath.local>"
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://127.0.0.1:8000")
PASSWORD_RESET_TIMEOUT = 60 * 60  # reset links work for one hour
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024

# HTTPS in production (security NFR); off in local development.
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000

LOGGING = {
    "version": 1,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"accesspath.routing": {"handlers": ["console"], "level": "WARNING"}},
}

# ---------------------------------------------------------------------------
# Routing defaults, read once by the RoutingConfig singleton
# (routing/config.py). Prototype assumptions, not compliance claims.
# ---------------------------------------------------------------------------
ACCESSPATH_ROUTING = {
    "MAX_RAMP_SLOPE_PERCENT": float(os.environ.get("MAX_RAMP_SLOPE_PERCENT", 8.33)),
    "MIN_CLEAR_WIDTH_MM": int(os.environ.get("MIN_CLEAR_WIDTH_MM", 900)),
}
