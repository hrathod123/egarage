import uuid

from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError


class Invoice(models.Model):

    booking = models.OneToOneField(
        "bookings.Booking",
        on_delete=models.PROTECT,
        related_name="invoice"
    )

    invoice_number = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    customer_name = models.CharField(max_length=150)

    garage_name = models.CharField(max_length=150)

    service_name = models.CharField(max_length=150)

    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    issued_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(total_amount__gt=0),
                name="invoice_positive_amount"
            )
        ]

    def clean(self):

        if self.booking_id:

            if self.booking.status != "completed":
                raise ValidationError(
                    "Service must be completed."
                )

            if self.total_amount != self.booking.booked_price:
                raise ValidationError(
                    "Invoice amount must match booking amount."
                )

            if not self.booking.payments.filter(
                status="success",
                amount=self.total_amount
            ).exists():
                raise ValidationError(
                    "Successful payment is required."
                )

    def __str__(self):
        return f"INV-{self.invoice_number}"