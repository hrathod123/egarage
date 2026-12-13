"""HTTPS-only deployment on the supplied Caddy/Daphne Compose stack."""
import os
import re
from django.core.exceptions import ImproperlyConfigured
from .payment_settings import *


def required(name):
    value = os.environ.get(name, '').strip()
    if not value:
        raise ImproperlyConfigured(f'Missing production environment variable: {name}')
    return value


DEBUG = False
SECRET_KEY = required('SECRET_KEY')
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith('django-insecure-'):
    raise ImproperlyConfigured('Use a newly generated private SECRET_KEY.')
DOMAIN = required('EGARAGE_DOMAIN').lower()
if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,63}', DOMAIN) or '..' in DOMAIN:
    raise ImproperlyConfigured('EGARAGE_DOMAIN must be a public DNS hostname, without a scheme or port.')
ALLOWED_HOSTS = [DOMAIN]
CSRF_TRUSTED_ORIGINS = [f'https://{DOMAIN}']
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': required('DB_NAME'), 'USER': required('DB_USER'),
        'PASSWORD': required('DB_PASSWORD'), 'HOST': required('DB_HOST'),
        'PORT': os.getenv('DB_PORT', '5432'),
        'CONN_MAX_AGE': 0,  # ASGI: do not keep persistent Django DB connections.
        'OPTIONS': {'connect_timeout': 5},
    }
}
CHANNEL_LAYERS = {'default': {'BACKEND': 'channels_redis.core.RedisChannelLayer',
                              'CONFIG': {'hosts': [required('REDIS_URL')]}}}
SECURE_SSL_REDIRECT = True
# Caddy alone can reach Daphne via the proxy network; it overwrites this header.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = False
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_AGE = 8 * 60 * 60
SECURE_HSTS_SECONDS = 3600  # Increase after real HTTPS validation.
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin-allow-popups'
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'
FILE_UPLOAD_PERMISSIONS = 0o644
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o755
RAZORPAY_KEY_ID = required('RAZORPAY_KEY_ID')
RAZORPAY_KEY_SECRET = required('RAZORPAY_KEY_SECRET')
RAZORPAY_WEBHOOK_SECRET = required('RAZORPAY_WEBHOOK_SECRET')
if not RAZORPAY_KEY_ID.startswith('rzp_test_'):
    raise ImproperlyConfigured('This deployment is intentionally Razorpay Test Mode only.')
# Do not log request bodies, credentials, or payment payloads.
LOGGING = {
    'version': 1, 'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': 'WARNING'},
    'loggers': {'django.security': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False}},
}
