from django.contrib.admin.models import LogEntry, CHANGE
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from bookings.models import Booking
from garages.models import Garage
from .access import is_admin

@transaction.atomic
def change_account(actor, pk, action, reason):
    User = get_user_model()
    actor = User.objects.get(pk=actor.pk)
    if not is_admin(actor) or not actor.has_perms(('accounts.view_user','accounts.change_user')):
        raise PermissionDenied
    target = User.objects.select_for_update().filter(pk=pk, role__in=['customer','service_provider'],
                                                     is_staff=False,is_superuser=False).first()
    if target is None or target.pk == actor.pk:
        raise PermissionDenied
    reason = reason.strip()
    if action not in ('activate','deactivate') or not 5 <= len(reason) <= 250:
        raise ValidationError('Select a valid action and provide a reason (5–250 characters).')
    active = action == 'activate'
    if target.is_active == active:
        return False
    if not active:
        owned = Booking.objects.filter(customer=target) if target.role=='customer' else Booking.objects.filter(service__garage__provider=target)
        if owned.filter(status__in=[Booking.Status.CONFIRMED, Booking.Status.IN_PROGRESS]).exists():
            raise ValidationError('Resolve confirmed and ongoing bookings before deactivation.')
        if target.role == 'service_provider' and Garage.objects.filter(provider=target,is_active=True).exists():
            raise ValidationError('Deactivate this provider’s active garages first.')
    target.is_active = active
    target.save(update_fields=['is_active', 'updated_at'])
    LogEntry.objects.create(user=actor, content_type=ContentType.objects.get_for_model(User),
        object_id=str(target.pk), object_repr=str(target)[:200], action_flag=CHANGE,
        change_message=f'Account {action}: {reason}')
    return True
