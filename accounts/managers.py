from django.contrib.auth.models import UserManager


class CustomUserManager(UserManager):

    def create_superuser(
        self,
        username,
        email=None,
        password=None,
        **extra_fields
    ):
        extra_fields.setdefault("role", "admin")

        if extra_fields.get("role") != "admin":
            raise ValueError(
                "Superuser must have the admin role."
            )

        return super().create_superuser(
            username,
            email,
            password,
            **extra_fields
        )