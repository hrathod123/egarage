import os
from .realtime_settings import *

INSTALLED_APPS = [*INSTALLED_APPS, 'checkout.apps.CheckoutConfig', 'supportdesk.apps.SupportdeskConfig', 'adminanalytics.apps.AdminanalyticsConfig']
RAZORPAY_KEY_ID = os.environ.get('RAZORPAY_KEY_ID', '').strip()
RAZORPAY_KEY_SECRET = os.environ.get('RAZORPAY_KEY_SECRET', '').strip()
RAZORPAY_WEBHOOK_SECRET = os.environ.get('RAZORPAY_WEBHOOK_SECRET', '').strip()

# Shared hardening: HTTP localhost remains supported for development.
INSTALLED_APPS = [*INSTALLED_APPS, 'qualitygate.apps.QualityGateConfig']
MIDDLEWARE = [*MIDDLEWARE, 'qualitygate.middleware.PrivateResponseMiddleware']
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_SAVE_EVERY_REQUEST = False
# Checkout and existing AJAX code may read the CSRF cookie.
CSRF_COOKIE_HTTPONLY = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin-allow-popups'
X_FRAME_OPTIONS = 'DENY'
CSRF_FAILURE_VIEW = 'qualitygate.errors.csrf_failure'
