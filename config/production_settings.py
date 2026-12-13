"""HTTPS-only staging/production settings. Never run these on HTTP localhost."""
import os
from django.core.exceptions import ImproperlyConfigured
from .payment_settings import *


def env_list(name):
    return [value.strip() for value in os.getenv(name, '').split(',') if value.strip()]


DEBUG = False
ALLOWED_HOSTS = env_list('EGARAGE_ALLOWED_HOSTS')
CSRF_TRUSTED_ORIGINS = env_list('EGARAGE_CSRF_TRUSTED_ORIGINS')
if not ALLOWED_HOSTS or any('*' in host or '://' in host or host.startswith('.') for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured('Set exact EGARAGE_ALLOWED_HOSTS for HTTPS deployment.')
if any(not origin.startswith('https://') or '*' in origin for origin in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured('Use exact HTTPS CSRF trusted origins.')
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith('django-insecure-'):
    raise ImproperlyConfigured('Configure a strong, private SECRET_KEY before deployment.')

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 3600  # Increase after verifying HTTPS for the deployment.
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
# Only enable when a trusted reverse proxy strips all incoming forwarded-proto
# headers and supplies its own. The application must not be publicly reachable directly.
SECURE_PROXY_SSL_HEADER = (('HTTP_X_FORWARDED_PROTO', 'https')
                           if os.getenv('EGARAGE_TRUST_PROXY') == '1' else None)
USE_X_FORWARDED_HOST = False
STATIC_ROOT = BASE_DIR / 'staticfiles'
# Keep the app test-only. Do not silently switch payment keys to Live Mode.
if not RAZORPAY_KEY_ID.startswith('rzp_test_') or not RAZORPAY_KEY_SECRET or not RAZORPAY_WEBHOOK_SECRET:
    raise ImproperlyConfigured('Configure Razorpay test credentials and webhook secret.')
