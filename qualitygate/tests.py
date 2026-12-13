from datetime import datetime, time, timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.http import HttpResponse
from django.test import Client, TestCase, SimpleTestCase, RequestFactory, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape
from adminanalytics.selectors import date_scope, report
from bookings.models import Booking
from checkout.tests import fixtures, create_intent, captured, KEYS
from checkout.operations import settle_payment
from checkout.gateway import check_signature
from payments.models import Payment
from invoices.models import Invoice
from . import errors
from .middleware import PrivateResponseMiddleware


class ErrorAndHeaderTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_errors_do_not_leak_exception(self):
        request = self.factory.get('/missing/')
        for handler, code in [(errors.bad_request, 400), (errors.forbidden, 403), (errors.not_found, 404)]:
            response = handler(request, Exception('SECRET-ERROR-TEXT'))
            self.assertEqual(response.status_code, code)
            self.assertNotIn(b'SECRET-ERROR-TEXT', response.content)
            self.assertIn(b'eGarage', response.content)
            self.assertIn('no-store', response['Cache-Control'])

    def test_server_error_page(self):
        response = errors.server_error(self.factory.get('/'))
        self.assertEqual(response.status_code, 500)
        self.assertIn(b'Something went wrong', response.content)

    def test_csrf_failure_hides_reason(self):
        response = errors.csrf_failure(self.factory.post('/'), reason='secret test reason')
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(b'secret test reason', response.content)

    def test_private_cache_policy(self):
        middleware = PrivateResponseMiddleware(lambda request: HttpResponse('ok'))
        for path in ['/accounts/login/', '/payments/booking/1/', '/support/', '/dashboard/admin/']:
            response = middleware(self.factory.get(path))
            self.assertIn('no-store', response['Cache-Control'])
            self.assertIn('private', response['Cache-Control'])

    def test_public_response_not_unconditionally_cached(self):
        response = PrivateResponseMiddleware(lambda request: HttpResponse('ok'))(self.factory.get('/'))
        self.assertNotIn('Cache-Control', response)

    def test_default_autoescaping(self):
        from django.template import Context, Template
        payload = '<script>alert(1)</script>'
        self.assertEqual(Template('{{ value }}').render(Context({'value': payload})), escape(payload))

    def test_cookie_settings(self):
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, 'Lax')
        self.assertEqual(settings.CSRF_COOKIE_SAMESITE, 'Lax')
        self.assertLessEqual(settings.SESSION_COOKIE_AGE, 28800)

    def test_bad_payment_signature(self):
        self.assertFalse(check_signature('test', b'order_1|pay_1', '0'*64))


@override_settings(**KEYS)
class IntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        fixtures(cls)

    def test_public_pages_and_headers(self):
        for route in ['core:home', 'accounts:login', 'services:catalog', 'reviews:top_rated']:
            response = self.client.get(reverse(route))
            self.assertEqual(response.status_code, 200, route)
            self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
            self.assertEqual(response['X-Frame-Options'], 'DENY')
        self.assertIn('no-store', self.client.get(reverse('accounts:login'))['Cache-Control'])

    @override_settings(DEBUG=False)
    def test_actual_404(self):
        response = self.client.get('/missing-qualitygate-test-page/')
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, 'Page not found', status_code=404)

    def test_admin_only_pages(self):
        for user in [self.customer, self.provider]:
            self.client.force_login(user)
            for route in ['adminanalytics:dashboard','adminanalytics:users','adminanalytics:transactions']:
                self.assertEqual(self.client.get(reverse(route)).status_code, 403)

    def test_role_dashboards_render(self):
        for user in [self.customer, self.provider, self.admin]:
            self.client.force_login(user)
            response = self.client.get(reverse('dashboard:home'), follow=True)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'navLinks')
            self.assertIn('no-store', response['Cache-Control'])

    def test_other_customer_cannot_read_payment_or_invoice(self):
        self.client.force_login(self.other)
        for route in ['payments:checkout','payments:invoice']:
            self.assertEqual(self.client.get(reverse(route,args=[self.booking.pk])).status_code, 404)

    def test_payment_start_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.customer)
        response = client.post(reverse('payments:start',args=[self.booking.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Request could not be verified', status_code=403)

    def test_invalid_webhook_signature_is_rejected(self):
        response = self.client.post(reverse('payments:webhook'), b'{}', content_type='application/json',
                                    HTTP_X_RAZORPAY_SIGNATURE='0'*64, HTTP_X_RAZORPAY_EVENT_ID='test-event')
        self.assertEqual(response.status_code, 400)

    def test_payment_start_is_post_only(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('payments:start',args=[self.booking.pk])).status_code, 405)

    def test_inactive_account_loses_authenticated_access(self):
        self.client.force_login(self.other)
        get_user_model().objects.filter(pk=self.other.pk).update(is_active=False)
        self.assertEqual(self.client.get(reverse('dashboard:home')).status_code, 302)

    def test_logout_requires_post_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.customer)
        url = reverse('accounts:logout')
        self.assertEqual(client.get(url).status_code, 405)
        self.assertEqual(client.post(url).status_code, 403)

    def test_settlement_idempotency_and_invoice_download(self):
        create_intent(self.booking)
        settle_payment(self.booking.pk, captured())
        settle_payment(self.booking.pk, captured())
        self.assertEqual(Payment.objects.filter(booking=self.booking,status=Payment.Status.SUCCESS).count(),1)
        self.assertEqual(Invoice.objects.filter(booking=self.booking).count(),1)
        self.client.force_login(self.customer)
        response = self.client.get(reverse('payments:invoice',args=[self.booking.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b'%PDF'))
        self.assertIn('no-store', response['Cache-Control'])

    def test_date_filter_inclusive_end_exclusive_next_day(self):
        today = timezone.localdate()
        tz = timezone.get_current_timezone()
        qs = Booking.objects.filter(pk=self.booking.pk)
        qs.update(created_at=timezone.make_aware(datetime.combine(today,time.max),tz))
        self.assertEqual(date_scope(qs,'created_at',today,today).count(),1)
        qs.update(created_at=timezone.make_aware(datetime.combine(today+timedelta(days=1),time.min),tz))
        self.assertEqual(date_scope(qs,'created_at',today,today).count(),0)

    def test_report_query_budget(self):
        today = timezone.localdate()
        with CaptureQueriesContext(connection) as queries:
            result = report(today-timedelta(days=6),today)
        self.assertEqual(len(result['daily']),7)
        self.assertLessEqual(len(queries),18, 'Analytics query count regressed')
