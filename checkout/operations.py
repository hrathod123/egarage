"""All settlement writes share a booking lock and are atomic."""
from decimal import Decimal
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from bookings.models import Booking
from payments.models import Payment
from invoices.models import Invoice
from notifications.models import Notification
from .models import CheckoutOrder, GatewayAttempt
from . import gateway
from .gateway import PaymentError


def amount_in_paise(booking):
    amount = Decimal(booking.booked_price) * 100
    if amount <= 0 or amount != amount.to_integral_value():
        raise PaymentError('Invalid booked price.')
    return int(amount)


def successful_payment(booking_id):
    return Payment.objects.filter(booking_id=booking_id, status=Payment.Status.SUCCESS).first()


def require_completed(booking):
    if booking.status != Booking.Status.COMPLETED:
        raise PaymentError('Payment is available only after service completion.')


def validate_order(intent, data):
    if (not gateway.valid_id(data.get('id'), 'order')
            or data.get('receipt') != intent.receipt
            or data.get('amount') != intent.amount_paise
            or data.get('currency') != 'INR'
            or data.get('partial_payment', False)):
        raise PaymentError('Gateway order does not match the local booking.')
    if intent.gateway_order_id and data['id'] != intent.gateway_order_id:
        raise PaymentError('Gateway order ID mismatch.')


@transaction.atomic
def reserve_order(booking_id, customer_id):
    booking = Booking.objects.select_for_update().get(pk=booking_id, customer_id=customer_id)
    require_completed(booking)
    if successful_payment(booking.pk):
        return None, False
    intent = CheckoutOrder.objects.filter(booking=booking).first()
    if intent:
        if intent.amount_paise != amount_in_paise(booking):
            raise PaymentError('Booked price changed; contact administrator.')
        if not intent.gateway_order_id:
            raise PaymentError('An order is being created or needs reconciliation. Do not pay again; contact administrator if it persists.')
        return intent, False
    # Do not create a second gateway order for older, unmanaged payment rows.
    if Payment.objects.filter(booking=booking, razorpay_order_id__isnull=False).exclude(razorpay_order_id='').exists():
        raise PaymentError('An earlier payment order exists. Ask the administrator to reconcile it.')
    intent = CheckoutOrder.objects.create(booking=booking, amount_paise=amount_in_paise(booking))
    return intent, True


@transaction.atomic
def attach_order(booking_id, data):
    booking = Booking.objects.select_for_update().get(pk=booking_id)
    require_completed(booking)
    intent = CheckoutOrder.objects.select_for_update().get(booking=booking)
    validate_order(intent, data)
    if intent.amount_paise != amount_in_paise(booking):
        raise PaymentError('Booked price mismatch.')
    if not intent.gateway_order_id:
        intent.gateway_order_id = data['id']
        intent.save(update_fields=['gateway_order_id', 'updated_at'])
    return intent


def get_or_create_order(booking_id, customer_id):
    gateway.test_credentials()
    intent, created = reserve_order(booking_id, customer_id)
    if intent is None or not created:
        return intent
    # Persist receipt before external call. A timeout leaves a durable reservation.
    # Never blindly recreate an order after an ambiguous outcome.
    data = gateway.create_order(intent.receipt, intent.amount_paise)
    return attach_order(booking_id, data)


def validate_payment(intent, data):
    if (not gateway.valid_id(data.get('id'), 'pay')
            or not intent.gateway_order_id
            or data.get('order_id') != intent.gateway_order_id
            or data.get('amount') != intent.amount_paise
            or data.get('currency') != 'INR'):
        raise PaymentError('Payment does not match this booking order, amount or currency.')


def payment_method(data):
    method = data.get('method')
    if method in ('upi', 'wallet'):
        return method
    if method == 'card':
        card = data.get('card') or {}
        if isinstance(card, dict) and card.get('type') in ('credit', 'debit'):
            return card['type'] + '_card'
    # Never mislabel an unknown card type or an unsupported captured instrument.
    raise PaymentError('Payment method needs administrator reconciliation. Do not pay again.')


def save_attempt(intent, data):
    validate_payment(intent, data)
    status = data.get('status')
    if status not in ('created', 'authorized', 'failed', 'captured'):
        raise PaymentError('Unexpected gateway payment status.')
    attempt, created = GatewayAttempt.objects.get_or_create(
        gateway_payment_id=data['id'],
        defaults={'order': intent, 'status': status, 'method': str(data.get('method') or '')[:30]},
    )
    if attempt.order_id != intent.pk:
        raise PaymentError('Gateway payment belongs to another order.')
    if not created and attempt.status != 'captured':
        attempt.status = status
        attempt.method = str(data.get('method') or '')[:30]
        attempt.save(update_fields=['status', 'method', 'updated_at'])


@transaction.atomic
def record_pending_attempt(booking_id, data):
    booking = Booking.objects.select_for_update().get(pk=booking_id)
    intent = CheckoutOrder.objects.select_for_update().get(booking=booking)
    save_attempt(intent, data)


@transaction.atomic
def settle_payment(booking_id, data):
    booking = Booking.objects.select_for_update().get(pk=booking_id)
    intent = CheckoutOrder.objects.select_for_update().get(booking=booking)
    require_completed(booking)
    validate_payment(intent, data)
    if (data.get('status') != 'captured' or data.get('captured') is not True
            or data.get('amount_refunded') != 0 or data.get('refund_status') not in (None, '')):
        raise PaymentError('Payment is not confirmed as fully captured and unrefunded.')
    if intent.amount_paise != amount_in_paise(booking):
        raise PaymentError('Booking amount mismatch.')
    existing = successful_payment(booking.pk)
    if existing:
        if existing.razorpay_payment_id != data['id'] or existing.razorpay_order_id != intent.gateway_order_id:
            raise PaymentError('A different successful payment exists. Do not pay again.')
        if not Invoice.objects.filter(booking=booking).exists():
            raise PaymentError('Existing payment has no invoice; administrator review required.')
        return existing
    method = payment_method(data)
    now = timezone.now()
    # Reuse a matching older pending/failed row if present; otherwise insert.
    payment = Payment.objects.filter(razorpay_order_id=intent.gateway_order_id).first()
    if payment is None:
        payment = Payment(booking=booking)
    elif payment.booking_id != booking.pk or payment.razorpay_payment_id not in (None, '', data['id']):
        raise PaymentError('Existing payment record conflicts with the verified payment.')
    payment.amount = booking.booked_price
    payment.currency = 'INR'
    payment.payment_method = method
    payment.status = Payment.Status.SUCCESS
    payment.razorpay_order_id = intent.gateway_order_id
    payment.razorpay_payment_id = data['id']
    payment.paid_at = now  # local verification time, not exact gateway capture time
    payment.full_clean()
    payment.save()
    if Invoice.objects.filter(booking=booking).exists():
        raise PaymentError('An invoice already exists without a verified payment. Administrator review required.')
    invoice = Invoice(
        booking=booking,
        customer_name=(booking.customer.get_full_name() or booking.customer.username)[:150],
        garage_name=booking.service.garage.name[:150],
        service_name=booking.service_name[:150],
        total_amount=booking.booked_price,
        issued_at=now,
    )
    invoice.full_clean()
    invoice.save()
    save_attempt(intent, data)
    Notification.objects.bulk_create([
        Notification(user_id=uid, booking=booking, notification_type='payment',
                     title='Payment Successful',
                     message=f'Test payment of INR {payment.amount} verified for {booking.service_name}. Invoice is available.')
        for uid in {booking.customer_id, booking.service.garage.provider_id}
    ])
    return payment


def process_gateway_payment(booking_id, data):
    intent = CheckoutOrder.objects.get(booking_id=booking_id)
    validate_payment(intent, data)
    if data.get('status') == 'captured':
        return settle_payment(booking_id, data)
    record_pending_attempt(booking_id, data)
    return None


def verify_checkout(booking_id, fields):
    gateway.test_credentials()
    intent = CheckoutOrder.objects.filter(booking_id=booking_id).first()
    if not intent or not intent.gateway_order_id:
        raise PaymentError('No payment order found.')
    if fields['razorpay_order_id'] != intent.gateway_order_id:
        raise PaymentError('Order mismatch.')
    payment_id = fields['razorpay_payment_id']
    signed = f'{intent.gateway_order_id}|{payment_id}'.encode('utf-8')
    if not gateway.check_signature(settings.RAZORPAY_KEY_SECRET, signed, fields['razorpay_signature']):
        raise PaymentError('Invalid payment signature.')
    data = gateway.fetch_payment(payment_id)
    if data.get('id') != payment_id:
        raise PaymentError('Payment ID mismatch.')
    return process_gateway_payment(booking_id, data)


def reconcile_order(intent):
    """Recover missed checkout callbacks; never create a replacement order."""
    order = gateway.fetch_order(intent.gateway_order_id)
    validate_order(intent, order)
    items = gateway.fetch_order_payments(intent.gateway_order_id)
    captured = [p for p in items if p.get('status') == 'captured']
    if len(captured) > 1:
        raise PaymentError('Multiple captured payments detected. Administrator review required.')
    if captured:
        payment_id = captured[0].get('id')
        data = gateway.fetch_payment(payment_id)
        if data.get('id') != payment_id or data.get('status') != 'captured':
            raise PaymentError('Gateway state changed. Check payment status again.')
        process_gateway_payment(intent.booking_id, data)
        return 'paid'
    # Record authentic attempts for monitoring; authorized funds must not be retried.
    for item in items:
        record_pending_attempt(intent.booking_id, item)
    if (order.get('status') not in ('created', 'attempted')
            or order.get('amount_paid', 0) != 0
            or order.get('amount_due') != intent.amount_paise
            or any(p.get('status') == 'authorized' for p in items)):
        return 'pending'
    return 'unpaid'
