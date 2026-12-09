from django.db import models
from django.db.models import Q

from vehicles.models import Vehicle


class ServiceCategory(models.Model):

    name = models.CharField(
        max_length=100,
        unique=True
    )

    description = models.TextField(blank=True)

    image = models.ImageField(
        upload_to="categories/",
        blank=True
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.name


class Service(models.Model):

    garage = models.ForeignKey(
        "garages.Garage",
        on_delete=models.PROTECT,
        related_name="services"
    )

    category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.PROTECT,
        related_name="services"
    )

    name = models.CharField(max_length=150)

    description = models.TextField()

    vehicle_type = models.CharField(
        max_length=20,
        choices=Vehicle.Type.choices
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        db_index=True
    )

    estimated_duration = models.PositiveIntegerField(
        help_text="Estimated duration in minutes"
    )

    image = models.ImageField(
        upload_to="services/",
        blank=True
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(price__gt=0),
                name="service_positive_price"
            ),
            models.CheckConstraint(
                condition=Q(estimated_duration__gt=0),
                name="service_positive_duration"
            ),
            models.UniqueConstraint(
                fields=[
                    "garage",
                    "category",
                    "name",
                    "vehicle_type"
                ],
                name="unique_garage_service"
            )
        ]

    def __str__(self):
        return f"{self.name} - {self.garage.name}"