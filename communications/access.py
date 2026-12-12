from accounts.models import User

from bookings.models import Booking
from bookings.selectors import user_booking_records


def accessible_bookings(user):

    if (
        not user.is_authenticated
        or not user.is_active
    ):

        return Booking.objects.none()

    return user_booking_records(user)


def is_participant(user, booking):

    if not user.is_authenticated or not user.is_active:

        return False

    return (

        (
            user.role == User.Role.CUSTOMER
            and booking.customer_id == user.pk
        )

        or

        (
            user.role == User.Role.SERVICE_PROVIDER
            and booking.service.garage.provider_id == user.pk
        )

    )


def can_send_message(user, booking):

    return (

        is_participant(user, booking)

        and booking.status in {
            Booking.Status.CONFIRMED,
            Booking.Status.IN_PROGRESS
        }

    )


def can_manage_status(user, booking):

    return (

        user.is_authenticated

        and user.is_active

        and user.role == User.Role.SERVICE_PROVIDER

        and booking.service.garage.provider_id == user.pk

    )