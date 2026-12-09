from django.test import TestCase, Client
from django.urls import reverse

from .models import User


class AuthenticationTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.password = "TestOnly!7239Xv"

        cls.customer = User.objects.create_user(
            username="test_customer",
            password=cls.password,
            role=User.Role.CUSTOMER
        )

        cls.provider = User.objects.create_user(
            username="test_provider",
            password=cls.password,
            role=User.Role.SERVICE_PROVIDER
        )

        cls.admin = User.objects.create_superuser(
            username="test_admin",
            email="admin@example.com",
            password=cls.password
        )

    def registration_data(self):

        return {
            "first_name": "Demo",
            "last_name": "User",
            "username": "new_account",
            "email": "new@example.com",
            "phone": "9000000001",
            "password1": self.password,
            "password2": self.password
        }

    def test_customer_registration(self):

        response = self.client.post(
            reverse("accounts:customer_register"),
            self.registration_data()
        )

        user = User.objects.get(
            username="new_account"
        )

        self.assertEqual(
            user.role,
            User.Role.CUSTOMER
        )

        self.assertTrue(
            user.check_password(self.password)
        )

        self.assertFalse(user.is_staff)

        self.assertFalse(user.is_superuser)

        self.assertRedirects(
            response,
            reverse("accounts:login")
        )

    def test_provider_registration(self):

        response = self.client.post(
            reverse("accounts:provider_register"),
            self.registration_data()
        )

        user = User.objects.get(
            username="new_account"
        )

        self.assertEqual(
            user.role,
            User.Role.SERVICE_PROVIDER
        )

        self.assertFalse(user.is_staff)

        self.assertRedirects(
            response,
            reverse("accounts:login")
        )

    def test_registration_cannot_create_admin(self):

        data = self.registration_data()

        data.update({
            "role": "admin",
            "is_staff": True,
            "is_superuser": True
        })

        self.client.post(
            reverse("accounts:customer_register"),
            data
        )

        user = User.objects.get(
            username="new_account"
        )

        self.assertEqual(
            user.role,
            User.Role.CUSTOMER
        )

        self.assertFalse(user.is_staff)

        self.assertFalse(user.is_superuser)

    def test_duplicate_username(self):

        data = self.registration_data()

        data["username"] = self.customer.username

        response = self.client.post(
            reverse("accounts:customer_register"),
            data
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "username",
            response.context["form"].errors
        )

    def test_password_mismatch(self):

        data = self.registration_data()

        data["password2"] = "DifferentPassword!97"

        response = self.client.post(
            reverse("accounts:customer_register"),
            data
        )

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            User.objects.filter(
                username="new_account"
            ).exists()
        )

    def test_invalid_phone(self):

        data = self.registration_data()

        data["phone"] = "abcdef"

        response = self.client.post(
            reverse("accounts:customer_register"),
            data
        )

        self.assertIn(
            "phone",
            response.context["form"].errors
        )

    def test_customer_login(self):

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.customer.username,
                "password": self.password
            }
        )

        self.assertRedirects(
            response,
            reverse("dashboard:home"),
            fetch_redirect_response=False
        )

        response = self.client.get(
            reverse("dashboard:home")
        )

        self.assertRedirects(
            response,
            reverse("dashboard:customer")
        )

    def test_provider_redirect(self):

        self.client.force_login(self.provider)

        response = self.client.get(
            reverse("dashboard:home")
        )

        self.assertRedirects(
            response,
            reverse("dashboard:provider")
        )

    def test_admin_redirect(self):

        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("dashboard:home")
        )

        self.assertRedirects(
            response,
            reverse("dashboard:admin")
        )

    def test_customer_cannot_access_provider_dashboard(self):

        self.client.force_login(self.customer)

        response = self.client.get(
            reverse("dashboard:provider")
        )

        self.assertEqual(response.status_code, 403)

    def test_customer_cannot_access_admin_dashboard(self):

        self.client.force_login(self.customer)

        response = self.client.get(
            reverse("dashboard:admin")
        )

        self.assertEqual(response.status_code, 403)

    def test_provider_cannot_access_customer_dashboard(self):

        self.client.force_login(self.provider)

        response = self.client.get(
            reverse("dashboard:customer")
        )

        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_user(self):

        response = self.client.get(
            reverse("dashboard:customer")
        )

        self.assertEqual(response.status_code, 302)

        self.assertIn(
            reverse("accounts:login"),
            response.url
        )

    def test_invalid_password(self):

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.customer.username,
                "password": "incorrect_password"
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            "_auth_user_id",
            self.client.session
        )

    def test_inactive_user_cannot_login(self):

        user = User.objects.create_user(
            username="inactive_user",
            password=self.password,
            is_active=False
        )

        self.client.post(
            reverse("accounts:login"),
            {
                "username": user.username,
                "password": self.password
            }
        )

        self.assertNotIn(
            "_auth_user_id",
            self.client.session
        )

    def test_admin_requires_staff_status(self):

        user = User.objects.create_user(
            username="unauthorized_admin",
            password=self.password,
            role=User.Role.ADMIN,
            is_staff=False
        )

        self.client.force_login(user)

        response = self.client.get(
            reverse("dashboard:admin")
        )

        self.assertEqual(response.status_code, 403)

    def test_logout(self):

        self.client.force_login(self.customer)

        response = self.client.post(
            reverse("accounts:logout")
        )

        self.assertRedirects(
            response,
            reverse("accounts:login")
        )

        self.assertNotIn(
            "_auth_user_id",
            self.client.session
        )

    def test_logout_requires_post(self):

        self.client.force_login(self.customer)

        response = self.client.get(
            reverse("accounts:logout")
        )

        self.assertEqual(response.status_code, 405)

    def test_logout_requires_csrf_token(self):

        client = Client(enforce_csrf_checks=True)

        client.force_login(self.customer)

        response = client.post(
            reverse("accounts:logout")
        )

        self.assertEqual(response.status_code, 403)