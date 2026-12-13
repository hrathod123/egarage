from django.contrib.auth import get_user_model
from django.db.models import Q
from bookings.models import Booking
from .models import SupportCase


def is_requester(user):
    return user.is_authenticated and user.is_active and user.role in ('customer', 'service_provider')


def is_admin(user, write=False):
    return (user.is_authenticated and user.is_active and user.is_staff and user.role == 'admin'
            and user.has_perm('support.view_dispute')
            and (not write or user.has_perm('support.change_dispute')))


def admins(write=True):
    return [u for u in get_user_model().objects.filter(role='admin', is_active=True, is_staff=True)
            if is_admin(u, write)]


def own_bookings(user):
    if not is_requester(user):
        return Booking.objects.none()
    if user.role == 'customer':
        return Booking.objects.filter(customer=user)
    return Booking.objects.filter(service__garage__provider=user)


def cases_for(user):
    qs = SupportCase.objects.select_related('dispute__booking', 'dispute__raised_by',
        'dispute__assigned_admin', 'raised_by', 'assigned_admin')
    if is_admin(user):
        return qs
    if is_requester(user):
        return qs.filter(Q(raised_by=user, dispute__isnull=True) | Q(dispute__raised_by=user))
    return qs.none()


def status_filter(value):
    return Q(dispute__status=value) | Q(dispute__isnull=True, status=value)


def assigned_filter(user):
    return Q(dispute__assigned_admin=user) | Q(dispute__isnull=True, assigned_admin=user)
