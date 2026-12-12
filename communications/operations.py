from django.core.exceptions import (
    PermissionDenied,
    ValidationError
)

from django.db import transaction
from django.utils import timezone

from accounts.models import User
from garages.models import Garage

from bookings.models import (
    Booking,
    ServiceStatusHistory
)

from notifications.models import Notification

from .models import Message

from .access import (
    can_manage_status,
    can_send_message
)

from .events import publish_booking_update


# =========================================
# SERVICE STATUS MANAGEMENT
# =========================================

@transaction.atomic
def update_service_status(
    actor,
    booking_id,
    new_status,
    remarks=""
):

    actor = User.objects.get(pk=actor.pk)

    original = Booking.objects.select_related(
        "service"
    ).filter(
        pk=booking_id
    ).first()

    if original is None:

        raise ValidationError(
            "Booking not found."
        )

    # Use the same garage-first locking policy
    # as the Step 9 booking operations.

    garage = Garage.objects.select_for_update().get(
        pk=original.service.garage_id
    )

    booking = Booking.objects.select_for_update().get(
        pk=booking_id
    )

    if not can_manage_status(actor, booking):

        raise PermissionDenied

    allowed_transitions = {

        Booking.Status.CONFIRMED:
            Booking.Status.IN_PROGRESS,

        Booking.Status.IN_PROGRESS:
            Booking.Status.COMPLETED

    }

    if allowed_transitions.get(
        booking.status
    ) != new_status:

        raise ValidationError(
            "This service status transition is not allowed."
        )

    if new_status == Booking.Status.IN_PROGRESS:

        if booking.slot.start_time > timezone.now():

            raise ValidationError(
                "The service cannot start before "
                "the scheduled appointment time."
            )

    remarks = remarks.strip()

    if len(remarks) > 250:

        raise ValidationError(
            "Remarks cannot exceed 250 characters."
        )

    old_status = booking.status

    booking.status = new_status

    booking.save(
        update_fields=[
            "status",
            "updated_at"
        ]
    )

    ServiceStatusHistory.objects.create(

        booking=booking,

        old_status=old_status,

        new_status=new_status,

        updated_by=actor,

        remarks=remarks

    )

    status_label = booking.get_status_display()

    recipients = {
        booking.customer_id,
        garage.provider_id
    }

    Notification.objects.bulk_create([

        Notification(

            user_id=user_id,

            booking=booking,

            notification_type="service",

            title=f"Service {status_label}",

            message=(
                f"Your booking for {booking.service_name} "
                f"is now {status_label}. "
                f"Reference: {booking.reference}"
            )

        )

        for user_id in recipients

    ])

    publish_booking_update(booking.pk)

    return booking


# =========================================
# SECURE CUSTOMER-PROVIDER CHAT
# =========================================

@transaction.atomic
def send_booking_message(
    actor,
    booking_id,
    message_text
):

    actor = User.objects.get(pk=actor.pk)

    booking = Booking.objects.select_for_update().get(
        pk=booking_id
    )

    if not can_send_message(actor, booking):

        raise PermissionDenied

    message_text = message_text.strip()

    if not message_text:

        raise ValidationError(
            "Message cannot be empty."
        )

    if len(message_text) > 2000:

        raise ValidationError(
            "Message cannot exceed 2000 characters."
        )

    message = Message(

        booking=booking,

        sender=actor,

        message=message_text

    )

    message.full_clean()

    message.save()

    if actor.pk == booking.customer_id:

        recipient_id = (
            booking.service.garage.provider_id
        )

    else:

        recipient_id = booking.customer_id

    Notification.objects.create(

        user_id=recipient_id,

        booking=booking,

        notification_type="message",

        title="New Booking Message",

        message=(
            f"You have a new message regarding "
            f"{booking.service_name}. "
            f"Reference: {booking.reference}"
        )

    )

    publish_booking_update(booking.pk)

    return message