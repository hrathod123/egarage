from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from support.models import Dispute
from .access import is_requester, is_admin, cases_for, own_bookings, status_filter, assigned_filter
from .forms import CreateTicketForm, ReplyForm, AssignmentForm, StatusForm
from .models import SupportCase
from .operations import create_case, reply, assign, change_status, ACTIVE, TRANSITIONS


def check_access(user):
    if not (is_requester(user) or is_admin(user)):
        raise PermissionDenied


def page_case(request, pk):
    check_access(request.user)
    return get_object_or_404(cases_for(request.user), pk=pk)


@login_required
@never_cache
@require_safe
def ticket_list(request):
    check_access(request.user)
    admin = is_admin(request.user)
    base = cases_for(request.user)
    counts = [(label, base.filter(status_filter(value)).count()) for value, label in Dispute.Status.choices]
    status = request.GET.get('status', '')
    priority = request.GET.get('priority', '')
    assigned = request.GET.get('assigned', '')
    query = request.GET.get('q', '').strip()[:200]
    qs = base
    if status in dict(Dispute.Status.choices):
        qs = qs.filter(status_filter(status))
    else:
        status = ''
    if priority in SupportCase.Priority.values:
        qs = qs.filter(priority=priority)
    else:
        priority = ''
    if admin and assigned == 'mine':
        qs = qs.filter(assigned_filter(request.user))
    elif admin and assigned == 'unassigned':
        qs = qs.filter(Q(dispute__isnull=True, assigned_admin__isnull=True) |
                       Q(dispute__isnull=False, dispute__assigned_admin__isnull=True))
    else:
        assigned = ''
    if query:
        search = Q(subject__icontains=query, dispute__isnull=True) | Q(dispute__subject__icontains=query)
        if query.upper().startswith('SUP-') and query[4:].isascii() and query[4:].isdigit() and len(query[4:]) <= 12:
            search |= Q(pk=int(query[4:]))
        qs = qs.filter(search)
    page = Paginator(qs, 12).get_page(request.GET.get('page'))
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'supportdesk/list.html', {'page': page, 'counts': counts, 'admin_mode': admin,
        'status_choices': Dispute.Status.choices, 'priority_choices': SupportCase.Priority.choices,
        'status': status, 'priority': priority, 'assigned': assigned, 'q': query, 'params': params.urlencode()})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def ticket_create(request):
    if not is_requester(request.user):
        raise PermissionDenied
    initial = {'category': 'other'}
    if request.method == 'GET' and request.GET.get('booking'):
        raw = request.GET['booking']
        if not raw.isascii() or not raw.isdigit() or len(raw) > 12:
            from django.http import Http404
            raise Http404
        initial['booking'] = get_object_or_404(own_bookings(request.user), pk=int(raw))
        initial['category'] = 'service'
    form = CreateTicketForm(request.user, request.POST if request.method == 'POST' else None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        try:
            case = create_case(request.user, data['booking'].pk if data['booking'] else None,
                               data['category'], data['subject'], data['description'])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, 'Support ticket created successfully.')
            return redirect('supportdesk:detail', pk=case.pk)
    return render(request, 'supportdesk/create.html', {'form': form})


@login_required
@never_cache
@require_safe
def ticket_detail(request, pk):
    case = page_case(request, pk)
    record = case.record
    write = is_admin(request.user, write=True)
    active = record.status in ACTIVE
    reply_page = Paginator(case.messages.select_related('sender'), 30).get_page(request.GET.get('chat_page'))
    # Default to the most recent conversation page.
    if not request.GET.get('chat_page'):
        reply_page = reply_page.paginator.page(reply_page.paginator.num_pages)
    history_page = Paginator(case.history.select_related('actor').order_by('-created_at', '-pk'), 30).get_page(request.GET.get('history_page'))
    assignment_form = AssignmentForm(initial={'assigned_admin': record.assigned_admin_id, 'priority': case.priority}) if write and record.status != 'closed' else None
    status_form = None
    if write and TRANSITIONS.get(record.status):
        status_form = StatusForm()
        status_form.fields['status'].choices = [(v, l) for v, l in Dispute.Status.choices if v in TRANSITIONS[record.status]]
    return render(request, 'supportdesk/detail.html', {'case': case, 'record': record, 'admin_mode': is_admin(request.user),
        'reply_page': reply_page, 'history_page': history_page,
        'reply_form': ReplyForm() if active and (write or is_requester(request.user)) else None,
        'assignment_form': assignment_form, 'status_form': status_form})


def error_messages(request, form):
    for errors in form.errors.values():
        for error in errors:
            messages.error(request, error)


def validation_messages(request, exc):
    for error in exc.messages:
        messages.error(request, error)


@login_required
@never_cache
@require_POST
def ticket_reply(request, pk):
    page_case(request, pk)
    if not (is_requester(request.user) or is_admin(request.user, write=True)):
        raise PermissionDenied
    form = ReplyForm(request.POST)
    if form.is_valid():
        try:
            reply(request.user, pk, form.cleaned_data['body'])
        except ValidationError as exc:
            validation_messages(request, exc)
        else:
            messages.success(request, 'Reply sent successfully.')
    else:
        error_messages(request, form)
    return redirect('supportdesk:detail', pk=pk)


@login_required
@never_cache
@require_POST
def ticket_assign(request, pk):
    if not is_admin(request.user, write=True):
        raise PermissionDenied
    page_case(request, pk)
    form = AssignmentForm(request.POST)
    if form.is_valid():
        user = form.cleaned_data['assigned_admin']
        try:
            assign(request.user, pk, user.pk if user else None, form.cleaned_data['priority'])
        except ValidationError as exc:
            validation_messages(request, exc)
        else:
            messages.success(request, 'Assignment and priority saved.')
    else:
        error_messages(request, form)
    return redirect('supportdesk:detail', pk=pk)


@login_required
@never_cache
@require_POST
def ticket_status(request, pk):
    if not is_admin(request.user, write=True):
        raise PermissionDenied
    page_case(request, pk)
    form = StatusForm(request.POST)
    if form.is_valid():
        try:
            change_status(request.user, pk, form.cleaned_data['status'], form.cleaned_data['remarks'])
        except ValidationError as exc:
            validation_messages(request, exc)
        else:
            messages.success(request, 'Support ticket status updated.')
    else:
        error_messages(request, form)
    return redirect('supportdesk:detail', pk=pk)
