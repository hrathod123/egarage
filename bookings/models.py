import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.db.models import Q, F
from django.core.exceptions import ValidationError


class TimeSlot(models.Model):

    garage = models.ForeignKey(
        "garages.Garage",
        on_delete=models.PROTECT,
        related_name="time_slots"
    )

    start_time = models.DateTimeField()

    end_time = models.DateTimeField()

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["start_time"]

        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="slot_valid_time_range"
            ),
            models.UniqueConstraint(
                fields=["garage", "start_time"],
                name="unique_garage_slot_start"
            )
        ]

    def __str__(self):
        return f"{self.garage.name} - {self.start_time}"


class Booking(models.Model):

    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bookings"
    )

    vehicle = models.ForeignKey(
        "vehicles.Vehicle",
        on_delete=models.PROTECT,
        related_name="bookings"
    )

    service = models.ForeignKey(
        "services.Service",
        on_delete=models.PROTECT,
        related_name="bookings"
    )

    slot = models.ForeignKey(
        TimeSlot,
        on_delete=models.PROTECT,
        related_name="bookings"
    )

    service_name = models.CharField(max_length=150)

    booked_price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CONFIRMED,
        db_index=True
    )

    customer_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["slot"],
                condition=~Q(status="cancelled"),
                name="unique_active_booking_per_slot"
            ),
            models.CheckConstraint(
                condition=Q(booked_price__gt=0),
                name="booking_positive_price"
            )
        ]

    def clean(self):

        if (
            self.customer_id
            and self.customer.role != "customer"
        ):
            raise ValidationError(
                "Only customers can book services."
            )

        if self.vehicle_id and self.customer_id:
            if self.vehicle.owner_id != self.customer_id:
                raise ValidationError(
                    "Selected vehicle does not belong to customer."
                )

        if self.vehicle_id and self.service_id:
            if (
                self.vehicle.vehicle_type
                != self.service.vehicle_type
            ):
                raise ValidationError(
                    "Service is not available for this vehicle type."
                )

        if self.service_id and self.slot_id:

            if self.service.garage_id != self.slot.garage_id:
                raise ValidationError(
                    "Service and slot must belong to the same garage."
                )

            duration = (
                self.slot.end_time - self.slot.start_time
            )

            if duration < timedelta(
                minutes=self.service.estimated_duration
            ):
                raise ValidationError(
                    "Selected time slot is too short."
                )

    def __str__(self):
        return f"Booking {self.reference}"


class ServiceStatusHistory(models.Model):

    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="status_history"
    )

    old_status = models.CharField(
        max_length=20,
        choices=Booking.Status.choices,
        blank=True
    )

    new_status = models.CharField(
        max_length=20,
        choices=Booking.Status.choices
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="service_status_updates"
    )

    remarks = models.TextField(blank=True)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return (
            f"{self.booking_id} - "
            f"{self.get_new_status_display()}"
        )