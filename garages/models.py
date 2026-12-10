from django.conf import settings
from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError


class Garage(models.Model):

    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="garages"
    )

    name = models.CharField(max_length=150)

    description = models.TextField(blank=True)

    phone = models.CharField(max_length=15)

    email = models.EmailField(blank=True)

    address = models.TextField()

    city = models.CharField(
        max_length=100,
        db_index=True
    )

    state = models.CharField(max_length=100)

    pincode = models.CharField(max_length=10)

    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True
    )

    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True
    )

    image = models.ImageField(
        upload_to="garages/",
        blank=True
    )

    is_approved = models.BooleanField(
        default=False
    )

    is_active = models.BooleanField(
        default=True
    )

    # New approval fields

    rejection_reason = models.TextField(
        max_length=500,
        blank=True
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="reviewed_garages",
        null=True,
        blank=True
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:

        constraints = [

            models.CheckConstraint(
                condition=(
                    Q(
                        latitude__isnull=True,
                        longitude__isnull=True
                    )
                    |
                    Q(
                        latitude__isnull=False,
                        longitude__isnull=False,
                        latitude__gte=-90,
                        latitude__lte=90,
                        longitude__gte=-180,
                        longitude__lte=180
                    )
                ),
                name="garage_valid_coordinates"
            ),

            models.CheckConstraint(
                condition=(
                    Q(is_approved=False)
                    |
                    Q(rejection_reason="")
                ),
                name="approved_garage_no_rejection"
            )

        ]

    @property
    def approval_status(self):

        if self.is_approved:
            return "Approved"

        if self.rejection_reason:
            return "Rejected"

        return "Pending"

    @property
    def has_coordinates(self):

        return (
            self.latitude is not None
            and self.longitude is not None
        )

    def reset_approval(self):

        self.is_approved = False
        self.rejection_reason = ""
        self.reviewed_by = None
        self.reviewed_at = None

    def clean(self):

        if (
            self.provider_id
            and self.provider.role != "service_provider"
        ):
            raise ValidationError(
                "Garage owner must be a service provider."
            )

        if (
            self.reviewed_by_id
            and self.reviewed_by.role != "admin"
        ):
            raise ValidationError(
                "Garage reviewer must be an administrator."
            )

        if self.is_approved and self.rejection_reason:

            raise ValidationError(
                "Approved garages cannot have a rejection reason."
            )

    def __str__(self):

        return self.name