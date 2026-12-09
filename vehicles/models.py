from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError


class Vehicle(models.Model):

    class Type(models.TextChoices):
        CAR = "car", "Car"
        BIKE = "bike", "Bike"
        SCOOTER = "scooter", "Scooter"
        OTHER = "other", "Other"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="vehicles"
    )

    vehicle_type = models.CharField(
        max_length=20,
        choices=Type.choices
    )

    brand = models.CharField(max_length=100)
    model_name = models.CharField(max_length=100)

    registration_number = models.CharField(
        max_length=30,
        unique=True
    )

    manufacturing_year = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    fuel_type = models.CharField(
        max_length=30,
        blank=True
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def clean(self):
        if self.owner_id and self.owner.role != "customer":
            raise ValidationError(
                "Vehicle owner must be a customer."
            )

    def __str__(self):
        return (
            f"{self.brand} {self.model_name} "
            f"({self.registration_number})"
        )