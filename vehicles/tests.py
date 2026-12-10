from datetime import timedelta
from decimal import Decimal

from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from garages.models import Garage
from services.models import ServiceCategory, Service
from bookings.models import Booking, TimeSlot

from .models import Vehicle


class VehicleTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.customer = User.objects.create_user(
            username="vehicle_customer",
            role=User.Role.CUSTOMER
        )

        cls.other_customer = User.objects.create_user(
            username="other_vehicle_customer",
            role=User.Role.CUSTOMER
        )

        cls.provider = User.objects.create_user(
            username="vehicle_provider",
            role=User.Role.SERVICE_PROVIDER
        )

        cls.vehicle = Vehicle.objects.create(
            owner=cls.customer,
            vehicle_type="car",
            brand="Hyundai",
            model_name="i20",
            registration_number="GJ01AB1234",
            manufacturing_year=2022,
            fuel_type="Petrol"
        )

        cls.other_vehicle = Vehicle.objects.create(
            owner=cls.other_customer,
            vehicle_type="bike",
            brand="Honda",
            model_name="Shine",
            registration_number="GJ01CD5678",
            manufacturing_year=2023
        )

    def setUp(self):

        self.client.force_login(self.customer)

    def vehicle_data(self):

        return {
            "vehicle_type": "car",
            "brand": "Tata",
            "model_name": "Nexon",
            "registration_number": "gj-01 xy-1234",
            "manufacturing_year": 2024,
            "fuel_type": "Petrol"
        }

    def test_vehicle_list_shows_owned_records(self):

        response = self.client.get(
            reverse("vehicles:list")
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.vehicle.registration_number
        )

        self.assertNotContains(
            response,
            self.other_vehicle.registration_number
        )

    def test_vehicle_creation(self):

        data = self.vehicle_data()

        # Attempt to change ownership using POST data.
        data["owner"] = self.other_customer.pk

        response = self.client.post(
            reverse("vehicles:create"),
            data
        )

        vehicle = Vehicle.objects.get(
            registration_number="GJ01XY1234"
        )

        self.assertEqual(
            vehicle.owner,
            self.customer
        )

        self.assertRedirects(
            response,
            reverse(
                "vehicles:detail",
                args=[vehicle.pk]
            )
        )

    def test_vehicle_detail(self):

        response = self.client.get(
            reverse(
                "vehicles:detail",
                args=[self.vehicle.pk]
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "GJ01AB1234"
        )

    def test_vehicle_update(self):

        data = self.vehicle_data()

        data["registration_number"] = (
            self.vehicle.registration_number
        )

        data["fuel_type"] = "Diesel"

        self.client.post(
            reverse(
                "vehicles:update",
                args=[self.vehicle.pk]
            ),
            data
        )

        self.vehicle.refresh_from_db()

        self.assertEqual(
            self.vehicle.fuel_type,
            "Diesel"
        )

    def test_duplicate_registration_rejected(self):

        data = self.vehicle_data()

        data["registration_number"] = "gj-01 ab-1234"

        response = self.client.post(
            reverse("vehicles:create"),
            data
        )

        self.assertIn(
            "registration_number",
            response.context["form"].errors
        )

    def test_invalid_year_rejected(self):

        data = self.vehicle_data()

        data["manufacturing_year"] = 3000

        response = self.client.post(
            reverse("vehicles:create"),
            data
        )

        self.assertIn(
            "manufacturing_year",
            response.context["form"].errors
        )

    def test_other_vehicle_detail_forbidden(self):

        response = self.client.get(
            reverse(
                "vehicles:detail",
                args=[self.other_vehicle.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_other_vehicle_update_forbidden(self):

        response = self.client.post(
            reverse(
                "vehicles:update",
                args=[self.other_vehicle.pk]
            ),
            self.vehicle_data()
        )

        self.assertEqual(response.status_code, 404)

    def test_other_vehicle_deactivation_forbidden(self):

        response = self.client.post(
            reverse(
                "vehicles:deactivate",
                args=[self.other_vehicle.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

        self.other_vehicle.refresh_from_db()

        self.assertTrue(
            self.other_vehicle.is_active
        )

    def test_other_vehicle_restore_forbidden(self):

        response = self.client.post(
            reverse(
                "vehicles:restore",
                args=[self.other_vehicle.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_vehicle_deactivation_and_restore(self):

        self.client.post(
            reverse(
                "vehicles:deactivate",
                args=[self.vehicle.pk]
            )
        )

        self.vehicle.refresh_from_db()

        self.assertFalse(self.vehicle.is_active)

        self.assertTrue(
            Vehicle.objects.filter(
                pk=self.vehicle.pk
            ).exists()
        )

        self.client.post(
            reverse(
                "vehicles:restore",
                args=[self.vehicle.pk]
            )
        )

        self.vehicle.refresh_from_db()

        self.assertTrue(self.vehicle.is_active)

    def test_deactivation_requires_post(self):

        response = self.client.get(
            reverse(
                "vehicles:deactivate",
                args=[self.vehicle.pk]
            )
        )

        self.assertEqual(response.status_code, 405)

    def test_deactivation_requires_csrf(self):

        client = Client(
            enforce_csrf_checks=True
        )

        client.force_login(self.customer)

        response = client.post(
            reverse(
                "vehicles:deactivate",
                args=[self.vehicle.pk]
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_provider_cannot_access_vehicles(self):

        self.client.force_login(self.provider)

        response = self.client.get(
            reverse("vehicles:list")
        )

        self.assertEqual(response.status_code, 403)

    def test_guest_redirects_to_login(self):

        self.client.logout()

        response = self.client.get(
            reverse("vehicles:list")
        )

        self.assertEqual(response.status_code, 302)

    def create_booking(self):

        garage = Garage.objects.create(
            provider=self.provider,
            name="Vehicle Test Garage",
            phone="9000000000",
            address="Test address",
            city="Ahmedabad",
            state="Gujarat",
            pincode="380001",
            is_approved=True
        )

        category = ServiceCategory.objects.create(
            name="Vehicle Test Service Category"
        )

        service = Service.objects.create(
            garage=garage,
            category=category,
            name="Vehicle Test Service",
            description="Test service",
            vehicle_type="car",
            price=Decimal("1000.00"),
            estimated_duration=60
        )

        start = timezone.now() + timedelta(days=1)

        slot = TimeSlot.objects.create(
            garage=garage,
            start_time=start,
            end_time=start + timedelta(hours=1)
        )

        return Booking.objects.create(
            customer=self.customer,
            vehicle=self.vehicle,
            service=service,
            slot=slot,
            service_name=service.name,
            booked_price=service.price,
            status=Booking.Status.CONFIRMED
        )

    def test_active_booking_prevents_deactivation(self):

        self.create_booking()

        self.client.post(
            reverse(
                "vehicles:deactivate",
                args=[self.vehicle.pk]
            )
        )

        self.vehicle.refresh_from_db()

        self.assertTrue(self.vehicle.is_active)

    def test_vehicle_type_protected_after_booking(self):

        self.create_booking()

        data = self.vehicle_data()

        data["registration_number"] = (
            self.vehicle.registration_number
        )

        data["vehicle_type"] = "bike"

        response = self.client.post(
            reverse(
                "vehicles:update",
                args=[self.vehicle.pk]
            ),
            data
        )

        self.assertIn(
            "vehicle_type",
            response.context["form"].errors
        )

        self.vehicle.refresh_from_db()

        self.assertEqual(
            self.vehicle.vehicle_type,
            "car"
        )