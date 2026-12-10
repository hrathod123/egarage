from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile

from django.test import (
    TestCase,
    Client,
    override_settings
)

from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from garages.models import Garage
from vehicles.models import Vehicle

from bookings.models import (
    Booking,
    TimeSlot
)

from .models import ServiceCategory, Service


class ServiceManagementTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.provider = User.objects.create_user(
            username="service_provider_one",
            role=User.Role.SERVICE_PROVIDER
        )

        cls.other_provider = User.objects.create_user(
            username="service_provider_two",
            role=User.Role.SERVICE_PROVIDER
        )

        cls.customer = User.objects.create_user(
            username="service_customer",
            role=User.Role.CUSTOMER
        )

        cls.admin = User.objects.create_superuser(
            username="service_admin",
            password="TestOnly!Service982"
        )

        cls.garage = Garage.objects.create(
            provider=cls.provider,
            name="Approved Service Garage",
            phone="9000000001",
            address="Test address",
            city="Ahmedabad",
            state="Gujarat",
            pincode="380001",
            is_approved=True
        )

        cls.other_garage = Garage.objects.create(
            provider=cls.other_provider,
            name="Other Approved Garage",
            phone="9000000002",
            address="Other test address",
            city="Surat",
            state="Gujarat",
            pincode="395001",
            is_approved=True
        )

        cls.category = ServiceCategory.objects.create(
            name="Test Maintenance"
        )

        cls.service = Service.objects.create(
            garage=cls.garage,
            category=cls.category,
            name="Test Car Servicing",
            description="General maintenance test",
            vehicle_type="car",
            price=Decimal("1499.00"),
            estimated_duration=120
        )

        cls.other_service = Service.objects.create(
            garage=cls.other_garage,
            category=cls.category,
            name="Other Provider Service",
            description="Other service description",
            vehicle_type="car",
            price=Decimal("999.00"),
            estimated_duration=60
        )

    def setUp(self):

        self.client.force_login(self.provider)

    def service_data(self):

        return {
            "garage": self.garage.pk,
            "category": self.category.pk,
            "name": "New Premium Service",
            "description": "Complete test vehicle servicing",
            "vehicle_type": "car",
            "price": "1599.00",
            "estimated_duration": 90
        }

    def create_booking(self, status="confirmed"):

        vehicle = Vehicle.objects.create(
            owner=self.customer,
            vehicle_type="car",
            brand="Demo",
            model_name="Vehicle",
            registration_number="SERVICETEST001"
        )

        start = timezone.now() + timedelta(days=1)

        slot = TimeSlot.objects.create(
            garage=self.garage,
            start_time=start,
            end_time=start + timedelta(hours=2)
        )

        return Booking.objects.create(
            customer=self.customer,
            vehicle=vehicle,
            service=self.service,
            slot=slot,
            service_name=self.service.name,
            booked_price=self.service.price,
            status=status
        )

    # =====================================
    # PUBLIC SERVICE TESTS
    # =====================================

    def test_public_catalog(self):

        self.client.logout()

        response = self.client.get(
            reverse("services:catalog")
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.service.name
        )

    def test_public_service_detail(self):

        self.client.logout()

        response = self.client.get(
            reverse(
                "services:detail",
                args=[self.service.pk]
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.service.description
        )

    def test_inactive_service_hidden(self):

        self.service.is_active = False
        self.service.save()

        response = self.client.get(
            reverse("services:catalog")
        )

        self.assertNotContains(
            response,
            self.service.name
        )

        response = self.client.get(
            reverse(
                "services:detail",
                args=[self.service.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_inactive_category_hides_services(self):

        self.category.is_active = False
        self.category.save()

        response = self.client.get(
            reverse("services:catalog")
        )

        self.assertNotContains(
            response,
            self.service.name
        )

        response = self.client.get(
            reverse(
                "services:detail",
                args=[self.service.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_unapproved_or_inactive_garage_hidden(self):

        for approved, active in [
            (False, True),
            (True, False)
        ]:

            with self.subTest(
                approved=approved,
                active=active
            ):

                Garage.objects.filter(
                    pk=self.garage.pk
                ).update(
                    is_approved=approved,
                    is_active=active
                )

                response = self.client.get(
                    reverse(
                        "services:detail",
                        args=[self.service.pk]
                    )
                )

                self.assertEqual(
                    response.status_code, 404
                )

    def test_inactive_or_wrong_role_provider_hidden(self):

        self.client.logout()

        for active, role in [
            (False, User.Role.SERVICE_PROVIDER),
            (True, User.Role.CUSTOMER)
        ]:

            with self.subTest(
                active=active,
                role=role
            ):

                User.objects.filter(
                    pk=self.provider.pk
                ).update(
                    is_active=active,
                    role=role
                )

                response = self.client.get(
                    reverse(
                        "services:detail",
                        args=[self.service.pk]
                    )
                )

                self.assertEqual(
                    response.status_code, 404
                )

    # =====================================
    # PROVIDER CRUD TESTS
    # =====================================

    def test_provider_list_only_owned_services(self):

        response = self.client.get(
            reverse("services:provider_list")
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.service.name
        )

        self.assertNotContains(
            response,
            self.other_service.name
        )

    def test_create_service(self):

        data = self.service_data()

        data["is_active"] = False

        response = self.client.post(
            reverse("services:provider_create"),
            data
        )

        service = Service.objects.get(
            name="New Premium Service"
        )

        self.assertEqual(
            service.garage,
            self.garage
        )

        self.assertTrue(service.is_active)

        self.assertEqual(
            service.price,
            Decimal("1599.00")
        )

        self.assertRedirects(
            response,
            reverse(
                "services:provider_detail",
                args=[service.pk]
            )
        )

    def test_unapproved_garage_rejected(self):

        self.garage.is_approved = False
        self.garage.save()

        response = self.client.post(
            reverse("services:provider_create"),
            self.service_data()
        )

        self.assertIn(
            "garage",
            response.context["form"].errors
        )

    def test_other_provider_garage_rejected(self):

        data = self.service_data()

        data["garage"] = self.other_garage.pk

        response = self.client.post(
            reverse("services:provider_create"),
            data
        )

        self.assertIn(
            "garage",
            response.context["form"].errors
        )

    def test_inactive_category_rejected(self):

        self.category.is_active = False
        self.category.save()

        response = self.client.post(
            reverse("services:provider_create"),
            self.service_data()
        )

        self.assertIn(
            "category",
            response.context["form"].errors
        )

    def test_duplicate_service_rejected(self):

        data = self.service_data()

        data["name"] = self.service.name.upper()

        response = self.client.post(
            reverse("services:provider_create"),
            data
        )

        self.assertIn(
            "name",
            response.context["form"].errors
        )

    def test_invalid_price_and_duration(self):

        data = self.service_data()

        data["price"] = "0"
        data["estimated_duration"] = 0

        response = self.client.post(
            reverse("services:provider_create"),
            data
        )

        errors = response.context["form"].errors

        self.assertIn("price", errors)

        self.assertIn("estimated_duration", errors)

    def test_service_update(self):

        response = self.client.post(
            reverse(
                "services:provider_update",
                args=[self.service.pk]
            ),
            self.service_data()
        )

        self.service.refresh_from_db()

        self.assertEqual(
            self.service.name,
            "New Premium Service"
        )

        self.assertEqual(
            self.service.price,
            Decimal("1599.00")
        )

        self.assertRedirects(
            response,
            reverse(
                "services:provider_detail",
                args=[self.service.pk]
            )
        )

    def test_service_garage_cannot_be_changed(self):

        data = self.service_data()

        data["garage"] = self.other_garage.pk

        self.client.post(
            reverse(
                "services:provider_update",
                args=[self.service.pk]
            ),
            data
        )

        self.service.refresh_from_db()

        self.assertEqual(
            self.service.garage,
            self.garage
        )

    def test_other_service_access_forbidden(self):

        detail = reverse(
            "services:provider_detail",
            args=[self.other_service.pk]
        )

        edit = reverse(
            "services:provider_update",
            args=[self.other_service.pk]
        )

        status = reverse(
            "services:provider_status",
            args=[self.other_service.pk]
        )

        self.assertEqual(
            self.client.get(detail).status_code,
            404
        )

        self.assertEqual(
            self.client.get(edit).status_code,
            404
        )

        self.assertEqual(
            self.client.post(
                edit,
                self.service_data()
            ).status_code,
            404
        )

        self.assertEqual(
            self.client.post(
                status,
                {"action": "deactivate"}
            ).status_code,
            404
        )

        self.other_service.refresh_from_db()

        self.assertTrue(
            self.other_service.is_active
        )

    def test_customer_and_guest_management_access(self):

        url = reverse("services:provider_list")

        self.client.force_login(self.customer)

        self.assertEqual(
            self.client.get(url).status_code,
            403
        )

        self.client.logout()

        self.assertEqual(
            self.client.get(url).status_code,
            302
        )

    def test_service_deactivate_and_restore(self):

        url = reverse(
            "services:provider_status",
            args=[self.service.pk]
        )

        self.client.post(
            url,
            {"action": "deactivate"}
        )

        self.service.refresh_from_db()

        self.assertFalse(self.service.is_active)

        self.client.post(
            url,
            {"action": "activate"}
        )

        self.service.refresh_from_db()

        self.assertTrue(self.service.is_active)

    def test_invalid_service_activation_rejected(self):

        self.service.is_active = False
        self.service.save()

        self.category.is_active = False
        self.category.save()

        self.client.post(
            reverse(
                "services:provider_status",
                args=[self.service.pk]
            ),
            {"action": "activate"}
        )

        self.service.refresh_from_db()

        self.assertFalse(self.service.is_active)

    def test_service_status_requires_post_and_csrf(self):

        url = reverse(
            "services:provider_status",
            args=[self.service.pk]
        )

        self.assertEqual(
            self.client.get(url).status_code,
            405
        )

        csrf_client = Client(
            enforce_csrf_checks=True
        )

        csrf_client.force_login(self.provider)

        response = csrf_client.post(
            url,
            {"action": "deactivate"}
        )

        self.assertEqual(response.status_code, 403)

    def test_active_booking_blocks_service_changes(self):

        self.create_booking()

        response = self.client.post(
            reverse(
                "services:provider_update",
                args=[self.service.pk]
            ),
            self.service_data()
        )

        self.assertTrue(
            response.context["form"].non_field_errors()
        )

        self.client.post(
            reverse(
                "services:provider_status",
                args=[self.service.pk]
            ),
            {"action": "deactivate"}
        )

        self.service.refresh_from_db()

        self.assertTrue(self.service.is_active)

        self.assertEqual(
            self.service.price,
            Decimal("1499.00")
        )

    def test_historical_booking_protects_vehicle_type(self):

        self.create_booking(
            status=Booking.Status.COMPLETED
        )

        data = self.service_data()

        data["vehicle_type"] = "bike"

        response = self.client.post(
            reverse(
                "services:provider_update",
                args=[self.service.pk]
            ),
            data
        )

        self.assertIn(
            "vehicle_type",
            response.context["form"].errors
        )

        self.service.refresh_from_db()

        self.assertEqual(
            self.service.vehicle_type,
            "car"
        )

    # =====================================
    # IMAGE UPLOAD TESTS
    # =====================================

    def test_service_image_upload(self):

        buffer = BytesIO()

        Image.new(
            "RGB",
            (100, 100),
            "white"
        ).save(
            buffer,
            format="PNG"
        )

        data = self.service_data()

        data["image"] = SimpleUploadedFile(
            "test.png",
            buffer.getvalue(),
            content_type="image/png"
        )

        with TemporaryDirectory() as media_root:

            with override_settings(
                MEDIA_ROOT=media_root
            ):

                response = self.client.post(
                    reverse("services:provider_create"),
                    data
                )

                self.assertEqual(
                    response.status_code,
                    302
                )

                service = Service.objects.get(
                    name="New Premium Service"
                )

                self.assertTrue(
                    service.image.storage.exists(
                        service.image.name
                    )
                )

                self.assertTrue(
                    service.image.name.endswith(".jpg")
                )

    def test_invalid_image_rejected(self):

        data = self.service_data()

        data["image"] = SimpleUploadedFile(
            "fake.png",
            b"not a real image",
            content_type="image/png"
        )

        response = self.client.post(
            reverse("services:provider_create"),
            data
        )

        self.assertIn(
            "image",
            response.context["form"].errors
        )

    # =====================================
    # ADMIN CATEGORY MANAGEMENT TESTS
    # =====================================

    def test_admin_category_creation(self):

        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("services:category_create"),
            {
                "name": "Test Electrical Service",
                "description": "Electrical servicing",
                "is_active": False
            }
        )

        category = ServiceCategory.objects.get(
            name="Test Electrical Service"
        )

        self.assertTrue(category.is_active)

        self.assertRedirects(
            response,
            reverse("services:category_list")
        )

    def test_admin_category_update(self):

        self.client.force_login(self.admin)

        self.client.post(
            reverse(
                "services:category_update",
                args=[self.category.pk]
            ),
            {
                "name": "Updated Maintenance",
                "description": "Updated description"
            }
        )

        self.category.refresh_from_db()

        self.assertEqual(
            self.category.name,
            "Updated Maintenance"
        )

    def test_duplicate_category_rejected(self):

        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("services:category_create"),
            {
                "name": self.category.name.upper(),
                "description": "Duplicate category"
            }
        )

        self.assertIn(
            "name",
            response.context["form"].errors
        )

    def test_category_deactivate_and_restore(self):

        self.client.force_login(self.admin)

        url = reverse(
            "services:category_status",
            args=[self.category.pk]
        )

        self.client.post(
            url,
            {"action": "deactivate"}
        )

        self.category.refresh_from_db()
        self.service.refresh_from_db()

        self.assertFalse(self.category.is_active)

        self.assertTrue(self.service.is_active)

        detail = reverse(
            "services:detail",
            args=[self.service.pk]
        )

        self.assertEqual(
            self.client.get(detail).status_code,
            404
        )

        self.client.post(
            url,
            {"action": "activate"}
        )

        self.category.refresh_from_db()

        self.assertTrue(self.category.is_active)

        self.assertEqual(
            self.client.get(detail).status_code,
            200
        )

    def test_category_management_permissions(self):

        limited_admin = User.objects.create_user(
            username="limited_category_admin",
            role=User.Role.ADMIN,
            is_staff=True
        )

        url = reverse("services:category_list")

        for user in [
            self.provider,
            self.customer,
            limited_admin
        ]:

            with self.subTest(user=user.username):

                self.client.force_login(user)

                response = self.client.get(url)

                self.assertEqual(
                    response.status_code,
                    403
                )

    def test_category_status_requires_post_and_csrf(self):

        self.client.force_login(self.admin)

        url = reverse(
            "services:category_status",
            args=[self.category.pk]
        )

        self.assertEqual(
            self.client.get(url).status_code,
            405
        )

        csrf_client = Client(
            enforce_csrf_checks=True
        )

        csrf_client.force_login(self.admin)

        response = csrf_client.post(
            url,
            {"action": "deactivate"}
        )

        self.assertEqual(response.status_code, 403)