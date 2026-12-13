from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connections, connection
from django.test import TestCase, TransactionTestCase, Client
from django.urls import reverse
from django.utils import timezone
from accounts.models import User
from garages.models import Garage
from services.models import ServiceCategory, Service
from vehicles.models import Vehicle
from bookings.models import Booking, TimeSlot
from notifications.models import Notification
from .models import Review
from .operations import save_review, delete_review, save_response, moderate_review
from .selectors import public_reviews, rating_summary, top_services, top_garages


def fixtures(obj):
    obj.customer = User.objects.create_user(username='rev_customer', role=User.Role.CUSTOMER)
    obj.other = User.objects.create_user(username='rev_other', role=User.Role.CUSTOMER)
    obj.provider = User.objects.create_user(username='rev_provider', role=User.Role.SERVICE_PROVIDER)
    obj.other_provider = User.objects.create_user(username='rev_other_provider', role=User.Role.SERVICE_PROVIDER)
    obj.admin = User.objects.create_superuser(username='rev_admin', password='TestOnly!Review921')
    obj.garage = Garage.objects.create(provider=obj.provider, name='Review Demo Garage', phone='9000000001',
        address='Test address', city='Ahmedabad', state='Gujarat', pincode='380001', is_approved=True, is_active=True)
    obj.category = ServiceCategory.objects.create(name='Review Test Category', is_active=True)
    obj.service = Service.objects.create(garage=obj.garage, category=obj.category, name='Review Test Service',
        description='Test service', vehicle_type='bike', price=Decimal('499.00'), estimated_duration=60, is_active=True)
    obj.vehicle = Vehicle.objects.create(owner=obj.customer, vehicle_type='bike', brand='Hero',
        model_name='Splendor', registration_number='REVTEST001')
    start = timezone.now() - timedelta(hours=2)
    obj.slot = TimeSlot.objects.create(garage=obj.garage, start_time=start, end_time=start+timedelta(hours=1))
    obj.booking = Booking.objects.create(customer=obj.customer, vehicle=obj.vehicle, service=obj.service, slot=obj.slot,
        service_name=obj.service.name, booked_price=obj.service.price, status=Booking.Status.COMPLETED)


class ReviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        fixtures(cls)

    def setUp(self):
        self.client.force_login(self.customer)

    def route(self, name):
        return reverse('reviews:' + name, args=[self.booking.pk])

    def create(self, rating=5, comment='Great service'):
        return save_review(self.customer, self.booking.pk, rating, comment)

    def test_customer_list_and_form(self):
        self.assertContains(self.client.get(reverse('reviews:customer_list')), self.service.name)
        response = self.client.get(self.route('write'))
        self.assertContains(response, 'Submit Review')
        self.assertContains(response, 'name="rating"')

    def test_submit_and_notify(self):
        response = self.client.post(self.route('write'), {'intent': 'create', 'rating': 5, 'comment': 'Good service'})
        self.assertRedirects(response, reverse('reviews:customer_list'))
        self.assertEqual(Review.objects.get(booking=self.booking).rating, 5)
        self.assertTrue(Notification.objects.filter(user=self.provider, booking=self.booking, title='New Customer Review').exists())

    def test_duplicate_create_rejected(self):
        self.create()
        response = self.client.post(self.route('write'), {'intent': 'create', 'rating': 1, 'comment': 'Duplicate'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already has a review')
        self.assertEqual(Review.objects.count(), 1)
        self.assertEqual(Review.objects.get().rating, 5)

    def test_invalid_rating_and_long_text(self):
        for rating, comment in [('0', 'x'), ('6', 'x'), ('5', 'x'*1001), ('abc', 'x')]:
            response = self.client.post(self.route('write'), {'intent': 'create', 'rating': rating, 'comment': comment})
            self.assertEqual(response.status_code, 200)
        self.assertFalse(Review.objects.exists())

    def test_incomplete_booking(self):
        Booking.objects.filter(pk=self.booking.pk).update(status=Booking.Status.IN_PROGRESS)
        self.assertEqual(self.client.post(self.route('write'), {'intent':'create','rating':5}).status_code, 404)
        with self.assertRaises(ValidationError):
            self.create()

    def test_other_customer_forbidden(self):
        self.create()
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.route('write')).status_code, 404)
        self.assertEqual(self.client.post(self.route('delete')).status_code, 404)

    def test_provider_cannot_write_customer_review(self):
        self.client.force_login(self.provider)
        self.assertEqual(self.client.post(self.route('write'), {'intent':'create','rating':5}).status_code, 403)

    def test_edit_clears_old_reply(self):
        review = self.create()
        save_response(self.provider, self.booking.pk, 'Thanks')
        response = self.client.post(self.route('write'), {'intent':'edit','rating':3,'comment':'Updated experience'})
        self.assertRedirects(response, reverse('reviews:customer_list'))
        review.refresh_from_db()
        self.assertEqual(review.rating, 3)
        self.assertFalse(review.provider_response)
        self.assertIsNone(review.responded_at)

    def test_delete_requires_post(self):
        self.create()
        self.assertEqual(self.client.get(self.route('delete')).status_code, 405)
        self.assertRedirects(self.client.post(self.route('delete')), reverse('reviews:customer_list'))
        self.assertFalse(Review.objects.exists())

    def test_provider_response_and_notification(self):
        review = self.create()
        self.client.force_login(self.provider)
        self.assertContains(self.client.get(reverse('reviews:provider_list')), 'Great service')
        self.assertRedirects(self.client.post(self.route('respond'), {'response':'Thank you'}), reverse('reviews:provider_list'))
        review.refresh_from_db()
        self.assertEqual(review.provider_response, 'Thank you')
        self.assertIsNotNone(review.responded_at)
        self.assertTrue(Notification.objects.filter(user=self.customer, title='Service Provider Response').exists())

    def test_other_provider_forbidden(self):
        self.create()
        self.client.force_login(self.other_provider)
        self.assertNotContains(self.client.get(reverse('reviews:provider_list')), 'Great service')
        self.assertEqual(self.client.post(self.route('respond'), {'response':'Wrong provider'}).status_code, 404)

    def test_customer_cannot_reply(self):
        self.create()
        self.assertEqual(self.client.post(self.route('respond'), {'response':'Wrong role'}).status_code, 403)

    def test_empty_response_rejected(self):
        self.create()
        with self.assertRaises(ValidationError):
            save_response(self.provider, self.booking.pk, '   ')

    def test_admin_moderates_and_restores(self):
        review = self.create()
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('reviews:moderation')), 'Great service')
        self.assertEqual(self.client.post(self.route('moderate'), {'action':'hide'}).status_code, 302)
        review.refresh_from_db()
        self.assertFalse(review.is_visible)
        self.assertEqual(rating_summary(public_reviews())['count'], 0)
        self.assertFalse(top_services().exists())
        self.assertFalse(top_garages().exists())
        self.assertEqual(self.client.post(self.route('moderate'), {'action':'restore'}).status_code, 302)
        review.refresh_from_db()
        self.assertTrue(review.is_visible)
        self.assertEqual(Notification.objects.filter(title__in=['Review Hidden','Review Restored']).count(), 4)

    def test_customer_cannot_moderate(self):
        self.create()
        self.assertEqual(self.client.post(self.route('moderate'), {'action':'hide'}).status_code, 403)

    def test_admin_view_only_cannot_moderate(self):
        self.create()
        viewer = User.objects.create_user(username='review_viewer', role=User.Role.ADMIN, is_staff=True)
        viewer.user_permissions.add(Permission.objects.get(content_type__app_label='reviews', codename='view_review'))
        self.client.force_login(viewer)
        self.assertEqual(self.client.get(reverse('reviews:moderation')).status_code, 200)
        self.assertEqual(self.client.post(self.route('moderate'), {'action':'hide'}).status_code, 403)

    def test_hidden_review_stays_hidden_after_edit(self):
        self.create()
        moderate_review(self.admin, self.booking.pk, 'hide')
        review = save_review(self.customer, self.booking.pk, 2, 'Revised', editing=True)
        self.assertFalse(review.is_visible)
        with self.assertRaises(ValidationError):
            delete_review(self.customer, self.booking.pk)
        with self.assertRaises(ValidationError):
            save_response(self.provider, self.booking.pk, 'Reply')

    def test_public_rating_and_top_pages(self):
        self.create(4)
        self.client.logout()
        self.assertEqual(top_services().get().review_average, 4.0)
        self.assertEqual(top_garages().get().review_count, 1)
        self.assertContains(self.client.get(reverse('reviews:top_rated')), self.service.name)
        self.assertContains(self.client.get(reverse('reviews:service_reviews', args=[self.service.pk])), 'Great service')
        self.assertContains(self.client.get(reverse('reviews:garage_reviews', args=[self.garage.pk])), 'Great service')

    def test_hidden_content_not_public(self):
        self.create(comment='Hidden content example')
        moderate_review(self.admin, self.booking.pk, 'hide')
        for route, pk in [('service_reviews', self.service.pk), ('garage_reviews', self.garage.pk)]:
            self.assertNotContains(self.client.get(reverse('reviews:'+route, args=[pk])), 'Hidden content example')

    def test_inactive_listing_not_ranked(self):
        self.create()
        Service.objects.filter(pk=self.service.pk).update(is_active=False)
        self.assertFalse(top_services().exists())
        self.assertFalse(top_garages().exists())
        self.assertEqual(self.client.get(reverse('reviews:service_reviews', args=[self.service.pk])).status_code, 404)

    def test_rejected_garage_not_public(self):
        self.create()
        Garage.objects.filter(pk=self.garage.pk).update(is_approved=False)
        self.assertEqual(self.client.get(reverse('reviews:garage_reviews', args=[self.garage.pk])).status_code, 404)
        self.assertFalse(top_services().exists())

    def test_public_html_is_escaped(self):
        self.create(comment='<script>alert(1)</script>')
        response = self.client.get(reverse('reviews:service_reviews', args=[self.service.pk]))
        self.assertContains(response, '&lt;script&gt;')
        self.assertNotContains(response, '<script>alert(1)</script>')

    def test_guest_cannot_review(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.route('write')).status_code, 302)

    def test_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.customer)
        self.assertEqual(client.post(self.route('write'), {'intent':'create','rating':5}).status_code, 403)

    def test_rating_only_allowed(self):
        self.assertEqual(self.create(comment='').comment, '')

    def test_top_rated_ordering(self):
        self.create(3)
        garage = Garage.objects.create(provider=self.other_provider, name='Higher Rated Garage', phone='9000000002',
            address='Test address', city='Ahmedabad', state='Gujarat', pincode='380001', is_approved=True, is_active=True)
        service = Service.objects.create(garage=garage, category=self.category, name='Higher Rated Service',
            description='Test service', vehicle_type='bike', price=Decimal('700.00'), estimated_duration=60, is_active=True)
        start = self.slot.end_time + timedelta(hours=1)
        slot = TimeSlot.objects.create(garage=garage, start_time=start, end_time=start+timedelta(hours=1))
        booking = Booking.objects.create(customer=self.customer, vehicle=self.vehicle, service=service, slot=slot,
            service_name=service.name, booked_price=service.price, status=Booking.Status.COMPLETED)
        save_review(self.customer, booking.pk, 5, '')
        self.assertEqual(list(top_services().values_list('pk', flat=True)), [service.pk, self.service.pk])
        self.assertEqual(list(top_garages().values_list('pk', flat=True)), [garage.pk, self.garage.pk])

    def test_average_multiple_bookings(self):
        self.create(5)
        second_start = self.slot.end_time + timedelta(hours=1)
        slot = TimeSlot.objects.create(garage=self.garage, start_time=second_start, end_time=second_start+timedelta(hours=1))
        second = Booking.objects.create(customer=self.customer, vehicle=self.vehicle, service=self.service, slot=slot,
            service_name=self.service.name, booked_price=self.service.price, status=Booking.Status.COMPLETED)
        save_review(self.customer, second.pk, 3, '')
        self.assertEqual(top_services().get().review_average, 4.0)
        self.assertEqual(top_garages().get().review_count, 2)


class ReviewConcurrencyTests(TransactionTestCase):
    def setUp(self):
        fixtures(self)

    def test_concurrent_create_only_one_review(self):
        if connection.vendor != 'postgresql':
            self.skipTest('PostgreSQL row lock required')
        barrier = Barrier(2)
        def worker():
            close_old_connections()
            try:
                customer = User.objects.get(pk=self.customer.pk)
                barrier.wait(timeout=10)
                try:
                    save_review(customer, self.booking.pk, 5, 'Concurrent review')
                    return 'created'
                except ValidationError:
                    return 'rejected'
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as executor:
            a, b = executor.submit(worker), executor.submit(worker)
            results = [a.result(timeout=30), b.result(timeout=30)]
        self.assertCountEqual(results, ['created', 'rejected'])
        self.assertEqual(Review.objects.count(), 1)
        self.assertEqual(Notification.objects.filter(title='New Customer Review').count(), 1)
