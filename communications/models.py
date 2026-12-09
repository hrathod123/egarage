from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError


class Message(models.Model):

    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.PROTECT,
        related_name="messages"
    )

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_messages"
    )

    message = models.TextField(max_length=2000)

    read_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["created_at"]

        indexes = [
            models.Index(
                fields=["booking", "created_at"],
                name="booking_message_time_idx"
            )
        ]

    def clean(self):

        if self.booking_id and self.sender_id:

            allowed_users = {
                self.booking.customer_id,
                self.booking.service.garage.provider_id
            }

            if self.sender_id not in allowed_users:
                raise ValidationError(
                    "Sender is not a participant in this booking."
                )

    def __str__(self):
        return f"Message from {self.sender.username}"