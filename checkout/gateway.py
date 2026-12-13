"""Razorpay REST API. No payment credentials are collected by eGarage."""
import hashlib
import hmac
import re
import requests
from django.conf import settings


class PaymentError(Exception):
    """Safe, user-facing validation or payment conflict."""


class GatewayError(PaymentError):
    """Gateway failure. May represent an unknown remote outcome."""


ID_PATTERN = re.compile(r'(?:order|pay)_[A-Za-z0-9]{1,90}\Z')
SIGNATURE_PATTERN = re.compile(r'[0-9a-fA-F]{64}\Z')


def valid_id(value, prefix):
    return isinstance(value, str) and value.startswith(prefix + '_') and bool(ID_PATTERN.fullmatch(value))


def check_signature(secret, data, supplied):
    if not secret or not isinstance(supplied, str) or not SIGNATURE_PATTERN.fullmatch(supplied):
        return False
    digest = hmac.new(secret.encode('utf-8'), data, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, supplied.lower())


def test_credentials():
    key = getattr(settings, 'RAZORPAY_KEY_ID', '')
    secret = getattr(settings, 'RAZORPAY_KEY_SECRET', '')
    if not key.startswith('rzp_test_') or not secret:
        raise GatewayError('Configure Razorpay TEST keys before taking payments.')
    return key, secret


def api(method, path, **kwargs):
    key, secret = test_credentials()
    try:
        response = requests.request(method, 'https://api.razorpay.com/v1/' + path,
                                    auth=(key, secret), timeout=(5, 15),
                                    allow_redirects=False, **kwargs)
        if response.status_code < 200 or response.status_code >= 300:
            raise GatewayError('Gateway request was not accepted. Check Razorpay Test Dashboard.')
        result = response.json()
        if not isinstance(result, dict):
            raise ValueError('Unexpected response')
        return result
    except (requests.RequestException, ValueError) as exc:
        raise GatewayError('Gateway unavailable or outcome unknown. Check payment status before retrying.') from exc


def create_order(receipt, amount):
    return api('POST', 'orders', json={'amount': amount, 'currency': 'INR',
                                       'receipt': receipt, 'partial_payment': False})


def fetch_order(order_id):
    if not valid_id(order_id, 'order'):
        raise PaymentError('Invalid order ID.')
    return api('GET', f'orders/{order_id}')


def fetch_payment(payment_id):
    if not valid_id(payment_id, 'pay'):
        raise PaymentError('Invalid payment ID.')
    return api('GET', f'payments/{payment_id}', params={'expand[]': 'card'})


def fetch_order_payments(order_id):
    if not valid_id(order_id, 'order'):
        raise PaymentError('Invalid order ID.')
    result = api('GET', f'orders/{order_id}/payments')
    items = result.get('items')
    if not isinstance(items, list) or any(not isinstance(x, dict) for x in items):
        raise GatewayError('Unexpected payment list from gateway.')
    return items
