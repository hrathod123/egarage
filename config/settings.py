import os
from pathlib import Path
from dotenv import load_dotenv


# Base directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables
load_dotenv(BASE_DIR / ".env")


# Security configuration
SECRET_KEY = os.environ["SECRET_KEY"]

DEBUG = os.getenv("DEBUG", "False").lower() == "true"

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "ALLOWED_HOSTS", "localhost,127.0.0.1"
    ).split(",")
    if host.strip()
]


# Installed applications
INSTALLED_APPS = [
    # Default Django applications
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # eGarage applications
    "core",
    "accounts",
    "vehicles",
    "garages",
    "services",
    "bookings",
    "payments",
    "reviews",
    "notifications",
    "communications",
    "invoices",
    "support",
    "dashboard",
]


# Middleware configuration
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


# Template configuration
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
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


WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


# PostgreSQL database configuration
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["DB_NAME"],
        "USER": os.environ["DB_USER"],
        "PASSWORD": os.environ["DB_PASSWORD"],
        "HOST": os.getenv("DB_HOST", "localhost"),
        "PORT": os.getenv("DB_PORT", "5432"),
    }
}


# Custom user model
AUTH_USER_MODEL = "accounts.User"


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
LANGUAGE_CODE = "en-us"

TIME_ZONE = "Asia/Kolkata"

USE_I18N = True

USE_TZ = True


# Static files: CSS, JavaScript and images
STATIC_URL = "/static/"

STATICFILES_DIRS = [
    BASE_DIR / "static",
]

STATIC_ROOT = BASE_DIR / "staticfiles"


# Media files: uploaded images and documents
MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# Default primary key
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"



# Authentication URLs
LOGIN_URL = "accounts:login"

LOGIN_REDIRECT_URL = "dashboard:home"

LOGOUT_REDIRECT_URL = "accounts:login"


# Session security
SESSION_COOKIE_HTTPONLY = True

SESSION_COOKIE_SAMESITE = "Lax"

CSRF_COOKIE_SAMESITE = "Lax"

SESSION_COOKIE_AGE = 86400


# HTTPS security for production
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    
    
# ==========================================
# VERCEL DEPLOYMENT CONFIGURATION
# ==========================================

import os

if os.getenv("VERCEL") == "1":
    DEBUG = False

    vercel_hosts = [
        "egarage-5rm5-delta.vercel.app",
        os.getenv("VERCEL_URL"),
        os.getenv("VERCEL_BRANCH_URL"),
        os.getenv("VERCEL_PROJECT_PRODUCTION_URL"),
    ]

    ALLOWED_HOSTS = list(dict.fromkeys(
        ALLOWED_HOSTS + [
            host for host in vercel_hosts if host
        ]
    ))

    CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(
        globals().get("CSRF_TRUSTED_ORIGINS", []) + [
            f"https://{host}"
            for host in vercel_hosts if host
        ]
    ))

    SECURE_PROXY_SSL_HEADER = (
        "HTTP_X_FORWARDED_PROTO", "https"
    )
    
    
# ==========================================
# SUPABASE CLOUD MEDIA STORAGE
# ==========================================

USE_SUPABASE_STORAGE = (
    os.getenv("USE_SUPABASE_STORAGE", "0") == "1"
)

if USE_SUPABASE_STORAGE:
    from botocore.config import Config
    from django.conf.global_settings import STORAGES as DEFAULT_STORAGES

    STORAGES = {
        **DEFAULT_STORAGES,
        **globals().get("STORAGES", {}),
    }

    STORAGES["default"] = {
        "BACKEND": "config.cloud_storage.SupabaseMediaStorage",
        "OPTIONS": {
            "access_key": os.environ["SUPABASE_S3_ACCESS_KEY"],
            "secret_key": os.environ["SUPABASE_S3_SECRET_KEY"],
            "bucket_name": os.environ["SUPABASE_S3_BUCKET"],
            "endpoint_url": os.environ["SUPABASE_S3_ENDPOINT"],
            "region_name": os.environ["SUPABASE_S3_REGION"],
            "default_acl": None,
            "file_overwrite": False,
            "querystring_auth": True,
            "client_config": Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
                connect_timeout=15,
                read_timeout=30,
            ),
        },
    }