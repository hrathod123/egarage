from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier

from django.core.exceptions import ValidationError
from django.db import (
    close_old_connections,
    connection,
    connections
)
from django.test import TestCase, TransactionTestCase, Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from garages.models import Garage
from services.models import ServiceCategory, Service
from vehicles.models import Vehicle
from notifications.models import Notification

from .models import (
    Booking,
    TimeSlot,
    ServiceStatusHistory
)

from .operations import (
    create_booking,
    cancel_booking,
    create_time_slot,
    change_slot_status
)


# =========================================
# SHARED TEST DATA
# =========================================

def create_fixtures(obj):

    obj.provider = User.objects.create_user(
        username="booking_provider",
        role=User.Role.SERVICE_PROVIDER
    )

    obj.other_provider = User.objects.create_user(
        username="booking_other_provider",
        role=User.Role.SERVICE_PROVIDER
    )

    obj.customer = User.objects.create_user(
        username="booking_customer",
        role=User.Role.CUSTOMER
    )

    obj.other_customer = User.objects.create_user(
        username="booking_other_customer",
        role=User.Role.CUSTOMER
    )

    obj.admin = User.objects.create_superuser(
        username="booking_admin",
        password="TestOnly!Booking982"
    )

    obj.garage = Garage.objects.create(
        provider=obj.provider,
        name="Booking Test Garage",
        phone="9000000001",
        address="Test address",
        city="Ahmedabad",
        state="Gujarat",
        pincode="380001",
        is_active=True,
        is_approved=True
    )

    obj.category = ServiceCategory.objects.create(
        name="Booking Maintenance"
    )

    obj.service = Service.objects.create(
        garage=obj.garage,
        category=obj.category,
        name="Booking Test Service",
        description="Test service description",
        vehicle_type="car",
        price=Decimal("1200.00"),
        estimated_duration=60
    )

    obj.vehicle = Vehicle.objects.create(
        owner=obj.customer,
        vehicle_type="car",
        brand="Tata",
        model_name="Nexon",
        registration_number="BOOKTEST001"
    )

    obj.other_vehicle = Vehicle.objects.create(
        owner=obj.other_customer,
        vehicle_type="car",
        brand="Hyundai",
        model_name="i20",
        registration_number="BOOKTEST002"
    )

    start = timezone.now() + timedelta(days=2)

    obj.slot = TimeSlot.objects.create(
        garage=obj.garage,
        start_time=start,
        end_time=start + timedelta(hours=2),
        is_active=True
    )

    obj.day = timezone.localtime(
        obj.slot.start_time
    ).date()


# =========================================
# FUNCTIONAL TESTS
# =========================================

class BookingTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        create_fixtures(cls)

    def booking_data(self):

        return {
            "vehicle": self.vehicle.pk,
            "slot": self.slot.pk,
            "day": self.day.isoformat(),
            "expected_price": "1200.00",
            "expected_duration": 60
        }

    def book(self, **overrides):

        params = {
            "customer": self.customer,
            "service_id": self.service.pk,
            "vehicle_id": self.vehicle.pk,
            "slot_id": self.slot.pk,
            "day": self.day,
            "expected_price": Decimal("1200.00"),
            "expected_duration": 60
        }

        params.update(overrides)

        return create_booking(**params)

    def test_provider_can_create_slot(self):

        start = self.slot.end_time + timedelta(hours=1)

        slot = create_time_slot(
            self.provider,
            self.garage.pk,
            start,
            start + timedelta(hours=2)
        )

        self.assertTrue(slot.is_active)

    def test_overlapping_slots_rejected(self):

        start = self.slot.start_time + timedelta(minutes=30)

        with self.assertRaises(ValidationError):

            create_time_slot(
                self.provider,
                self.garage.pk,
                start,
                start + timedelta(hours=1)
            )

    def test_invalid_slot_owner_rejected(self):

        start = self.slot.end_time + timedelta(hours=1)

        with self.assertRaises(ValidationError):

            create_time_slot(
                self.other_provider,
                self.garage.pk,
                start,
                start + timedelta(hours=1)
            )

    def test_past_slot_rejected(self):

        start = timezone.now() - timedelta(days=1)

        with self.assertRaises(ValidationError):

            create_time_slot(
                self.provider,
                self.garage.pk,
                start,
                start + timedelta(hours=1)
            )

    def test_invalid_slot_end_time(self):

        start = self.slot.end_time + timedelta(hours=1)

        with self.assertRaises(ValidationError):

            create_time_slot(
                self.provider,
                self.garage.pk,
                start,
                start - timedelta(minutes=30)
            )

    def test_slot_deactivate_and_restore(self):

        change_slot_status(
            self.provider, self.slot.pk, False
        )

        self.slot.refresh_from_db()

        self.assertFalse(self.slot.is_active)

        change_slot_status(
            self.provider, self.slot.pk, True
        )

        self.slot.refresh_from_db()

        self.assertTrue(self.slot.is_active)

    def test_customer_booking_page_loads(self):

        self.client.force_login(self.customer)

        response = self.client.get(
            reverse(
                "bookings:create",
                args=[self.service.pk]
            ),
            {"day": self.day.isoformat()}
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(response.context["has_slots"])
        self.assertTrue(response.context["has_vehicles"])

    def test_booking_confirmation_and_notifications(self):

        self.client.force_login(self.customer)

        response = self.client.post(
            reverse(
                "bookings:create",
                args=[self.service.pk]
            ),
            self.booking_data()
        )

        booking = Booking.objects.get(
            customer=self.customer
        )

        self.assertEqual(
            booking.status,
            Booking.Status.CONFIRMED
        )

        self.assertIsNotNone(booking.reference)

        self.assertEqual(
            booking.booked_price,
            Decimal("1200.00")
        )

        self.assertEqual(
            Notification.objects.filter(
                booking=booking
            ).count(),
            2
        )

        self.assertRedirects(
            response,
            reverse(
                "bookings:detail",
                args=[booking.pk]
            )
        )

    def test_double_booking_rejected(self):

        self.book()

        with self.assertRaises(ValidationError):

            self.book(
                customer=self.other_customer,
                vehicle_id=self.other_vehicle.pk
            )

        self.assertEqual(Booking.objects.count(), 1)

    def test_other_customer_vehicle_rejected(self):

        with self.assertRaises(ValidationError):

            self.book(
                vehicle_id=self.other_vehicle.pk
            )

    def test_inactive_vehicle_rejected(self):

        self.vehicle.is_active = False
        self.vehicle.save()

        with self.assertRaises(ValidationError):
            self.book()

    def test_incompatible_vehicle_rejected(self):

        self.vehicle.vehicle_type = "bike"
        self.vehicle.save()

        with self.assertRaises(ValidationError):
            self.book()

    def test_inactive_service_rejected(self):

        self.service.is_active = False
        self.service.save()

        with self.assertRaises(ValidationError):
            self.book()

    def test_unapproved_garage_rejected(self):

        self.garage.is_approved = False
        self.garage.save()

        with self.assertRaises(ValidationError):
            self.book()

    def test_inactive_category_rejected(self):

        self.category.is_active = False
        self.category.save()

        with self.assertRaises(ValidationError):
            self.book()

    def test_inactive_slot_rejected(self):

        self.slot.is_active = False
        self.slot.save()

        with self.assertRaises(ValidationError):
            self.book()

    def test_short_slot_rejected(self):

        self.slot.end_time = (
            self.slot.start_time + timedelta(minutes=30)
        )

        self.slot.save()

        with self.assertRaises(ValidationError):
            self.book()

    def test_wrong_appointment_date_rejected(self):

        with self.assertRaises(ValidationError):

            self.book(
                day=self.day + timedelta(days=1)
            )

    def test_stale_price_rejected(self):

        self.service.price = Decimal("1500.00")
        self.service.save()

        with self.assertRaises(ValidationError):
            self.book()

        self.assertEqual(Booking.objects.count(), 0)

    def test_reserved_slot_cannot_be_deactivated(self):

        self.book()

        with self.assertRaises(ValidationError):

            change_slot_status(
                self.provider,
                self.slot.pk,
                False
            )

    def test_vehicle_overlap_across_garages(self):

        self.book()

        other_garage = Garage.objects.create(
            provider=self.other_provider,
            name="Second Booking Garage",
            phone="9000000002",
            address="Second test address",
            city="Ahmedabad",
            state="Gujarat",
            pincode="380001",
            is_approved=True
        )

        other_service = Service.objects.create(
            garage=other_garage,
            category=self.category,
            name="Second Test Service",
            description="Second garage test",
            vehicle_type="car",
            price=Decimal("1200.00"),
            estimated_duration=60
        )

        other_slot = TimeSlot.objects.create(
            garage=other_garage,
            start_time=self.slot.start_time,
            end_time=self.slot.end_time
        )

        with self.assertRaises(ValidationError):

            self.book(
                service_id=other_service.pk,
                slot_id=other_slot.pk
            )

    def test_customer_cancellation_and_slot_reuse(self):

        booking = self.book()

        cancel_booking(
            self.customer,
            booking.pk,
            "Test cancellation"
        )

        booking.refresh_from_db()

        self.assertEqual(
            booking.status,
            Booking.Status.CANCELLED
        )

        self.assertTrue(
            ServiceStatusHistory.objects.filter(
                booking=booking,
                new_status=Booking.Status.CANCELLED
            ).exists()
        )

        self.assertEqual(
            Notification.objects.filter(
                booking=booking
            ).count(),
            4
        )

        new_booking = self.book(
            customer=self.other_customer,
            vehicle_id=self.other_vehicle.pk
        )

        self.assertNotEqual(
            booking.reference,
            new_booking.reference
        )

        self.assertEqual(
            new_booking.status,
            Booking.Status.CONFIRMED
        )

    def test_provider_can_cancel_owned_booking(self):

        booking = self.book()

        cancel_booking(
            self.provider,
            booking.pk,
            "Garage unavailable"
        )

        booking.refresh_from_db()

        self.assertEqual(
            booking.status,
            Booking.Status.CANCELLED
        )

    def test_cancel_after_start_rejected(self):

        booking = self.book()

        TimeSlot.objects.filter(
            pk=self.slot.pk
        ).update(
            start_time=timezone.now() - timedelta(hours=1),
            end_time=timezone.now() + timedelta(hours=1)
        )

        with self.assertRaises(ValidationError):

            cancel_booking(
                self.customer,
                booking.pk,
                "Too late"
            )

    def test_other_customer_booking_forbidden(self):

        booking = self.book()

        self.client.force_login(self.other_customer)

        response = self.client.get(
            reverse(
                "bookings:detail",
                args=[booking.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

        response = self.client.post(
            reverse(
                "bookings:cancel",
                args=[booking.pk]
            ),
            {"reason": "Unauthorized"}
        )

        self.assertEqual(response.status_code, 404)

    def test_other_provider_booking_forbidden(self):

        booking = self.book()

        self.client.force_login(self.other_provider)

        response = self.client.get(
            reverse(
                "bookings:detail",
                args=[booking.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_admin_booking_monitoring(self):

        self.book()

        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("bookings:list")
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.service.name
        )

    def test_customer_cannot_manage_provider_slots(self):

        self.client.force_login(self.customer)

        response = self.client.get(
            reverse("bookings:slot_list")
        )

        self.assertEqual(response.status_code, 403)

    def test_guest_redirected_to_login(self):

        response = self.client.get(
            reverse(
                "bookings:create",
                args=[self.service.pk]
            )
        )

        self.assertEqual(response.status_code, 302)

    def test_cancel_requires_post_and_csrf(self):

        booking = self.book()

        self.client.force_login(self.customer)

        url = reverse(
            "bookings:cancel",
            args=[booking.pk]
        )

        self.assertEqual(
            self.client.get(url).status_code,
            405
        )

        csrf_client = Client(
            enforce_csrf_checks=True
        )

        csrf_client.force_login(self.customer)

        response = csrf_client.post(
            url,
            {"reason": "Test cancellation"}
        )

        self.assertEqual(response.status_code, 403)

    def test_notification_ownership(self):

        booking = self.book()

        notification = Notification.objects.get(
            booking=booking,
            user=self.customer
        )

        self.client.force_login(self.other_customer)

        response = self.client.post(
            reverse(
                "notifications:mark_read",
                args=[notification.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

        notification.refresh_from_db()

        self.assertFalse(notification.is_read)

    def test_notification_mark_read(self):

        booking = self.book()

        notification = Notification.objects.get(
            booking=booking,
            user=self.customer
        )

        self.client.force_login(self.customer)

        self.client.post(
            reverse(
                "notifications:mark_read",
                args=[notification.pk]
            )
        )

        notification.refresh_from_db()

        self.assertTrue(notification.is_read)


# =========================================
# REAL DATABASE CONCURRENCY TEST
# =========================================

class ConcurrentBookingTests(TransactionTestCase):

    def setUp(self):
        create_fixtures(self)

    def test_two_customers_compete_for_same_slot(self):

        if connection.vendor != "postgresql":

            self.skipTest(
                "PostgreSQL required for row-lock testing."
            )

        barrier = Barrier(2)

        def worker(customer_id, vehicle_id):

            close_old_connections()

            try:

                customer = User.objects.get(
                    pk=customer_id
                )

                barrier.wait(timeout=15)

                try:

                    create_booking(
                        customer=customer,
                        service_id=self.service.pk,
                        vehicle_id=vehicle_id,
                        slot_id=self.slot.pk,
                        day=self.day,
                        expected_price=Decimal("1200.00"),
                        expected_duration=60
                    )

                    return "confirmed"

                except ValidationError:

                    return "unavailable"

            finally:

                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:

            first = executor.submit(
                worker,
                self.customer.pk,
                self.vehicle.pk
            )

            second = executor.submit(
                worker,
                self.other_customer.pk,
                self.other_vehicle.pk
            )

            results = [
                first.result(timeout=30),
                second.result(timeout=30)
            ]

        self.assertCountEqual(
            results,
            ["confirmed", "unavailable"]
        )

        self.assertEqual(
            Booking.objects.filter(
                slot=self.slot,
                status=Booking.Status.CONFIRMED
            ).count(),
            1
        )

        self.assertEqual(
            Notification.objects.count(),
            2
        )