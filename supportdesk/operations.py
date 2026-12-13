from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from bookings.models import Booking
from notifications.models import Notification
from support.models import Dispute
from .access import is_requester, is_admin, admins, own_bookings
from .models import SupportCase, SupportMessage, SupportHistory

ACTIVE = ('open', 'under_review')
TRANSITIONS = {
    'open': ('under_review',),
    'under_review': ('resolved',),
    'resolved': ('closed', 'under_review'),
    'closed': (),
}


def fresh_user(actor):
    if not actor.is_authenticated:
        raise PermissionDenied
    user = get_user_model().objects.filter(pk=actor.pk, is_active=True).first()
    if user is None:
        raise PermissionDenied
    return user


def text_value(value, limit, required=True):
    if not isinstance(value, str):
        raise ValidationError('Invalid text value.')
    value = value.strip()
    if (required and not value) or len(value) > limit:
        raise ValidationError(f'Enter valid text of up to {limit} characters.')
    return value


def notify(case, recipients, title, text):
    ids = {u.pk for u in recipients if u and u.is_active}
    Notification.objects.bulk_create([
        Notification(user_id=pk, booking=case.booking, notification_type='support',
                     title=title, message=f'{case.reference}: {text}') for pk in ids
    ])


def log(case, actor, action, old='', new='', details=''):
    return SupportHistory.objects.create(case=case, actor=actor, action=action,
                                         old_status=old, new_status=new, details=details)


def current_case(case_id):
    # Booking-first locking also protects notification foreign-key checks.
    original = SupportCase.objects.select_related('dispute').get(pk=case_id)
    if original.dispute_id:
        Booking.objects.select_for_update().get(pk=original.dispute.booking_id)
    # Do not lock nullable OUTER JOIN rows on PostgreSQL.
    case = SupportCase.objects.select_for_update().get(pk=case_id)
    if case.dispute_id:
        case.dispute = Dispute.objects.select_for_update().get(pk=case.dispute_id)
    return case


def can_read(actor, case):
    return is_admin(actor) or (is_requester(actor) and case.record.raised_by_id == actor.pk)


def save_record(case):
    record = case.record
    record.full_clean()
    record.save()


def alert_admins(case):
    assigned = case.record.assigned_admin
    if assigned and is_admin(assigned, write=True):
        return [assigned]
    return admins()


@transaction.atomic
def create_case(actor, booking_id, category, subject, description):
    actor = fresh_user(actor)
    if not is_requester(actor):
        raise PermissionDenied
    subject = text_value(subject, 200)
    description = text_value(description, 4000)
    if category not in dict(Dispute.Category.choices):
        raise ValidationError('Invalid complaint category.')
    if booking_id is None:
        if category != 'other':
            raise ValidationError('Select a booking for this complaint category.')
        case = SupportCase.objects.create(raised_by=actor, subject=subject, description=description,
                                          category=category, status='open')
    else:
        # Serialize duplicate checks even if two browser requests arrive together.
        booking = Booking.objects.select_for_update().filter(pk=booking_id).first()
        if booking is None or not own_bookings(actor).filter(pk=booking_id).exists():
            raise PermissionDenied
        if Dispute.objects.filter(booking=booking, raised_by=actor, category=category,
                                  status__in=ACTIVE).exists():
            raise ValidationError('You already have an open dispute for this booking and category.')
        dispute = Dispute(booking=booking, raised_by=actor, category=category,
                          subject=subject, description=description, status='open')
        dispute.full_clean()
        dispute.save()
        case = SupportCase.objects.create(dispute=dispute)
    log(case, actor, 'Ticket created', new='open')
    notify(case, [actor], 'Support ticket created', 'Your request has been received.')
    notify(case, admins(), 'New support ticket', 'A new request is awaiting review.')
    return case


@transaction.atomic
def reply(actor, case_id, body):
    actor = fresh_user(actor)
    case = current_case(case_id)
    if not can_read(actor, case) or (not is_requester(actor) and not is_admin(actor, write=True)):
        raise PermissionDenied
    if case.record.status not in ACTIVE:
        raise ValidationError('This conversation is read-only. Contact support with a new ticket if necessary.')
    body = text_value(body, 2000)
    message = SupportMessage.objects.create(case=case, sender=actor, body=body)
    recipients = [case.record.raised_by] if is_admin(actor, write=True) else alert_admins(case)
    notify(case, recipients, 'Support ticket reply', 'A new reply is available in your support ticket.')
    return message


@transaction.atomic
def assign(actor, case_id, assigned_id, priority):
    actor = fresh_user(actor)
    if not is_admin(actor, write=True):
        raise PermissionDenied
    case = current_case(case_id)
    record = case.record
    if record.status == 'closed':
        raise ValidationError('Closed tickets cannot be reassigned.')
    if record.status == 'under_review' and assigned_id is None:
        raise ValidationError('A ticket under review must have an assigned administrator.')
    if priority not in SupportCase.Priority.values:
        raise ValidationError('Invalid priority.')
    assignee = None
    if assigned_id is not None:
        assignee = get_user_model().objects.filter(pk=assigned_id).first()
        if not assignee or not is_admin(assignee, write=True):
            raise ValidationError('Select an active authorized administrator.')
    if record.assigned_admin_id == assigned_id and case.priority == priority:
        return case
    previous = record.assigned_admin
    old_priority = case.priority
    record.assigned_admin = assignee
    case.priority = priority
    # General tickets share the same record, so save once.
    save_record(case)
    if case.dispute_id:
        case.save(update_fields=['priority', 'updated_at'])
    log(case, actor, 'Assignment / priority changed', old=record.status, new=record.status,
        details=f'Assigned: {previous.username if previous else "Unassigned"} → '
                f'{assignee.username if assignee else "Unassigned"}; Priority: {old_priority} → {priority}')
    notify(case, [record.raised_by, assignee, previous], 'Support assignment updated',
           f'Ticket assignment or priority has changed (priority: {priority}).')
    return case


@transaction.atomic
def change_status(actor, case_id, new_status, remarks=''):
    actor = fresh_user(actor)
    if not is_admin(actor, write=True):
        raise PermissionDenied
    case = current_case(case_id)
    record = case.record
    old = record.status
    if new_status not in TRANSITIONS.get(old, ()):
        raise ValidationError('This status transition is not allowed.')
    remarks = text_value(remarks, 2000, required=new_status in ('resolved', 'closed') or old == 'resolved')
    if new_status == 'under_review':
        if not record.assigned_admin or not is_admin(record.assigned_admin, write=True):
            raise ValidationError('Assign an active authorized administrator before starting review.')
        if case.dispute_id and Dispute.objects.filter(booking_id=record.booking_id, raised_by_id=record.raised_by_id,
                category=record.category, status__in=ACTIVE).exclude(pk=record.pk).exists():
            raise ValidationError('Another open dispute already exists for this booking and category.')
        record.resolution = ''
        record.resolved_at = None
    elif new_status == 'resolved':
        record.resolution = remarks
        record.resolved_at = timezone.now()
    # Closing retains the resolution and original resolved_at.
    record.status = new_status
    save_record(case)
    if case.dispute_id:
        case.save(update_fields=['updated_at'])
    log(case, actor, 'Status changed', old, new_status, remarks)
    notify(case, [record.raised_by, record.assigned_admin], 'Support status updated',
           f'Ticket status: {record.get_status_display()}. Open Support to see details.')
    return case
