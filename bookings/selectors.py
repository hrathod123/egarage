from datetime import timedelta

from django.db.models import Exists, OuterRef, Q, F
from django.utils import timezone

from .models import Booking, TimeSlot


ACTIVE_STATUSES = (
    Booking.Status.CONFIRMED,
    Booking.Status.IN_PROGRESS,
)

# Completed appointments also retain their original
# reservation until the appointment interval has ended.

RESERVED_STATUSES = (
    *ACTIVE_STATUSES,
    Booking.Status.COMPLETED,
)


def reserved_bookings():
    return Booking.objects.filter(
        status__in=RESERVED_STATUSES
    )


def available_slots(service, day):

    overlapping_bookings = reserved_bookings().filter(
        slot__garage_id=OuterRef("garage_id"),
        slot__start_time__lt=OuterRef("end_time"),
        slot__end_time__gt=OuterRef("start_time")
    )

    return TimeSlot.objects.filter(
        garage_id=service.garage_id,
        is_active=True,
        start_time__gt=timezone.now(),
        start_time__date=day,
        end_time__gte=(
            F("start_time") +
            timedelta(minutes=service.estimated_duration)
        )
    ).annotate(
        reserved=Exists(overlapping_bookings)
    ).filter(
        reserved=False
    ).order_by("start_time", "pk")


def booking_records():

    return Booking.objects.select_related(
        "customer",
        "vehicle",
        "service",
        "service__garage",
        "slot"
    ).order_by("-created_at", "-pk")


def user_booking_records(user):

    records = booking_records()

    if user.role == "customer":
        return records.filter(customer=user)

    if user.role == "service_provider":
        return records.filter(
            service__garage__provider=user
        )

    if (
        user.role == "admin"
        and user.is_staff
        and user.has_perm("bookings.view_booking")
    ):
        return records

    return records.none()