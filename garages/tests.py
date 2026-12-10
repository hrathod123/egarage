from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from vehicles.models import Vehicle
from services.models import Service, ServiceCategory
from bookings.models import Booking, TimeSlot

from .models import Garage

class GarageTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.provider = User.objects.create_user(
            username="garage_provider",
            role=User.Role.SERVICE_PROVIDER
        )

        cls.other_provider = User.objects.create_user(
            username="other_garage_provider",
            role=User.Role.SERVICE_PROVIDER
        )

        cls.customer = User.objects.create_user(
            username="garage_customer",
            role=User.Role.CUSTOMER
        )

        cls.admin = User.objects.create_superuser(
            username="garage_admin",
            password="TestOnly!Garage982"
        )

        cls.garage = Garage.objects.create(
            provider=cls.provider,
            name="Own Test Garage",
            phone="9000000001",
            address="Test address",
            city="Ahmedabad",
            state="Gujarat",
            pincode="380001"
        )

        cls.other_garage = Garage.objects.create(
            provider=cls.other_provider,
            name="Other Test Garage",
            phone="9000000002",
            address="Other test address",
            city="Surat",
            state="Gujarat",
            pincode="395001"
        )

    def setUp(self):

        self.client.force_login(self.provider)

    def garage_data(self):

        return {
            "name": "New Test Garage",
            "description": "Vehicle repair services",
            "phone": "9000000001",
            "email": "garage@example.com",
            "address": "Updated test address",
            "city": "Ahmedabad",
            "state": "Gujarat",
            "pincode": "380001",
            "latitude": "23.022500",
            "longitude": "72.571400"
        }

    def review_data(self, decision, reason=""):

        self.garage.refresh_from_db()

        return {
            "decision": decision,
            "rejection_reason": reason,
            "version": self.garage.updated_at.isoformat()
        }

    # =====================================
    # CRUD AND OWNERSHIP TESTS
    # =====================================

    def test_provider_garage_list(self):

        response = self.client.get(
            reverse("garages:list")
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, self.garage.name)

        self.assertNotContains(
            response,
            self.other_garage.name
        )

    def test_garage_registration(self):

        data = self.garage_data()

        data["provider"] = self.other_provider.pk
        data["is_approved"] = True

        response = self.client.post(
            reverse("garages:create"),
            data
        )

        garage = Garage.objects.get(
            name="New Test Garage"
        )

        self.assertEqual(garage.provider, self.provider)
        self.assertFalse(garage.is_approved)
        self.assertTrue(garage.is_active)

        self.assertEqual(
            garage.approval_status,
            "Pending"
        )

        self.assertRedirects(
            response,
            reverse(
                "garages:detail",
                args=[garage.pk]
            )
        )

    def test_other_garage_detail_forbidden(self):

        response = self.client.get(
            reverse(
                "garages:detail",
                args=[self.other_garage.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_other_garage_update_forbidden(self):

        response = self.client.post(
            reverse(
                "garages:update",
                args=[self.other_garage.pk]
            ),
            self.garage_data()
        )

        self.assertEqual(response.status_code, 404)

    def test_other_garage_deactivation_forbidden(self):

        response = self.client.post(
            reverse(
                "garages:deactivate",
                args=[self.other_garage.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

        self.other_garage.refresh_from_db()

        self.assertTrue(self.other_garage.is_active)

    def test_other_garage_restore_forbidden(self):

        response = self.client.post(
            reverse(
                "garages:restore",
                args=[self.other_garage.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_garage_update_resets_approval(self):

        self.garage.is_approved = True
        self.garage.save()

        self.client.post(
            reverse(
                "garages:update",
                args=[self.garage.pk]
            ),
            self.garage_data()
        )

        self.garage.refresh_from_db()

        self.assertEqual(
            self.garage.name,
            "New Test Garage"
        )

        self.assertFalse(self.garage.is_approved)

        self.assertEqual(
            self.garage.approval_status,
            "Pending"
        )

    def test_garage_deactivation_and_restore(self):

        self.garage.is_approved = True
        self.garage.save()

        self.client.post(
            reverse(
                "garages:deactivate",
                args=[self.garage.pk]
            )
        )

        self.garage.refresh_from_db()

        self.assertFalse(self.garage.is_active)
        self.assertFalse(self.garage.is_approved)

        self.client.post(
            reverse(
                "garages:restore",
                args=[self.garage.pk]
            )
        )

        self.garage.refresh_from_db()

        self.assertTrue(self.garage.is_active)

        self.assertEqual(
            self.garage.approval_status,
            "Pending"
        )

    def test_active_booking_prevents_deactivation(self):

        self.garage.is_approved = True
        self.garage.save()

        vehicle = Vehicle.objects.create(
            owner=self.customer,
            vehicle_type="car",
            brand="Demo",
            model_name="Car",
            registration_number="GARAGETEST001"
        )

        category = ServiceCategory.objects.create(
            name="Garage Booking Test"
        )

        service = Service.objects.create(
            garage=self.garage,
            category=category,
            name="Test Maintenance",
            description="Test service",
            vehicle_type="car",
            price=Decimal("1000.00"),
            estimated_duration=60
        )

        start = timezone.now() + timedelta(days=1)

        slot = TimeSlot.objects.create(
            garage=self.garage,
            start_time=start,
            end_time=start + timedelta(hours=1)
        )

        Booking.objects.create(
            customer=self.customer,
            vehicle=vehicle,
            service=service,
            slot=slot,
            service_name=service.name,
            booked_price=service.price
        )

        self.client.post(
            reverse(
                "garages:deactivate",
                args=[self.garage.pk]
            )
        )

        self.garage.refresh_from_db()

        self.assertTrue(self.garage.is_active)

    # =====================================
    # ROLE-BASED SECURITY
    # =====================================

    def test_customer_cannot_access_garages(self):

        self.client.force_login(self.customer)

        response = self.client.get(
            reverse("garages:list")
        )

        self.assertEqual(response.status_code, 403)

    def test_provider_cannot_review_garages(self):

        response = self.client.post(
            reverse(
                "garages:review_detail",
                args=[self.garage.pk]
            ),
            self.review_data("approve")
        )

        self.assertEqual(response.status_code, 403)

        self.garage.refresh_from_db()

        self.assertFalse(self.garage.is_approved)

    # =====================================
    # ADMIN APPROVAL TESTS
    # =====================================

    def test_admin_approval_and_homepage_visibility(self):

        category = ServiceCategory.objects.create(
            name="Approval Test Category"
        )

        service = Service.objects.create(
            garage=self.garage,
            category=category,
            name="Approval Test Service",
            description="Test service",
            vehicle_type="car",
            price=Decimal("500.00"),
            estimated_duration=30
        )

        response = self.client.get(
            reverse("core:home")
        )

        self.assertNotContains(response, service.name)

        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                "garages:review_detail",
                args=[self.garage.pk]
            ),
            self.review_data("approve")
        )

        self.assertRedirects(
            response,
            reverse("garages:review_list")
        )

        self.garage.refresh_from_db()

        self.assertTrue(self.garage.is_approved)

        self.assertEqual(
            self.garage.reviewed_by,
            self.admin
        )

        self.assertIsNotNone(
            self.garage.reviewed_at
        )

        response = self.client.get(
            reverse("core:home")
        )

        self.assertContains(response, service.name)

    def test_rejection_requires_reason(self):

        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                "garages:review_detail",
                args=[self.garage.pk]
            ),
            self.review_data("reject")
        )

        self.assertIn(
            "rejection_reason",
            response.context["form"].errors
        )

        self.garage.refresh_from_db()

        self.assertEqual(
            self.garage.approval_status,
            "Pending"
        )

    def test_rejection_and_resubmission(self):

        self.client.force_login(self.admin)

        self.client.post(
            reverse(
                "garages:review_detail",
                args=[self.garage.pk]
            ),
            self.review_data(
                "reject",
                "Provide complete address."
            )
        )

        self.garage.refresh_from_db()

        self.assertEqual(
            self.garage.approval_status,
            "Rejected"
        )

        self.assertEqual(
            self.garage.rejection_reason,
            "Provide complete address."
        )

        self.client.force_login(self.provider)

        self.client.post(
            reverse(
                "garages:update",
                args=[self.garage.pk]
            ),
            self.garage_data()
        )

        self.garage.refresh_from_db()

        self.assertEqual(
            self.garage.approval_status,
            "Pending"
        )

        self.assertEqual(
            self.garage.rejection_reason,
            ""
        )

    def test_stale_review_is_rejected(self):

        self.client.force_login(self.admin)

        data = self.review_data("approve")

        Garage.objects.filter(
            pk=self.garage.pk
        ).update(
            updated_at=timezone.now() + timedelta(seconds=1)
        )

        self.client.post(
            reverse(
                "garages:review_detail",
                args=[self.garage.pk]
            ),
            data
        )

        self.garage.refresh_from_db()

        self.assertFalse(self.garage.is_approved)

    # =====================================
    # VALIDATION AND IMAGE TESTS
    # =====================================

    def test_invalid_coordinates(self):

        data = self.garage_data()

        data["latitude"] = "100.000000"

        response = self.client.post(
            reverse("garages:create"),
            data
        )

        self.assertIn(
            "latitude",
            response.context["form"].errors
        )

        data = self.garage_data()
        data["longitude"] = ""

        response = self.client.post(
            reverse("garages:create"),
            data
        )

        self.assertTrue(
            response.context["form"].non_field_errors()
        )

    def test_valid_image_upload(self):

        image_buffer = BytesIO()

        Image.new(
            "RGB",
            (100, 100),
            "white"
        ).save(
            image_buffer,
            format="PNG"
        )

        data = self.garage_data()

        data["image"] = SimpleUploadedFile(
            "test.png",
            image_buffer.getvalue(),
            content_type="image/png"
        )

        with TemporaryDirectory() as media_root:

            with override_settings(MEDIA_ROOT=media_root):

                response = self.client.post(
                    reverse("garages:create"),
                    data
                )

                garage = Garage.objects.get(
                    name="New Test Garage"
                )

                self.assertEqual(
                    response.status_code,
                    302
                )

                self.assertTrue(
                    garage.image.storage.exists(
                        garage.image.name
                    )
                )

                self.assertTrue(
                    garage.image.name.endswith(".jpg")
                )

    def test_invalid_image_rejected(self):

        data = self.garage_data()

        data["image"] = SimpleUploadedFile(
            "fake.png",
            b"not an image",
            content_type="image/png"
        )

        response = self.client.post(
            reverse("garages:create"),
            data
        )

        self.assertIn(
            "image",
            response.context["form"].errors
        )

    # =====================================
    # PROFILE TEST
    # =====================================

    def test_provider_profile_update(self):

        response = self.client.post(
            reverse("garages:profile_edit"),
            {
                "first_name": "Updated",
                "last_name": "Provider",
                "email": "PROVIDER@example.com",
                "phone": "9000000001",
                "role": "admin",
                "is_staff": True
            }
        )

        self.provider.refresh_from_db()

        self.assertEqual(
            self.provider.first_name,
            "Updated"
        )

        self.assertEqual(
            self.provider.email,
            "provider@example.com"
        )

        self.assertEqual(
            self.provider.role,
            User.Role.SERVICE_PROVIDER
        )

        self.assertFalse(self.provider.is_staff)

        self.assertRedirects(
            response,
            reverse("garages:profile")
        )

    # =====================================
    # ADDITIONAL SECURITY TESTS
    # =====================================

    def test_deactivation_requires_post_and_csrf(self):

        url = reverse(
            "garages:deactivate",
            args=[self.garage.pk]
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 405)

        client = Client(
            enforce_csrf_checks=True
        )

        client.force_login(self.provider)

        response = client.post(url)

        self.assertEqual(response.status_code, 403)

    def test_admin_without_review_permission(self):

        admin = User.objects.create_user(
            username="limited_admin",
            role=User.Role.ADMIN,
            is_staff=True
        )

        self.client.force_login(admin)

        response = self.client.get(
            reverse("garages:review_list")
        )

        self.assertEqual(response.status_code, 403)

    def test_inactive_garage_cannot_be_approved(self):

        self.garage.is_active = False
        self.garage.save()

        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                "garages:review_detail",
                args=[self.garage.pk]
            ),
            self.review_data("approve")
        )

        self.assertTrue(
            response.context["form"].non_field_errors()
        )

        self.garage.refresh_from_db()

        self.assertFalse(self.garage.is_approved)

    def test_invalid_phone_and_pincode(self):

        data = self.garage_data()

        data["phone"] = "invalid"
        data["pincode"] = "123"

        response = self.client.post(
            reverse("garages:create"),
            data
        )

        self.assertIn(
            "phone",
            response.context["form"].errors
        )

        self.assertIn(
            "pincode",
            response.context["form"].errors
        )

    def test_guest_redirected_to_login(self):

        self.client.logout()

        response = self.client.get(
            reverse("garages:list")
        )

        self.assertEqual(response.status_code, 302)