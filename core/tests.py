from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from garages.models import Garage
from services.models import ServiceCategory, Service


class HomepageTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.provider = User.objects.create_user(
            username="home_provider",
            role=User.Role.SERVICE_PROVIDER
        )

        cls.garage = Garage.objects.create(
            provider=cls.provider,
            name="Approved Test Garage",
            phone="9000000000",
            address="Test address",
            city="Ahmedabad",
            state="Gujarat",
            pincode="380001",
            is_approved=True,
            is_active=True
        )

        cls.category = ServiceCategory.objects.create(
            name="Test Maintenance"
        )

        cls.other_category = ServiceCategory.objects.create(
            name="Test Cleaning"
        )

        cls.service = Service.objects.create(
            garage=cls.garage,
            category=cls.category,
            name="Test General Servicing",
            description="Test service description",
            vehicle_type="car",
            price=Decimal("1499.00"),
            estimated_duration=120
        )

        cls.other_service = Service.objects.create(
            garage=cls.garage,
            category=cls.other_category,
            name="Test Premium Cleaning",
            description="Test cleaning description",
            vehicle_type="car",
            price=Decimal("499.00"),
            estimated_duration=45
        )

    def test_homepage_loads(self):

        response = self.client.get(
            reverse("core:home")
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.service.name
        )

        self.assertContains(
            response,
            self.category.name
        )

    def test_category_filter(self):

        response = self.client.get(
            reverse(
                "core:category",
                args=[self.category.pk]
            )
        )

        self.assertContains(
            response,
            self.service.name
        )

        self.assertNotContains(
            response,
            self.other_service.name
        )

    def test_unapproved_garage_hidden(self):

        self.garage.is_approved = False

        self.garage.save()

        response = self.client.get(
            reverse("core:home")
        )

        self.assertNotContains(
            response,
            self.service.name
        )

    def test_inactive_service_hidden(self):

        self.service.is_active = False

        self.service.save()

        response = self.client.get(
            reverse("core:home")
        )

        self.assertNotContains(
            response,
            self.service.name
        )

    def test_inactive_category_hidden(self):

        self.category.is_active = False

        self.category.save()

        response = self.client.get(
            reverse("core:home")
        )

        self.assertNotContains(
            response,
            self.service.name
        )

        response = self.client.get(
            reverse(
                "core:category",
                args=[self.category.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_inactive_provider_hidden(self):

        self.provider.is_active = False

        self.provider.save()

        response = self.client.get(
            reverse("core:home")
        )

        self.assertNotContains(
            response,
            self.service.name
        )

    def test_category_service_count(self):

        response = self.client.get(
            reverse("core:home")
        )

        categories = response.context["categories"]

        category = categories.get(
            pk=self.category.pk
        )

        self.assertEqual(
            category.service_count,
            1
        )