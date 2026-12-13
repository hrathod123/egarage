import hashlib
import json
from django.conf import settings
from django.db import transaction
from . import gateway
from .gateway import PaymentError
from .models import CheckoutOrder, WebhookReceipt
from .operations import process_gateway_payment


SUPPORTED_EVENTS = {'payment.captured', 'payment.failed', 'payment.authorized', 'order.paid'}


def verify_webhook(raw, signature, event_id):
    secret = getattr(settings, 'RAZORPAY_WEBHOOK_SECRET', '')
    if not secret:
        raise gateway.GatewayError('Webhook secret not configured.')
    if not gateway.check_signature(secret, raw, signature):
        raise PaymentError('Invalid webhook signature.')
    if not event_id or len(event_id) > 200:
        raise PaymentError('Missing or invalid event ID.')
    try:
        body = json.loads(raw)
        event = body['event']
        if not isinstance(event, str) or len(event) > 100:
            raise ValueError
    except (ValueError, KeyError, TypeError) as exc:
        raise PaymentError('Invalid webhook JSON.') from exc
    digest = hashlib.sha256(raw).hexdigest()
    existing = WebhookReceipt.objects.filter(event_id=event_id).first()
    if existing:
        if existing.body_hash != digest:
            raise PaymentError('Event ID reused with different payload.')
        return
    intent = data = None
    if event in SUPPORTED_EVENTS:
        try:
            entity = body['payload']['payment']['entity']
            payment_id, order_id = entity['id'], entity['order_id']
        except (TypeError, KeyError) as exc:
            raise PaymentError('Missing payment entity.') from exc
        if not gateway.valid_id(payment_id, 'pay') or not gateway.valid_id(order_id, 'order'):
            raise PaymentError('Invalid webhook payment or order ID.')
        intent = CheckoutOrder.objects.filter(gateway_order_id=order_id).first()
        if intent:
            # The webhook is a snapshot; independently fetch current payment state.
            data = gateway.fetch_payment(payment_id)
            if data.get('id') != payment_id or data.get('order_id') != order_id:
                raise PaymentError('Webhook payment mismatch.')
    # A receipt and settlement commit together. No receipt is saved on failure.
    with transaction.atomic():
        receipt, created = WebhookReceipt.objects.get_or_create(
            event_id=event_id, defaults={'body_hash': digest, 'event_type': event})
        if receipt.body_hash != digest:
            raise PaymentError('Event ID reused with different payload.')
        if created and intent:
            process_gateway_payment(intent.booking_id, data)
