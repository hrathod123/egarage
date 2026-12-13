from datetime import timedelta
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import connection, connections, close_old_connections
from django.test import TestCase, TransactionTestCase, Client
from django.urls import reverse
from django.utils import timezone
from accounts.models import User
from bookings.models import Booking, TimeSlot
from garages.models import Garage
from services.models import ServiceCategory, Service
from vehicles.models import Vehicle
from notifications.models import Notification
from support.models import Dispute
from .models import SupportCase, SupportMessage, SupportHistory
from .operations import create_case, assign, reply, change_status


def fixtures(obj):
    obj.customer = User.objects.create_user(username='desk_customer', role=User.Role.CUSTOMER)
    obj.other = User.objects.create_user(username='desk_other', role=User.Role.CUSTOMER)
    obj.provider = User.objects.create_user(username='desk_provider', role=User.Role.SERVICE_PROVIDER)
    obj.other_provider = User.objects.create_user(username='desk_other_provider', role=User.Role.SERVICE_PROVIDER)
    obj.admin = User.objects.create_superuser(username='desk_admin', password='TestOnly!Desk928')
    obj.reader = User.objects.create_user(username='desk_reader', role=User.Role.ADMIN, is_staff=True)
    obj.reader.user_permissions.add(Permission.objects.get(content_type__app_label='support', codename='view_dispute'))
    obj.garage = Garage.objects.create(provider=obj.provider, name='Desk Demo Garage', phone='9000000001',
        address='Test address', city='Ahmedabad', state='Gujarat', pincode='380001', is_approved=True, is_active=True)
    obj.category = ServiceCategory.objects.create(name='Desk Test Category', is_active=True)
    obj.service = Service.objects.create(garage=obj.garage, category=obj.category, name='Desk Test Service',
        description='Test service', vehicle_type='bike', price=Decimal('499.00'), estimated_duration=60, is_active=True)
    obj.vehicle = Vehicle.objects.create(owner=obj.customer, vehicle_type='bike', brand='Hero',
        model_name='Splendor', registration_number='DESKTEST001')
    start = timezone.now() - timedelta(hours=2)
    obj.slot = TimeSlot.objects.create(garage=obj.garage, start_time=start, end_time=start+timedelta(hours=1))
    obj.booking = Booking.objects.create(customer=obj.customer, vehicle=obj.vehicle, service=obj.service, slot=obj.slot,
        service_name=obj.service.name, booked_price=obj.service.price, status=Booking.Status.COMPLETED)


class SupportDeskTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        fixtures(cls)

    def setUp(self):
        self.client.force_login(self.customer)

    def make(self, category='service', actor=None, general=False):
        return create_case(actor or self.customer, None if general else self.booking.pk,
                           category, 'Test issue', 'Please investigate the issue.')

    def url(self, name, case=None):
        return reverse('supportdesk:' + name, args=[case.pk] if case else [])

    def start(self, case):
        assign(self.admin, case.pk, self.admin.pk, 'high')
        return change_status(self.admin, case.pk, 'under_review')

    def test_general_ticket_without_booking(self):
        case = self.make('other', general=True)
        self.assertIsNone(case.dispute_id)
        self.assertEqual(case.record.raised_by, self.customer)
        self.assertTrue(Notification.objects.filter(user=self.customer, booking=None, notification_type='support').exists())

    def test_booking_dispute_and_dashboard_count(self):
        case = self.make()
        self.assertEqual(case.dispute.booking, self.booking)
        self.assertEqual(Dispute.objects.filter(status__in=['open','under_review']).count(), 1)
        self.assertEqual(case.history.count(), 1)

    def test_payment_dispute_without_successful_payment_allowed(self):
        self.assertEqual(self.make('payment').dispute.category, 'payment')

    def test_no_booking_for_payment_rejected(self):
        with self.assertRaises(ValidationError):
            self.make('payment', general=True)

    def test_duplicate_active_booking_category(self):
        self.make()
        with self.assertRaises(ValidationError):
            self.make()
        self.assertEqual(Dispute.objects.count(), 1)

    def test_different_category_allowed(self):
        self.make()
        self.make('payment')
        self.assertEqual(Dispute.objects.count(), 2)

    def test_other_customer_cannot_create(self):
        with self.assertRaises(PermissionDenied):
            self.make(actor=self.other)

    def test_provider_can_raise_own_dispute(self):
        case = self.make(actor=self.provider)
        self.assertEqual(case.record.raised_by, self.provider)

    def test_other_provider_cannot_create(self):
        with self.assertRaises(PermissionDenied):
            self.make(actor=self.other_provider)

    def test_form_submission_and_redirect(self):
        response = self.client.post(self.url('create'), {'booking': self.booking.pk, 'category':'service',
            'subject':'Test service issue', 'description':'Please investigate.'})
        case = SupportCase.objects.get()
        self.assertRedirects(response, self.url('detail',case))

    def test_booking_prefill_restricted(self):
        self.assertContains(self.client.get(self.url('create')+'?booking='+str(self.booking.pk)), 'Create Support Ticket')
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url('create')+'?booking='+str(self.booking.pk)).status_code, 404)

    def test_private_case_excludes_other_participant(self):
        case = self.make()
        for actor in (self.other, self.provider, self.other_provider):
            self.client.force_login(actor)
            self.assertEqual(self.client.get(self.url('detail', case)).status_code, 404)
            self.assertEqual(self.client.post(self.url('reply',case), {'body':'Unauthorized'}).status_code, 404)

    def test_customer_cannot_assign_or_change_status(self):
        case = self.make()
        self.assertEqual(self.client.post(self.url('assign', case), {'priority':'urgent'}).status_code, 403)
        self.assertEqual(self.client.post(self.url('status', case), {'status':'resolved'}).status_code, 403)

    def test_assignment_and_priority(self):
        case = self.make()
        assign(self.admin, case.pk, self.admin.pk, 'urgent')
        case.refresh_from_db()
        self.assertEqual(case.record.assigned_admin, self.admin)
        self.assertEqual(case.priority, 'urgent')
        self.assertTrue(case.history.filter(action='Assignment / priority changed').exists())

    def test_invalid_assignee(self):
        case = self.make()
        for user in (self.customer,self.reader):
            with self.assertRaises(ValidationError):
                assign(self.admin, case.pk, user.pk, 'high')

    def test_view_only_admin(self):
        case = self.make()
        self.client.force_login(self.reader)
        self.assertContains(self.client.get(self.url('detail',case)), 'Ticket Information')
        self.assertEqual(self.client.post(self.url('assign',case), {'priority':'urgent'}).status_code, 403)
        self.assertEqual(self.client.post(self.url('reply',case), {'body':'Forbidden'}).status_code, 403)

    def test_start_requires_assignment(self):
        case = self.make()
        with self.assertRaises(ValidationError):
            change_status(self.admin, case.pk, 'under_review')

    def test_invalid_status_skip(self):
        case = self.make()
        with self.assertRaises(ValidationError):
            change_status(self.admin, case.pk, 'resolved', 'Resolution')

    def test_resolve_requires_text(self):
        case = self.start(self.make())
        with self.assertRaises(ValidationError):
            change_status(self.admin, case.pk, 'resolved', ' ')

    def test_full_resolution_and_close(self):
        case = self.start(self.make())
        case = change_status(self.admin, case.pk, 'resolved', 'Service checked.')
        self.assertEqual(case.record.resolution, 'Service checked.')
        self.assertIsNotNone(case.record.resolved_at)
        case = change_status(self.admin, case.pk, 'closed', 'Case closed.')
        self.assertEqual(case.record.status, 'closed')
        self.assertEqual(Dispute.objects.filter(status__in=['open','under_review']).count(), 0)
        self.assertEqual(case.history.filter(action='Status changed').count(),3)
        self.assertTrue(Notification.objects.filter(user=self.customer,title='Support status updated').exists())

    def test_resolved_can_reopen(self):
        case = self.start(self.make())
        change_status(self.admin, case.pk, 'resolved', 'First resolution')
        case = change_status(self.admin, case.pk, 'under_review', 'More investigation required')
        self.assertEqual(case.record.status, 'under_review')
        self.assertIsNone(case.record.resolved_at)
        self.assertEqual(case.record.resolution,'')

    def test_reopen_duplicate_blocked(self):
        case = self.start(self.make())
        change_status(self.admin, case.pk, 'resolved', 'First resolution')
        self.make()
        with self.assertRaises(ValidationError):
            change_status(self.admin, case.pk, 'under_review', 'Reopen')

    def test_general_workflow(self):
        case = self.start(self.make('other',general=True))
        case = change_status(self.admin, case.pk, 'resolved','Account checked')
        self.assertEqual(case.record.status,'resolved')
        self.assertEqual(Dispute.objects.count(),0)

    def test_conversation_and_notifications(self):
        case = self.start(self.make())
        reply(self.customer,case.pk,'Please help')
        reply(self.admin,case.pk,'We are investigating')
        self.assertEqual(case.messages.count(),2)
        self.assertTrue(Notification.objects.filter(user=self.admin,title='Support ticket reply').exists())
        self.assertTrue(Notification.objects.filter(user=self.customer,title='Support ticket reply').exists())

    def test_closed_conversation_read_only(self):
        case = self.start(self.make())
        change_status(self.admin,case.pk,'resolved','Done')
        with self.assertRaises(ValidationError):
            reply(self.customer,case.pk,'More questions')

    def test_invalid_text_and_priority(self):
        case = self.make()
        for body in (' ', 'a'*2001):
            with self.assertRaises(ValidationError):
                reply(self.customer,case.pk,body)
        with self.assertRaises(ValidationError):
            assign(self.admin,case.pk,self.admin.pk,'invalid')

    def test_csrf_and_get_rejected(self):
        case = self.make()
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.customer)
        self.assertEqual(csrf.post(self.url('reply',case),{'body':'Test'}).status_code,403)
        self.assertEqual(self.client.get(self.url('reply',case)).status_code,405)

    def test_html_escape(self):
        case = self.make()
        reply(self.customer,case.pk,'<script>alert(1)</script>')
        response = self.client.get(self.url('detail',case))
        self.assertContains(response,'&lt;script&gt;')
        self.assertNotContains(response,'<script>alert(1)</script>')

    def test_filters_and_reference(self):
        case = self.make()
        self.make('other',general=True)
        assign(self.admin,case.pk,self.admin.pk,'urgent')
        self.client.force_login(self.admin)
        response = self.client.get(self.url('list'),{'priority':'urgent','assigned':'mine','q':case.reference})
        self.assertEqual(list(response.context['page']),[case])

    def test_import_existing_dispute_idempotent(self):
        dispute = Dispute.objects.create(booking=self.booking,raised_by=self.customer,category='service',subject='Legacy',description='Original issue',status='open')
        call_command('import_existing_disputes',verbosity=0)
        call_command('import_existing_disputes',verbosity=0)
        case = SupportCase.objects.get(dispute=dispute)
        self.assertEqual(case.history.count(),1)
        self.assertEqual(case.record.subject,'Legacy')

    def test_guest_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url('list')).status_code,302)


class ConcurrentSupportTests(TransactionTestCase):
    def test_concurrent_duplicate_booking_dispute(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL row locks')
        fixtures(self)
        barrier = Barrier(2)
        def submit():
            close_old_connections()
            try:
                actor = User.objects.get(pk=self.customer.pk)
                barrier.wait(timeout=10)
                try:
                    create_case(actor,self.booking.pk,'payment','Payment complaint','Check my payment.')
                    return 'created'
                except ValidationError:
                    return 'duplicate'
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.submit(submit), pool.submit(submit)
            result = [first.result(timeout=30),second.result(timeout=30)]
        self.assertCountEqual(result,['created','duplicate'])
        self.assertEqual(Dispute.objects.count(),1)
