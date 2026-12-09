from django.conf import settings
from django.db import models


class Notification(models.Model):

    class Type(models.TextChoices):
        BOOKING = "booking", "Booking"
        SERVICE = "service", "Service Update"
        PAYMENT = "payment", "Payment"
        MESSAGE = "message", "Message"
        SUPPORT = "support", "Support"
        SYSTEM = "system", "System"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications"
    )

    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.CASCADE,
        related_name="notifications",
        null=True,
        blank=True
    )

    notification_type = models.CharField(
        max_length=20,
        choices=Type.choices
    )

    title = models.CharField(max_length=200)

    message = models.TextField()

    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["user", "is_read"],
                name="notification_user_read_idx"
            )
        ]

    def __str__(self):
        return self.title