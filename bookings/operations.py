from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from garages.models import Garage
from services.models import Service, ServiceCategory
from vehicles.models import Vehicle
from notifications.models import Notification

from .models import (
    Booking,
    TimeSlot,
    ServiceStatusHistory
)

from .selectors import reserved_bookings


# =========================================
# NOTIFICATIONS
# =========================================

def notify_booking(booking, title, message):

    recipients = {
        booking.customer_id,
        booking.service.garage.provider_id
    }

    Notification.objects.bulk_create([
        Notification(
            user_id=user_id,
            booking=booking,
            notification_type="booking",
            title=title,
            message=message
        )
        for user_id in recipients
    ])


# =========================================
# TIME SLOT CREATION
# =========================================

@transaction.atomic
def create_time_slot(provider, garage_id, start, end):

    garage = Garage.objects.select_for_update().filter(
        pk=garage_id,
        provider=provider,
        is_active=True,
        is_approved=True
    ).first()

    if (
        garage is None
        or provider.role != User.Role.SERVICE_PROVIDER
        or not provider.is_active
    ):
        raise ValidationError(
            "Select an approved garage that you own."
        )

    if start <= timezone.now():
        raise ValidationError(
            "Appointment must start in the future."
        )

    if end <= start:
        raise ValidationError(
            "End time must be after start time."
        )

    # The existing database has a unique garage/start rule.

    if TimeSlot.objects.filter(
        garage=garage,
        start_time=start
    ).exists():
        raise ValidationError(
            "A slot with this start time already exists. "
            "Use the existing slot instead."
        )

    overlapping_slots = TimeSlot.objects.filter(
        garage=garage,
        is_active=True,
        start_time__lt=end,
        end_time__gt=start
    ).exists()

    overlapping_bookings = reserved_bookings().filter(
        slot__garage=garage,
        slot__start_time__lt=end,
        slot__end_time__gt=start
    ).exists()

    if overlapping_slots or overlapping_bookings:
        raise ValidationError(
            "This time overlaps an existing appointment slot."
        )

    slot = TimeSlot(
        garage=garage,
        start_time=start,
        end_time=end,
        is_active=True
    )

    slot.full_clean()
    slot.save()

    return slot


# =========================================
# SLOT AVAILABILITY MANAGEMENT
# =========================================

@transaction.atomic
def change_slot_status(provider, slot_id, activate):

    original = TimeSlot.objects.filter(
        pk=slot_id,
        garage__provider=provider
    ).first()

    if (
        original is None
        or provider.role != User.Role.SERVICE_PROVIDER
        or not provider.is_active
    ):
        raise ValidationError("Time slot is unavailable.")

    garage = Garage.objects.select_for_update().get(
        pk=original.garage_id
    )

    if garage.provider_id != provider.pk:
        raise ValidationError("Invalid garage owner.")

    slot = TimeSlot.objects.select_for_update().get(
        pk=slot_id,
        garage=garage
    )

    if slot.start_time <= timezone.now():
        raise ValidationError(
            "Past or started appointments cannot be changed."
        )

    if slot.is_active == activate:
        return slot

    reserved = reserved_bookings().filter(
        slot__garage=garage,
        slot__start_time__lt=slot.end_time,
        slot__end_time__gt=slot.start_time
    ).exists()

    if reserved:
        raise ValidationError(
            "A reserved appointment cannot be changed."
        )

    if activate:

        if not garage.is_active or not garage.is_approved:
            raise ValidationError(
                "Garage must be active and approved."
            )

        overlap = TimeSlot.objects.filter(
            garage=garage,
            is_active=True,
            start_time__lt=slot.end_time,
            end_time__gt=slot.start_time
        ).exclude(pk=slot.pk).exists()

        if overlap:
            raise ValidationError(
                "This slot overlaps another active slot."
            )

    slot.is_active = activate
    slot.save(update_fields=["is_active"])

    return slot


# =========================================
# CUSTOMER BOOKING
# =========================================

@transaction.atomic
def create_booking(
    customer,
    service_id,
    vehicle_id,
    slot_id,
    day,
    expected_price,
    expected_duration
):

    if (
        customer.role != User.Role.CUSTOMER
        or not customer.is_active
    ):
        raise ValidationError(
            "Only active customers can book services."
        )

    original = Service.objects.filter(
        pk=service_id
    ).first()

    if original is None:
        raise ValidationError("Service is unavailable.")

    # Follow the same locking order used by Step 7.
    # Garage -> Service -> Category -> Vehicle -> Slot

    garage = Garage.objects.select_for_update().get(
        pk=original.garage_id
    )

    service = Service.objects.select_for_update().get(
        pk=service_id,
        garage=garage
    )

    category = ServiceCategory.objects.select_for_update().get(
        pk=service.category_id
    )

    vehicle = Vehicle.objects.select_for_update().filter(
        pk=vehicle_id,
        owner=customer,
        is_active=True
    ).first()

    slot = TimeSlot.objects.select_for_update().filter(
        pk=slot_id,
        garage=garage
    ).first()

    # Recheck all availability rules inside the transaction.

    if not (
        garage.is_active
        and garage.is_approved
        and garage.provider.is_active
        and garage.provider.role == User.Role.SERVICE_PROVIDER
        and service.is_active
        and category.is_active
    ):
        raise ValidationError(
            "This service is no longer available."
        )

    if vehicle is None:
        raise ValidationError(
            "Select an active vehicle that you own."
        )

    if vehicle.vehicle_type != service.vehicle_type:
        raise ValidationError(
            "Vehicle type does not match this service."
        )

    if (
        slot is None
        or not slot.is_active
        or slot.start_time <= timezone.now()
    ):
        raise ValidationError(
            "The selected appointment is no longer available."
        )

    if timezone.localtime(slot.start_time).date() != day:
        raise ValidationError(
            "The selected slot does not match your appointment date."
        )

    duration = (
        slot.end_time - slot.start_time
    ).total_seconds() / 60

    if duration < service.estimated_duration:
        raise ValidationError(
            "This time slot is too short for the service."
        )

    if (
        service.price != Decimal(expected_price)
        or service.estimated_duration != expected_duration
    ):
        raise ValidationError(
            "Service price or duration has changed. "
            "Review the updated details before booking."
        )

    # Prevent the same garage from being booked twice,
    # including overlapping legacy slots.

    garage_conflict = reserved_bookings().filter(
        slot__garage=garage,
        slot__start_time__lt=slot.end_time,
        slot__end_time__gt=slot.start_time
    ).exists()

    if garage_conflict:
        raise ValidationError(
            "This time slot has already been booked. "
            "Please select another time."
        )

    # Prevent a vehicle from having overlapping appointments
    # even at two different garages.

    vehicle_conflict = reserved_bookings().filter(
        vehicle=vehicle,
        slot__start_time__lt=slot.end_time,
        slot__end_time__gt=slot.start_time
    ).exists()

    if vehicle_conflict:
        raise ValidationError(
            "Your vehicle already has an overlapping appointment."
        )

    booking = Booking(
        customer=customer,
        vehicle=vehicle,
        service=service,
        slot=slot,
        service_name=service.name,
        booked_price=service.price,
        status=Booking.Status.CONFIRMED
    )

    # UUID reference is generated by the existing model.

    booking.full_clean()
    booking.save()

    notify_booking(
        booking,
        "Booking Confirmed",
        f"Booking {booking.reference} for "
        f"{booking.service_name} has been confirmed."
    )

    return booking


# =========================================
# BOOKING CANCELLATION
# =========================================

@transaction.atomic
def cancel_booking(actor, booking_id, reason):

    original = Booking.objects.select_related(
        "service"
    ).filter(pk=booking_id).first()

    if original is None:
        raise ValidationError("Booking is unavailable.")

    garage = Garage.objects.select_for_update().get(
        pk=original.service.garage_id
    )

    Vehicle.objects.select_for_update().get(
        pk=original.vehicle_id
    )

    booking = Booking.objects.select_for_update().get(
        pk=booking_id
    )

    authorized = (
        actor.role == User.Role.CUSTOMER
        and booking.customer_id == actor.pk
    ) or (
        actor.role == User.Role.SERVICE_PROVIDER
        and garage.provider_id == actor.pk
    )

    if not authorized or not actor.is_active:
        raise ValidationError(
            "You cannot cancel this booking."
        )

    if booking.status != Booking.Status.CONFIRMED:
        raise ValidationError(
            "Only confirmed bookings can be cancelled."
        )

    if booking.slot.start_time <= timezone.now():
        raise ValidationError(
            "An appointment cannot be cancelled after it starts."
        )

    old_status = booking.status
    booking.status = Booking.Status.CANCELLED

    booking.save(update_fields=["status", "updated_at"])

    ServiceStatusHistory.objects.create(
        booking=booking,
        old_status=old_status,
        new_status=booking.status,
        updated_by=actor,
        remarks=reason
    )

    notify_booking(
        booking,
        "Booking Cancelled",
        f"Booking {booking.reference} has been cancelled."
    )

    return booking