"""All mutations go through permission checks and PostgreSQL row locks."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from accounts.models import User
from bookings.models import Booking
from notifications.models import Notification
from .models import Review


def active_role(user, role):
    return user.is_authenticated and user.is_active and user.role == role


def may_moderate(user):
    return (active_role(user, User.Role.ADMIN) and user.is_staff
            and user.has_perms(['reviews.view_review', 'reviews.change_review']))


def notify(user_id, booking, title, message):
    # Existing Notification.Type.SYSTEM: no new choice or migration required.
    Notification.objects.create(user_id=user_id, booking=booking,
                                notification_type='system', title=title, message=message)


def locked_booking(booking_id):
    return Booking.objects.select_for_update().get(pk=booking_id)


def customer_booking(user, booking):
    if not active_role(user, User.Role.CUSTOMER) or booking.customer_id != user.pk:
        raise PermissionDenied
    if booking.status != Booking.Status.COMPLETED:
        raise ValidationError('Only completed bookings can be reviewed.')


def validate_text(text, required=False):
    text = text.strip()
    if len(text) > 1000 or (required and not text):
        raise ValidationError('Enter valid text of up to 1000 characters.')
    return text


@transaction.atomic
def save_review(actor, booking_id, rating, comment, *, editing=False):
    booking = locked_booking(booking_id)
    customer_booking(actor, booking)
    if type(rating) is not int or not 1 <= rating <= 5:
        raise ValidationError('Select a rating between 1 and 5.')
    comment = validate_text(comment)
    review = Review.objects.select_for_update().filter(booking=booking).first()
    if editing and review is None:
        raise ValidationError('Review no longer exists. Reload the page.')
    if not editing and review is not None:
        raise ValidationError('This booking already has a review. Edit the existing review instead.')
    created = review is None
    if created:
        review = Review(booking=booking, is_visible=True)
    elif review.rating == rating and review.comment == comment:
        return review
    else:
        # An old reply must not be attached to changed customer feedback.
        review.provider_response = ''
        review.responded_at = None
    review.rating = rating
    review.comment = comment
    review.full_clean()
    review.save()
    notify(booking.service.garage.provider_id, booking,
           'New Customer Review' if created else 'Customer Review Updated',
           f'A customer submitted feedback for {booking.service_name}.'[:500])
    return review


@transaction.atomic
def delete_review(actor, booking_id):
    booking = locked_booking(booking_id)
    customer_booking(actor, booking)
    review = Review.objects.select_for_update().filter(booking=booking).first()
    if review is None:
        raise ValidationError('Review no longer exists.')
    if not review.is_visible:
        raise ValidationError('A moderated review cannot be deleted or recreated until an administrator restores it.')
    review.delete()
    notify(booking.service.garage.provider_id, booking, 'Customer Review Removed',
           f'A customer removed feedback for {booking.service_name}.'[:500])


@transaction.atomic
def save_response(actor, booking_id, response):
    booking = locked_booking(booking_id)
    if not active_role(actor, User.Role.SERVICE_PROVIDER) or booking.service.garage.provider_id != actor.pk:
        raise PermissionDenied
    if booking.status != Booking.Status.COMPLETED:
        raise ValidationError('Only completed bookings support reviews.')
    review = Review.objects.select_for_update().filter(booking=booking).first()
    if review is None or not review.is_visible:
        raise ValidationError('This review is unavailable for responses.')
    response = validate_text(response, required=True)
    if review.provider_response == response:
        return review
    review.provider_response = response
    review.responded_at = timezone.now()
    review.full_clean()
    review.save(update_fields=['provider_response', 'responded_at', 'updated_at'])
    notify(booking.customer_id, booking, 'Service Provider Response',
           f'Your service provider replied to your review for {booking.service_name}.'[:500])
    return review


@transaction.atomic
def moderate_review(actor, booking_id, action):
    if not may_moderate(actor):
        raise PermissionDenied
    if action not in ('hide', 'restore'):
        raise ValidationError('Invalid moderation action.')
    booking = locked_booking(booking_id)
    if booking.status != Booking.Status.COMPLETED:
        raise ValidationError('Only completed bookings support reviews.')
    review = Review.objects.select_for_update().filter(booking=booking).first()
    if review is None:
        raise ValidationError('Review no longer exists.')
    visible = action == 'restore'
    if review.is_visible == visible:
        return review
    review.is_visible = visible
    review.save(update_fields=['is_visible', 'updated_at'])
    for user_id in {booking.customer_id, booking.service.garage.provider_id}:
        notify(user_id, booking, 'Review Restored' if visible else 'Review Hidden',
               'A review has been restored to public visibility.' if visible else
               'A review has been hidden by an administrator. Contact support for clarification.')
    return review
