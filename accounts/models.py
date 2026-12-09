#The default authentication fields are inherited from Django's AbstractUser class. 
# We do not need to create them manually.

#For now, we will use username-based authentication. 
# We will implement registration forms, phone validation 
# and role-based permissions in the authentication module.

#Security: The application role alone does not grant Django admin access. 
# Staff status and permissions must also be checked. Customers will not be allowed to register 
# themselves as administrators.




from django.db import models
from django.contrib.auth.models import AbstractUser

from .managers import CustomUserManager


class User(AbstractUser):

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"

        SERVICE_PROVIDER = (
            "service_provider",
            "Service Provider"
        )

        CUSTOMER = "customer", "Customer"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER
    )

    phone = models.CharField(
        max_length=15,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    objects = CustomUserManager()

    def __str__(self):
        return (
            f"{self.username} "
            f"({self.get_role_display()})"
        )

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def is_service_provider(self):
        return self.role == self.Role.SERVICE_PROVIDER

    @property
    def is_customer(self):
        return self.role == self.Role.CUSTOMER