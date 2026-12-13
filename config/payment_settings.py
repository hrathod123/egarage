import os
from .realtime_settings import *

INSTALLED_APPS = [*INSTALLED_APPS, 'checkout.apps.CheckoutConfig', 'supportdesk.apps.SupportdeskConfig', 'adminanalytics.apps.AdminanalyticsConfig']
RAZORPAY_KEY_ID = os.environ.get('RAZORPAY_KEY_ID', '').strip()
RAZORPAY_KEY_SECRET = os.environ.get('RAZORPAY_KEY_SECRET', '').strip()
RAZORPAY_WEBHOOK_SECRET = os.environ.get('RAZORPAY_WEBHOOK_SECRET', '').strip()
