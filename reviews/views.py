from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe, require_POST, require_http_methods
from accounts.models import User
from bookings.models import Booking
from .forms import ReviewForm, ResponseForm, ModerationForm
from .operations import active_role, may_moderate, save_review, delete_review, save_response, moderate_review
from .selectors import (public_services, public_garages, public_reviews, review_records,
                        rating_summary, top_services, top_garages)


def customer_bookings(user):
    if not active_role(user, User.Role.CUSTOMER):
        raise PermissionDenied
    return Booking.objects.filter(customer=user, status=Booking.Status.COMPLETED).select_related(
        'service__garage', 'review').order_by('-created_at', '-pk')


def provider_reviews(user):
    if not active_role(user, User.Role.SERVICE_PROVIDER):
        raise PermissionDenied
    return review_records().filter(booking__service__garage__provider=user,
                                   booking__status=Booking.Status.COMPLETED)


def moderation_records(user):
    if not (active_role(user, User.Role.ADMIN) and user.is_staff and user.has_perm('reviews.view_review')):
        raise PermissionDenied
    return review_records().filter(booking__status=Booking.Status.COMPLETED)


def page(request, records):
    return Paginator(records, 12).get_page(request.GET.get('page'))


@login_required
@never_cache
@require_safe
def customer_list(request):
    return render(request, 'reviews/customer_list.html', {'page_obj': page(request, customer_bookings(request.user))})


@login_required
@never_cache
@require_http_methods(['GET', 'HEAD', 'POST'])
def write(request, pk):
    booking = get_object_or_404(customer_bookings(request.user), pk=pk)
    review = getattr(booking, 'review', None)
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        # The rendered form declares its intent, preventing a stale create form from overwriting a review.
        intent = request.POST.get('intent')
        valid = form.is_valid()
        if intent not in ('create', 'edit'):
            form.add_error(None, 'Invalid review action. Reload the page.')
        elif valid:
            try:
                save_review(request.user, booking.pk, form.cleaned_data['rating'],
                            form.cleaned_data['comment'], editing=(intent == 'edit'))
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(request, 'Your review has been saved.')
                return redirect('reviews:customer_list')
    else:
        form = ReviewForm(initial={'rating': review.rating, 'comment': review.comment} if review else {})
    return render(request, 'reviews/review_form.html', {'booking': booking, 'review': review, 'form': form})


@login_required
@never_cache
@require_POST
def remove(request, pk):
    booking = get_object_or_404(customer_bookings(request.user), pk=pk)
    try:
        delete_review(request.user, booking.pk)
    except ValidationError as exc:
        messages.error(request, ' '.join(exc.messages))
    else:
        messages.success(request, 'Your review has been deleted.')
    return redirect('reviews:customer_list')


@login_required
@never_cache
@require_safe
def provider_list(request):
    records = provider_reviews(request.user)
    return render(request, 'reviews/provider_list.html', {'page_obj': page(request, records)})


@login_required
@never_cache
@require_http_methods(['GET', 'HEAD', 'POST'])
def respond(request, pk):
    review = get_object_or_404(provider_reviews(request.user), booking_id=pk, is_visible=True)
    if request.method == 'POST':
        form = ResponseForm(request.POST)
        if form.is_valid():
            try:
                save_response(request.user, pk, form.cleaned_data['response'])
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(request, 'Your response has been saved.')
                return redirect('reviews:provider_list')
    else:
        form = ResponseForm(initial={'response': review.provider_response})
    return render(request, 'reviews/response_form.html', {'review': review, 'form': form})


@login_required
@never_cache
@require_safe
def moderation(request):
    records = moderation_records(request.user)
    status = request.GET.get('status', 'all')
    if status in ('visible', 'hidden'):
        records = records.filter(is_visible=(status == 'visible'))
    else:
        status = 'all'
    return render(request, 'reviews/moderation.html', {'page_obj': page(request, records),
                                                       'selected_status': status,
                                                       'can_moderate': may_moderate(request.user)})


@login_required
@never_cache
@require_POST
def moderate(request, pk):
    if not may_moderate(request.user):
        raise PermissionDenied
    review = get_object_or_404(moderation_records(request.user), booking_id=pk)
    form = ModerationForm(request.POST)
    if form.is_valid():
        try:
            moderate_review(request.user, review.booking_id, form.cleaned_data['action'])
        except ValidationError as exc:
            messages.error(request, ' '.join(exc.messages))
        else:
            messages.success(request, 'Review visibility updated.')
    else:
        messages.error(request, 'Invalid moderation action.')
    return redirect('reviews:moderation')


@require_safe
def service_reviews(request, pk):
    service = get_object_or_404(public_services().select_related('garage'), pk=pk)
    records = public_reviews().filter(booking__service=service)
    return render(request, 'reviews/public_list.html', {'subject': service, 'kind': 'Service',
        'summary': rating_summary(records), 'page_obj': page(request, records)})


@require_safe
def garage_reviews(request, pk):
    garage = get_object_or_404(public_garages(), pk=pk)
    records = public_reviews().filter(booking__service__garage=garage)
    return render(request, 'reviews/public_list.html', {'subject': garage, 'kind': 'Garage',
        'summary': rating_summary(records), 'page_obj': page(request, records)})


@require_safe
def top_rated(request):
    return render(request, 'reviews/top_rated.html', {'services': top_services()[:10], 'garages': top_garages()[:10]})
