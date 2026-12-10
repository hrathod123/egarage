from django.test import TestCase
from django.urls import reverse

from .models import User


class CustomerProfileTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.customer = User.objects.create_user(
            username="profile_customer",
            first_name="Original",
            email="original@example.com",
            role=User.Role.CUSTOMER
        )

        cls.provider = User.objects.create_user(
            username="profile_provider",
            role=User.Role.SERVICE_PROVIDER
        )

    def profile_data(self):

        return {
            "first_name": "Updated",
            "last_name": "Customer",
            "email": "UPDATED@example.com",
            "phone": "9000000001"
        }

    def test_customer_can_view_profile(self):

        self.client.force_login(self.customer)

        response = self.client.get(
            reverse("accounts:profile")
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.customer.email
        )

    def test_customer_can_update_profile(self):

        self.client.force_login(self.customer)

        response = self.client.post(
            reverse("accounts:profile_edit"),
            self.profile_data()
        )

        self.customer.refresh_from_db()

        self.assertEqual(
            self.customer.first_name,
            "Updated"
        )

        self.assertEqual(
            self.customer.email,
            "updated@example.com"
        )

        self.assertRedirects(
            response,
            reverse("accounts:profile")
        )

    def test_invalid_phone_rejected(self):

        self.client.force_login(self.customer)

        data = self.profile_data()

        data["phone"] = "invalid"

        response = self.client.post(
            reverse("accounts:profile_edit"),
            data
        )

        self.assertIn(
            "phone",
            response.context["form"].errors
        )

    def test_role_cannot_be_changed(self):

        self.client.force_login(self.customer)

        data = self.profile_data()

        data.update({
            "role": "admin",
            "username": "hacked_username",
            "is_staff": True,
            "is_superuser": True
        })

        self.client.post(
            reverse("accounts:profile_edit"),
            data
        )

        self.customer.refresh_from_db()

        self.assertEqual(
            self.customer.role,
            User.Role.CUSTOMER
        )

        self.assertEqual(
            self.customer.username,
            "profile_customer"
        )

        self.assertFalse(self.customer.is_staff)
        self.assertFalse(self.customer.is_superuser)

    def test_provider_cannot_access_customer_profile(self):

        self.client.force_login(self.provider)

        response = self.client.get(
            reverse("accounts:profile")
        )

        self.assertEqual(response.status_code, 403)

    def test_guest_cannot_access_profile(self):

        response = self.client.get(
            reverse("accounts:profile")
        )

        self.assertEqual(response.status_code, 302)