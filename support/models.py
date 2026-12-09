from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError


class Dispute(models.Model):

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        UNDER_REVIEW = "under_review", "Under Review"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    class Category(models.TextChoices):
        SERVICE = "service", "Service Quality"
        PRICING = "pricing", "Pricing"
        PAYMENT = "payment", "Payment"
        DELAY = "delay", "Service Delay"
        OTHER = "other", "Other"

    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.PROTECT,
        related_name="disputes"
    )

    raised_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="raised_disputes"
    )

    assigned_admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_disputes",
        null=True,
        blank=True
    )

    category = models.CharField(
        max_length=20,
        choices=Category.choices
    )

    subject = models.CharField(max_length=200)

    description = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
        db_index=True
    )

    resolution = models.TextField(blank=True)

    resolved_at = models.DateTimeField(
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
        ordering = ["-created_at"]

    def clean(self):

        if self.booking_id and self.raised_by_id:

            allowed_users = {
                self.booking.customer_id,
                self.booking.service.garage.provider_id
            }

            if self.raised_by_id not in allowed_users:
                raise ValidationError(
                    "Only booking participants can raise a dispute."
                )

        if self.assigned_admin_id:
            if self.assigned_admin.role != "admin":
                raise ValidationError(
                    "Assigned user must be an administrator."
                )

        if self.status in [
            self.Status.RESOLVED,
            self.Status.CLOSED
        ]:
            if not self.resolution or not self.resolved_at:
                raise ValidationError(
                    "Resolution details are required."
                )

    def __str__(self):
        return self.subject