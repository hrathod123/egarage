import logging
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, get_object_or_404
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_safe, require_POST
from accounts.models import User
from bookings.models import Booking
from bookings.selectors import booking_records, user_booking_records
from payments.models import Payment
from invoices.models import Invoice
from .models import CheckoutOrder, GatewayAttempt
from .forms import PaymentVerificationForm
from .gateway import PaymentError, GatewayError, test_credentials
from .operations import (successful_payment, get_or_create_order, verify_checkout, reconcile_order)
from .pdf import build_invoice_pdf
from .webhooks import verify_webhook

logger = logging.getLogger(__name__)


def own_completed_booking(request, pk):
    if request.user.role != User.Role.CUSTOMER or not request.user.is_active:
        raise PermissionDenied
    return get_object_or_404(booking_records(), pk=pk, customer=request.user, status=Booking.Status.COMPLETED)


def paid_json(booking):
    return JsonResponse({'status': 'paid', 'url': reverse('payments:checkout', args=[booking.pk])})


def action_error(exc):
    if isinstance(exc, GatewayError):
        return JsonResponse({'error': str(exc)}, status=503)
    if isinstance(exc, PaymentError):
        return JsonResponse({'error': str(exc)}, status=409)
    logger.exception('Payment data validation or database write failed.')
    return JsonResponse({'error': 'Payment requires reconciliation. Do not pay again before checking status.'}, status=409)


@login_required
@never_cache
@require_safe
def checkout_page(request, pk):
    booking = own_completed_booking(request, pk)
    payment = successful_payment(booking.pk)
    invoice = Invoice.objects.filter(booking=booking).first() if payment else None
    return render(request, 'checkout/checkout.html', {'booking': booking, 'payment': payment, 'invoice': invoice})


@transaction.non_atomic_requests
@login_required
@never_cache
@require_POST
def start(request, pk):
    booking = own_completed_booking(request, pk)
    if successful_payment(booking.pk):
        return paid_json(booking)
    try:
        intent = get_or_create_order(booking.pk, request.user.pk)
        if intent is None:
            return paid_json(booking)
        status = reconcile_order(intent)
        if status == 'paid' or successful_payment(booking.pk):
            return paid_json(booking)
        if status != 'unpaid':
            return JsonResponse({'status': 'pending', 'message': 'Awaiting gateway confirmation. Check status; do not pay again.'})
        key, _ = test_credentials()
        return JsonResponse({'status': 'unpaid', 'key': key, 'order_id': intent.gateway_order_id,
                             'amount': intent.amount_paise, 'currency': 'INR', 'description': booking.service_name})
    except (PaymentError, ValidationError, IntegrityError) as exc:
        return action_error(exc)


@login_required
@never_cache
@require_POST
def verify(request, pk):
    booking = own_completed_booking(request, pk)
    form = PaymentVerificationForm(request.POST)
    if not form.is_valid():
        return JsonResponse({'error': 'Invalid payment verification fields.'}, status=400)
    try:
        payment = verify_checkout(booking.pk, form.cleaned_data)
        if payment:
            return paid_json(booking)
        return JsonResponse({'status': 'pending', 'message': 'Payment not yet captured. Check status before trying again.'})
    except (PaymentError, ValidationError, IntegrityError) as exc:
        return action_error(exc)


@login_required
@never_cache
@require_POST
def refresh(request, pk):
    booking = own_completed_booking(request, pk)
    if successful_payment(booking.pk):
        return paid_json(booking)
    intent = CheckoutOrder.objects.filter(booking=booking).first()
    if not intent:
        return JsonResponse({'status': 'unpaid', 'message': 'No checkout order yet.'})
    if not intent.gateway_order_id:
        return JsonResponse({'status': 'pending', 'message': 'Order creation needs confirmation. Contact administrator if this persists.'})
    try:
        status = reconcile_order(intent)
        if status == 'paid' or successful_payment(booking.pk):
            return paid_json(booking)
        message = ('No captured payment found. You may retry using the same order.' if status == 'unpaid'
                   else 'Payment is awaiting confirmation. Do not pay again yet.')
        return JsonResponse({'status': status, 'message': message})
    except (PaymentError, ValidationError, IntegrityError) as exc:
        return action_error(exc)


@csrf_exempt  # Only this server-to-server route; HMAC replaces browser CSRF.
@never_cache
@require_POST
def webhook(request):
    if len(request.body) > 256_000:
        return HttpResponse(status=413)
    try:
        verify_webhook(request.body, request.headers.get('X-Razorpay-Signature', ''),
                       request.headers.get('X-Razorpay-Event-Id', ''))
    except GatewayError:
        logger.warning('Razorpay webhook gateway verification unavailable.')
        return HttpResponse(status=503)
    except PaymentError:
        logger.warning('Razorpay webhook rejected or requires reconciliation.')
        return HttpResponse(status=400)
    except (ValidationError, IntegrityError):
        logger.exception('Razorpay webhook settlement could not commit.')
        return HttpResponse(status=503)
    return HttpResponse(status=200)


@login_required
@never_cache
@require_safe
def history(request):
    user = request.user
    if not user.is_active or user.role not in (User.Role.CUSTOMER, User.Role.SERVICE_PROVIDER, User.Role.ADMIN):
        raise PermissionDenied
    if user.role == User.Role.ADMIN and not (user.is_staff and user.has_perm('payments.view_payment') and user.has_perm('bookings.view_booking')):
        raise PermissionDenied
    records = user_booking_records(user).filter(status=Booking.Status.COMPLETED)
    page = Paginator(records, 20).get_page(request.GET.get('page'))
    bookings = list(page.object_list)
    ids = [b.pk for b in bookings]
    payments = {p.booking_id: p for p in Payment.objects.filter(booking_id__in=ids, status=Payment.Status.SUCCESS)}
    invoices = set(Invoice.objects.filter(booking_id__in=ids).values_list('booking_id', flat=True))
    orders = {o.booking_id: o for o in CheckoutOrder.objects.filter(booking_id__in=ids).prefetch_related('attempts')}
    rows = []
    for booking in bookings:
        order = orders.get(booking.pk)
        payment = payments.get(booking.pk)
        attempts = sorted(order.attempts.all(), key=lambda a: a.updated_at, reverse=True) if order else []
        rows.append({'booking': booking, 'payment': payment, 'order': order,
                     'attempts': attempts[:5], 'has_invoice': booking.pk in invoices and payment is not None})
    return render(request, 'checkout/history.html', {'rows': rows, 'page_obj': page})


@login_required
@never_cache
@require_safe
def invoice_download(request, pk):
    booking = own_completed_booking(request, pk)
    payment = get_object_or_404(Payment, booking=booking, status=Payment.Status.SUCCESS)
    invoice = get_object_or_404(Invoice.objects.select_related('booking'), booking=booking)
    response = HttpResponse(build_invoice_pdf(invoice, payment), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="eGarage-test-invoice-{invoice.invoice_number}.pdf"'
    response['X-Content-Type-Options'] = 'nosniff'
    return response
