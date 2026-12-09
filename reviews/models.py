from django.db import models
from django.db.models import Q

from django.core.validators import (
    MinValueValidator,
    MaxValueValidator
)

from django.core.exceptions import ValidationError


class Review(models.Model):

    booking = models.OneToOneField(
        "bookings.Booking",
        on_delete=models.PROTECT,
        related_name="review"
    )

    rating = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5)
        ]
    )

    comment = models.TextField(blank=True)

    provider_response = models.TextField(blank=True)

    responded_at = models.DateTimeField(
        null=True,
        blank=True
    )

    is_visible = models.BooleanField(default=True)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=Q(rating__gte=1, rating__lte=5),
                name="review_rating_between_1_and_5"
            )
        ]

    def clean(self):
        if (
            self.booking_id
            and self.booking.status != "completed"
        ):
            raise ValidationError(
                "Review is allowed after service completion."
            )

    def __str__(self):
        return f"Review {self.rating}/5"