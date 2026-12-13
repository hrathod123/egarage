import hashlib
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch

from django.db import connection, close_old_connections, connections
from django.test import TestCase, TransactionTestCase, Client, override_settings
from django.urls import reverse
from django.utils import timezone
from accounts.models import User
from garages.models import Garage
from services.models import Service, ServiceCategory
from vehicles.models import Vehicle
from bookings.models import Booking, TimeSlot
from payments.models import Payment
from invoices.models import Invoice
from notifications.models import Notification
from . import gateway
from .models import CheckoutOrder, GatewayAttempt, WebhookReceipt
from .operations import get_or_create_order, settle_payment

KEYS = dict(RAZORPAY_KEY_ID='rzp_test_dummy', RAZORPAY_KEY_SECRET='test-secret-only',
            RAZORPAY_WEBHOOK_SECRET='test-webhook-only')


def fixtures(obj):
    obj.customer = User.objects.create_user(username='pay_customer', role=User.Role.CUSTOMER)
    obj.other = User.objects.create_user(username='pay_other', role=User.Role.CUSTOMER)
    obj.provider = User.objects.create_user(username='pay_provider', role=User.Role.SERVICE_PROVIDER)
    obj.other_provider = User.objects.create_user(username='pay_other_provider', role=User.Role.SERVICE_PROVIDER)
    obj.admin = User.objects.create_superuser(username='pay_admin', password='TestOnly!Payment926')
    garage = Garage.objects.create(provider=obj.provider, name='Payment Demo Garage', phone='9000000001',
                                  address='Test address', city='Ahmedabad', state='Gujarat', pincode='380001',
                                  is_approved=True, is_active=True)
    category = ServiceCategory.objects.create(name='Payment Test Category')
    service = Service.objects.create(garage=garage, category=category, name='Payment Test Bike Service',
                                    description='Test service', vehicle_type='bike', price=Decimal('499.00'),
                                    estimated_duration=60)
    vehicle = Vehicle.objects.create(owner=obj.customer, vehicle_type='bike', brand='Hero',
                                    model_name='Splendor', registration_number='PAYTEST001')
    start = timezone.now() - timedelta(hours=2)
    slot = TimeSlot.objects.create(garage=garage, start_time=start, end_time=start+timedelta(hours=1))
    obj.booking = Booking.objects.create(customer=obj.customer, vehicle=vehicle, service=service, slot=slot,
                                         service_name=service.name, booked_price=service.price,
                                         status=Booking.Status.COMPLETED)


def create_intent(booking):
    return CheckoutOrder.objects.create(booking=booking, amount_paise=49900, gateway_order_id='order_Test123')


def captured(**changes):
    data = dict(id='pay_Test123', order_id='order_Test123', amount=49900, currency='INR',
                method='upi', status='captured', captured=True, amount_refunded=0, refund_status=None)
    data.update(changes)
    return data


def order_data(intent, **changes):
    data = dict(id='order_Test123', receipt=intent.receipt, amount=49900, currency='INR',
                partial_payment=False, status='created', amount_paid=0, amount_due=49900)
    data.update(changes)
    return data


def sign(secret, raw):
    return hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()


@override_settings(**KEYS)
class CheckoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        fixtures(cls)

    def setUp(self):
        self.client.force_login(self.customer)

    def route(self, name):
        return reverse('payments:'+name, args=[self.booking.pk])

    def callback(self, **overrides):
        data = dict(razorpay_order_id='order_Test123', razorpay_payment_id='pay_Test123',
                    razorpay_signature=sign(KEYS['RAZORPAY_KEY_SECRET'], b'order_Test123|pay_Test123'))
        data.update(overrides)
        return self.client.post(self.route('verify'), data)

    def webhook(self, event_id='evt_1', event='payment.captured', signature=None):
        raw = json.dumps({'event':event, 'payload':{'payment':{'entity':{'id':'pay_Test123','order_id':'order_Test123'}}}}).encode()
        return self.client.post(reverse('payments:webhook'), raw, content_type='application/json',
                                HTTP_X_RAZORPAY_EVENT_ID=event_id,
                                HTTP_X_RAZORPAY_SIGNATURE=signature if signature is not None else sign(KEYS['RAZORPAY_WEBHOOK_SECRET'], raw))

    def test_checkout_page_and_authorization(self):
        self.assertEqual(self.client.get(self.route('checkout')).status_code, 200)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.route('checkout')).status_code, 404)
        self.assertEqual(self.client.post(self.route('start')).status_code, 404)
        self.client.force_login(self.provider)
        self.assertEqual(self.client.get(self.route('checkout')).status_code, 403)

    def test_only_completed_booking(self):
        Booking.objects.filter(pk=self.booking.pk).update(status=Booking.Status.IN_PROGRESS)
        self.assertEqual(self.client.post(self.route('start')).status_code, 404)
        self.assertEqual(CheckoutOrder.objects.count(), 0)

    def test_guest_redirected(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.route('checkout')).status_code, 302)

    def test_start_uses_booked_price_and_same_order(self):
        def remote_create(receipt, amount):
            self.assertEqual(amount, 49900)
            return order_data(CheckoutOrder.objects.get(receipt=receipt))
        with patch('checkout.gateway.create_order', side_effect=remote_create) as create, \
             patch('checkout.gateway.fetch_order', side_effect=lambda order: order_data(CheckoutOrder.objects.get(gateway_order_id=order))), \
             patch('checkout.gateway.fetch_order_payments', return_value=[]):
            first = self.client.post(self.route('start'), {'amount': '1'})
            second = self.client.post(self.route('start'))
            self.assertEqual(first.status_code, 200)
            self.assertEqual(first.json()['amount'], 49900)
            self.assertEqual(second.json()['order_id'], first.json()['order_id'])
            self.assertEqual(create.call_count, 1)
            self.assertNotIn('secret', first.json())

    def test_unknown_order_outcome_blocks_duplicate(self):
        with patch('checkout.gateway.create_order', side_effect=gateway.GatewayError('timeout')) as create:
            self.assertEqual(self.client.post(self.route('start')).status_code, 503)
            self.assertEqual(self.client.post(self.route('start')).status_code, 409)
            self.assertEqual(create.call_count, 1)
        self.assertIsNone(CheckoutOrder.objects.get(booking=self.booking).gateway_order_id)

    @override_settings(RAZORPAY_KEY_ID='rzp_live_dummy')
    def test_live_key_rejected(self):
        self.assertEqual(self.client.post(self.route('start')).status_code, 503)
        self.assertFalse(CheckoutOrder.objects.exists())

    def test_valid_callback_creates_payment_invoice_and_notifications_once(self):
        create_intent(self.booking)
        with patch('checkout.gateway.fetch_payment', return_value=captured()):
            self.assertEqual(self.callback().json()['status'], 'paid')
            self.assertEqual(self.callback().json()['status'], 'paid')
        payment = Payment.objects.get(booking=self.booking)
        self.assertEqual(payment.status, Payment.Status.SUCCESS)
        self.assertEqual(payment.amount, Decimal('499.00'))
        self.assertEqual(Invoice.objects.filter(booking=self.booking).count(), 1)
        self.assertEqual(Notification.objects.filter(booking=self.booking, notification_type='payment').count(), 2)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.COMPLETED)
        self.assertEqual(self.client.post(self.route('start')).json()['status'], 'paid')

    def test_invalid_signature_and_order_rejected(self):
        create_intent(self.booking)
        with patch('checkout.gateway.fetch_payment') as fetch:
            self.assertEqual(self.callback(razorpay_signature='0'*64).status_code, 409)
            self.assertEqual(self.callback(razorpay_order_id='order_Other').status_code, 409)
            fetch.assert_not_called()
        self.assertFalse(Payment.objects.exists())

    def test_mismatched_payment_details_rejected(self):
        create_intent(self.booking)
        for changed in [{'amount':1}, {'currency':'USD'}, {'order_id':'order_Other'}, {'id':'pay_Other'},
                        {'captured':False}, {'amount_refunded':100}, {'method':'netbanking'}]:
            with self.subTest(changed=changed), patch('checkout.gateway.fetch_payment', return_value=captured(**changed)):
                self.assertEqual(self.callback().status_code, 409)
                self.assertFalse(Payment.objects.exists())
                self.assertFalse(Invoice.objects.exists())

    def test_authorized_not_paid(self):
        create_intent(self.booking)
        with patch('checkout.gateway.fetch_payment', return_value=captured(status='authorized', captured=False)):
            self.assertEqual(self.callback().json()['status'], 'pending')
        self.assertFalse(Payment.objects.exists())
        self.assertFalse(Invoice.objects.exists())
        self.assertEqual(GatewayAttempt.objects.get().status, 'authorized')

    def test_methods(self):
        from .operations import payment_method
        for entity, expected in [(captured(method='upi'),'upi'), (captured(method='wallet'),'wallet'),
                                 (captured(method='card', card={'type':'credit'}),'credit_card'),
                                 (captured(method='card', card={'type':'debit'}),'debit_card')]:
            self.assertEqual(payment_method(entity), expected)

    def test_webhook_bad_signature(self):
        create_intent(self.booking)
        with patch('checkout.gateway.fetch_payment') as fetch:
            self.assertEqual(self.webhook(signature='0'*64).status_code, 400)
            fetch.assert_not_called()
        self.assertFalse(WebhookReceipt.objects.exists())

    def test_webhook_duplicate_and_callback_idempotency(self):
        create_intent(self.booking)
        with patch('checkout.gateway.fetch_payment', return_value=captured()) as fetch:
            self.assertEqual(self.webhook().status_code, 200)
            self.assertEqual(self.webhook().status_code, 200)
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(self.callback().json()['status'], 'paid')
        self.assertEqual(WebhookReceipt.objects.count(), 1)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(Invoice.objects.count(), 1)
        self.assertEqual(Notification.objects.filter(booking=self.booking, notification_type='payment').count(), 2)

    def test_out_of_order_failed_event_does_not_downgrade(self):
        create_intent(self.booking)
        with patch('checkout.gateway.fetch_payment', return_value=captured()):
            self.assertEqual(self.webhook().status_code, 200)
            self.assertEqual(self.webhook(event_id='evt_2', event='payment.failed').status_code, 200)
        self.assertEqual(Payment.objects.get().status, Payment.Status.SUCCESS)
        self.assertEqual(GatewayAttempt.objects.get().status, 'captured')

    def test_failed_attempt_then_captured(self):
        create_intent(self.booking)
        with patch('checkout.gateway.fetch_payment', return_value=captured(status='failed', captured=False)):
            self.assertEqual(self.webhook(event='payment.failed').status_code, 200)
        self.assertEqual(GatewayAttempt.objects.get().status, 'failed')
        self.assertFalse(Payment.objects.exists())
        with patch('checkout.gateway.fetch_payment', return_value=captured()):
            self.assertEqual(self.webhook(event_id='evt_2').status_code, 200)
        self.assertEqual(GatewayAttempt.objects.get().status, 'captured')
        self.assertEqual(Payment.objects.count(), 1)

    def test_webhook_processing_failure_not_acknowledged(self):
        create_intent(self.booking)
        with patch('checkout.gateway.fetch_payment', return_value=captured(amount=1)):
            self.assertEqual(self.webhook().status_code, 400)
        self.assertFalse(WebhookReceipt.objects.exists())
        self.assertFalse(Payment.objects.exists())

    def test_recovery_after_missed_callback(self):
        intent = create_intent(self.booking)
        with patch('checkout.gateway.fetch_order', return_value=order_data(intent, status='paid', amount_paid=49900, amount_due=0)), \
             patch('checkout.gateway.fetch_order_payments', return_value=[captured()]), \
             patch('checkout.gateway.fetch_payment', return_value=captured()):
            self.assertEqual(self.client.post(self.route('refresh')).json()['status'], 'paid')
        self.assertEqual(Invoice.objects.count(), 1)

    def test_invoice_owner_only_and_valid_pdf(self):
        create_intent(self.booking)
        self.assertEqual(self.client.get(self.route('invoice')).status_code, 404)
        settle_payment(self.booking.pk, captured())
        response = self.client.get(self.route('invoice'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF-'))
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.route('invoice')).status_code, 404)
        self.client.force_login(self.provider)
        self.assertEqual(self.client.get(self.route('invoice')).status_code, 403)

    def test_history_scope(self):
        create_intent(self.booking)
        settle_payment(self.booking.pk, captured())
        for user, count in [(self.customer,1),(self.other,0),(self.provider,1),(self.other_provider,0),(self.admin,1)]:
            self.client.force_login(user)
            response = self.client.get(reverse('payments:history'))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.context['rows']), count)

    def test_admin_requires_permissions(self):
        limited = User.objects.create_user(username='limited_pay_admin', role=User.Role.ADMIN, is_staff=True)
        self.client.force_login(limited)
        self.assertEqual(self.client.get(reverse('payments:history')).status_code, 403)

    def test_post_and_csrf_required(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.customer)
        for name in ('start','verify','refresh'):
            self.assertEqual(self.client.get(self.route(name)).status_code, 405)
            self.assertEqual(csrf_client.post(self.route(name)).status_code, 403)

    def test_invoice_error_rolls_back_payment(self):
        create_intent(self.booking)
        from django.core.exceptions import ValidationError
        with patch('checkout.operations.Invoice.full_clean', side_effect=ValidationError('test invoice error')):
            with self.assertRaises(ValidationError):
                settle_payment(self.booking.pk, captured())
        self.assertFalse(Payment.objects.exists())
        self.assertFalse(Invoice.objects.exists())
        self.assertFalse(Notification.objects.filter(booking=self.booking).exists())


@override_settings(**KEYS)
class CheckoutConcurrencyTests(TransactionTestCase):
    def setUp(self):
        fixtures(self)

    def run_workers(self, operation):
        if connection.vendor != 'postgresql':
            self.skipTest('PostgreSQL required for row lock test.')
        barrier = Barrier(2)
        def worker():
            close_old_connections()
            try:
                barrier.wait(timeout=15)
                return operation()
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(worker) for _ in range(2)]
            return [f.result(timeout=30) for f in futures]

    def test_simultaneous_order_creation_only_one_gateway_call(self):
        def operation():
            try:
                return get_or_create_order(self.booking.pk, self.customer.pk).pk
            except gateway.PaymentError:
                return None
        def remote_create(receipt, amount):
            return order_data(CheckoutOrder.objects.get(receipt=receipt))
        with patch('checkout.gateway.create_order', side_effect=remote_create) as create:
            result = self.run_workers(operation)
            self.assertTrue(any(x is not None for x in result))
            self.assertEqual(create.call_count, 1)
        self.assertEqual(CheckoutOrder.objects.count(), 1)

    def test_simultaneous_settlement_once(self):
        create_intent(self.booking)
        ids = self.run_workers(lambda: settle_payment(self.booking.pk, captured()).pk)
        self.assertEqual(ids[0], ids[1])
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(Invoice.objects.count(), 1)
        self.assertEqual(Notification.objects.filter(booking=self.booking, notification_type='payment').count(), 2)
