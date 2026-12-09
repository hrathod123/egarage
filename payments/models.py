from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError


class Payment(models.Model):

    class Method(models.TextChoices):
        UPI = "upi", "UPI"
        CREDIT_CARD = "credit_card", "Credit Card"
        DEBIT_CARD = "debit_card", "Debit Card"
        WALLET = "wallet", "Wallet"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Successful"
        FAILED = "failed", "Failed"

    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.PROTECT,
        related_name="payments"
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    currency = models.CharField(
        max_length=3,
        default="INR"
    )

    payment_method = models.CharField(
        max_length=20,
        choices=Method.choices,
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True
    )

    razorpay_order_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True
    )

    razorpay_payment_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True
    )

    paid_at = models.DateTimeField(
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

        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="payment_positive_amount"
            ),
            models.UniqueConstraint(
                fields=["booking"],
                condition=Q(status="success"),
                name="one_successful_payment_per_booking"
            )
        ]

    def clean(self):

        if self.booking_id:

            if self.amount != self.booking.booked_price:
                raise ValidationError(
                    "Payment amount must match booking amount."
                )

            if self.status == self.Status.SUCCESS:

                if self.booking.status != "completed":
                    raise ValidationError(
                        "Service must be completed before payment."
                    )

                if not all([
                    self.razorpay_order_id,
                    self.razorpay_payment_id,
                    self.payment_method,
                    self.paid_at
                ]):
                    raise ValidationError(
                        "Successful payment details are incomplete."
                    )

    def __str__(self):
        return f"Payment {self.pk} - {self.status}"