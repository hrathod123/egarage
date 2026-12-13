from datetime import timedelta
from decimal import Decimal
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, Client
from django.urls import reverse, resolve
from django.utils import timezone
from bookings.models import Booking
from garages.models import Garage
from reviews.models import Review
from supportdesk.operations import create_case
from supportdesk.tests import fixtures
from checkout.tests import create_intent, captured
from checkout.operations import settle_payment
from checkout.models import GatewayAttempt
from .forms import DateRangeForm
from .selectors import report, verified_payments
from .exports import safe_csv
from .access import REPORT_PERMISSIONS


class AnalyticsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        fixtures(cls)

    def setUp(self):
        self.client.force_login(self.admin)
        self.today = timezone.localdate()

    def url(self, name, *args):
        return reverse('adminanalytics:'+name,args=args)

    def report_data(self):
        return report(self.today,self.today)

    def pay(self):
        create_intent(self.booking)
        return settle_payment(self.booking.pk,captured())

    def test_admin_route(self):
        self.assertEqual(resolve('/dashboard/admin/').view_name,'adminanalytics:dashboard')
        response=self.client.get(self.url('dashboard'))
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'Admin Dashboard')

    def test_guest_redirect(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url('dashboard')).status_code,302)

    def test_customer_and_provider_denied(self):
        for user in (self.customer,self.provider):
            self.client.force_login(user)
            for route in (self.url('dashboard'),self.url('users'),self.url('transactions'),self.url('export','csv'),self.url('export','pdf')):
                self.assertEqual(self.client.get(route).status_code,403)

    def test_limited_admin_denied_report(self):
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.url('dashboard')).status_code,403)

    def test_view_permissions_allow_report(self):
        for item in REPORT_PERMISSIONS:
            app,code=item.split('.')
            self.reader.user_permissions.add(Permission.objects.get(content_type__app_label=app,codename=code))
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.url('dashboard')).status_code,200)
        self.assertEqual(self.client.post(self.url('account_action',self.other.pk),{'action':'deactivate','reason':'Test reason'}).status_code,403)

    def test_invalid_dates(self):
        for data in ({'start':'bad','end':self.today},{'start':self.today,'end':self.today-timedelta(days=1)},
                     {'start':self.today-timedelta(days=366),'end':self.today}, {'start':self.today,'end':self.today+timedelta(days=1)}):
            self.assertFalse(DateRangeForm(data).is_valid())
            self.assertEqual(self.client.get(self.url('dashboard'),data).status_code,400)
            self.assertEqual(self.client.get(self.url('export','csv'),data).status_code,400)

    def test_date_range_booking_counts(self):
        data=self.report_data()
        self.assertEqual(dict(data['kpis'])['Bookings created'],1)
        self.assertEqual(data['daily'][0]['bookings'],1)
        old=self.today-timedelta(days=2)
        self.assertEqual(dict(report(old,old)['kpis'])['Bookings created'],0)

    def test_completed_service_performance(self):
        row=self.report_data()['services'][0]
        self.assertEqual(row['total'],1)
        self.assertEqual(row['completed'],1)

    def test_verified_collections_only(self):
        self.assertEqual(dict(self.report_data()['kpis'])['Verified INR test collections'],Decimal('0.00'))
        self.pay()
        self.assertEqual(dict(self.report_data()['kpis'])['Verified INR test collections'],Decimal('499.00'))
        self.assertEqual(self.report_data()['daily'][0]['amount'],Decimal('499.00'))

    def test_missing_captured_evidence_excludes_success(self):
        payment=self.pay()
        GatewayAttempt.objects.filter(gateway_payment_id=payment.razorpay_payment_id).update(status='authorized')
        self.assertFalse(verified_payments().filter(pk=payment.pk).exists())

    def test_wrong_amount_excludes_success(self):
        payment=self.pay()
        type(payment).objects.filter(pk=payment.pk).update(amount=Decimal('1.00'))
        self.assertFalse(verified_payments().filter(pk=payment.pk).exists())

    def test_attempts_not_counted_as_revenue(self):
        intent=create_intent(self.booking)
        GatewayAttempt.objects.create(order=intent,gateway_payment_id='pay_FailedTest',status='failed',method='card')
        data=dict(self.report_data()['kpis'])
        self.assertEqual(data['Gateway attempts last updated'],1)
        self.assertEqual(data['Verified INR test collections'],Decimal('0.00'))

    def test_visible_reviews_only(self):
        review=Review.objects.create(booking=self.booking,rating=5,comment='Great',is_visible=True)
        self.assertEqual(self.report_data()['garages'][0]['average'],5)
        Review.objects.filter(pk=review.pk).update(is_visible=False)
        self.assertEqual(self.report_data()['garages'],[])

    def test_support_no_double_count(self):
        create_case(self.customer,self.booking.pk,'payment','Payment issue','Please investigate the payment issue.')
        create_case(self.customer,None,'other','Account issue','Please help with my account.')
        self.assertEqual(dict(self.report_data()['kpis'])['Support cases created'],2)

    def test_user_list_filter(self):
        response=self.client.get(self.url('users'),{'role':'customer','q':self.customer.username})
        self.assertContains(response,self.customer.username)
        self.assertEqual(response.context['page'].paginator.count,1)

    def test_deactivate_and_activate_preserves_account(self):
        url=self.url('account_action',self.other.pk)
        self.assertEqual(self.client.post(url,{'action':'deactivate','reason':'Testing account restriction'}).status_code,302)
        self.other.refresh_from_db(); self.assertFalse(self.other.is_active)
        self.assertEqual(self.client.post(url,{'action':'activate','reason':'Testing account restoration'}).status_code,302)
        self.other.refresh_from_db(); self.assertTrue(self.other.is_active)
        self.assertEqual(LogEntry.objects.filter(object_id=str(self.other.pk),user=self.admin).count(),2)

    def test_admin_account_protected(self):
        self.assertEqual(self.client.post(self.url('account_action',self.admin.pk),{'action':'deactivate','reason':'Invalid action test'}).status_code,404)

    def test_customer_with_confirmed_booking_protected(self):
        Booking.objects.filter(pk=self.booking.pk).update(status=Booking.Status.CONFIRMED)
        response=self.client.post(self.url('account_action',self.customer.pk),{'action':'deactivate','reason':'Testing account restriction'})
        self.assertEqual(response.status_code,400)
        self.customer.refresh_from_db(); self.assertTrue(self.customer.is_active)

    def test_provider_with_active_garage_protected(self):
        response=self.client.post(self.url('account_action',self.provider.pk),{'action':'deactivate','reason':'Testing account restriction'})
        self.assertEqual(response.status_code,400)
        self.provider.refresh_from_db(); self.assertTrue(self.provider.is_active)

    def test_account_action_post_only_and_csrf(self):
        url=self.url('account_action',self.other.pk)
        self.assertEqual(self.client.get(url).status_code,405)
        client=Client(enforce_csrf_checks=True); client.force_login(self.admin)
        self.assertEqual(client.post(url,{'action':'deactivate','reason':'Testing CSRF'}).status_code,403)

    def test_invalid_account_action(self):
        self.assertEqual(self.client.post(self.url('account_action',self.other.pk),{'action':'delete','reason':'Invalid action'}).status_code,400)

    def test_csv_download_and_formula_safety(self):
        response=self.client.get(self.url('export','csv'))
        self.assertEqual(response.status_code,200)
        self.assertIn('attachment',response['Content-Disposition'])
        self.assertIn('Test',response.content.decode('utf-8').title())
        for value in ('=1+1',' +cmd','@SUM(A1)','-1','\t=2'):
            self.assertTrue(safe_csv(value).startswith("'"))
        self.assertEqual(safe_csv(Decimal('499.00')),Decimal('499.00'))

    def test_pdf_download(self):
        response=self.client.get(self.url('export','pdf'))
        self.assertEqual(response.status_code,200)
        self.assertEqual(response['Content-Type'],'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_transactions_page(self):
        self.pay()
        response=self.client.get(self.url('transactions'),{'status':'captured'})
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'pay_Test123')
        self.assertEqual(response.context['page'].paginator.count,1)
        self.assertEqual(response.context['paid_page'].paginator.count,1)
