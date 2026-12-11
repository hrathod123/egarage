from django.contrib import messages
from django.core.exceptions import (
    PermissionDenied,
    ValidationError
)
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Exists, OuterRef
from django.http import HttpResponseBadRequest
from django.shortcuts import (
    render,
    redirect,
    get_object_or_404
)
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_safe,
    require_POST,
    require_http_methods
)

from accounts.models import User
from accounts.decorators import role_required
from services.selectors import public_services

from .models import Booking, TimeSlot
from .forms import (
    TimeSlotForm,
    AppointmentDateForm,
    BookingForm,
    CancellationForm
)
from .selectors import (
    reserved_bookings,
    user_booking_records
)
from .operations import (
    create_time_slot,
    change_slot_status,
    create_booking,
    cancel_booking
)


# =========================================
# SHARED HELPERS
# =========================================

def ensure_booking_permission(user):

    if user.role == User.Role.ADMIN:

        if (
            not user.is_staff
            or not user.has_perm("bookings.view_booking")
        ):
            raise PermissionDenied


def error_text(error):

    return " ".join(error.messages)


# =========================================
# PROVIDER TIME SLOT LIST
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_safe
def slot_list(request):

    reserved = reserved_bookings().filter(
        slot_id=OuterRef("pk")
    )

    slots = TimeSlot.objects.filter(
        garage__provider=request.user
    ).select_related(
        "garage"
    ).annotate(
        reserved=Exists(reserved)
    ).order_by(
        "start_time",
        "pk"
    )

    if request.GET.get("period") != "all":

        slots = slots.filter(
            start_time__gt=timezone.now()
        )

    page_obj = Paginator(
        slots, 20
    ).get_page(request.GET.get("page"))

    return render(
        request,
        "bookings/slot_list.html",
        {
            "page_obj": page_obj,
            "now": timezone.now(),
            "period": (
                "all"
                if request.GET.get("period") == "all"
                else "upcoming"
            )
        }
    )


# =========================================
# PROVIDER SLOT CREATION
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_http_methods(["GET", "POST"])
def slot_create(request):

    form = TimeSlotForm(
        request.POST if request.method == "POST" else None,
        provider=request.user
    )

    if request.method == "POST" and form.is_valid():

        try:

            create_time_slot(
                provider=request.user,
                garage_id=form.cleaned_data["garage"].pk,
                start=form.cleaned_data["start_time"],
                end=form.cleaned_data["end_time"]
            )

        except ValidationError as error:

            form.add_error(None, error)

        except IntegrityError:

            form.add_error(
                None,
                "The slot could not be saved. "
                "Check whether this start time already exists."
            )

        else:

            messages.success(
                request,
                "Appointment time slot created successfully."
            )

            return redirect("bookings:slot_list")

    return render(
        request,
        "bookings/slot_form.html",
        {"form": form}
    )


# =========================================
# ACTIVATE / DEACTIVATE TIME SLOT
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_POST
def slot_status(request, pk):

    get_object_or_404(
        TimeSlot,
        pk=pk,
        garage__provider=request.user
    )

    action = request.POST.get("action")

    if action not in {"activate", "deactivate"}:
        return HttpResponseBadRequest("Invalid action.")

    try:

        change_slot_status(
            provider=request.user,
            slot_id=pk,
            activate=(action == "activate")
        )

    except ValidationError as error:

        messages.error(
            request,
            error_text(error)
        )

    else:

        messages.success(
            request,
            "Time slot status updated."
        )

    return redirect("bookings:slot_list")


# =========================================
# CUSTOMER APPOINTMENT BOOKING
# =========================================

@role_required(User.Role.CUSTOMER)
@never_cache
@require_http_methods(["GET", "POST"])
def booking_create(request, service_id):

    service = get_object_or_404(
        public_services(),
        pk=service_id
    )

    if request.method == "POST":

        date_form = AppointmentDateForm(request.POST)

    else:

        date_form = AppointmentDateForm({
            "day": request.GET.get(
                "day",
                timezone.localdate().isoformat()
            )
        })

    selected_day = (
        date_form.cleaned_data["day"]
        if date_form.is_valid()
        else None
    )

    form = BookingForm(
        request.POST if request.method == "POST" else None,
        customer=request.user,
        service=service,
        day=selected_day
    )

    if request.method == "POST":

        form_valid = form.is_valid()

        if selected_day is not None and form_valid:

            try:

                booking = create_booking(
                    customer=request.user,
                    service_id=service.pk,
                    vehicle_id=form.cleaned_data["vehicle"].pk,
                    slot_id=form.cleaned_data["slot"].pk,
                    day=selected_day,
                    expected_price=form.cleaned_data[
                        "expected_price"
                    ],
                    expected_duration=form.cleaned_data[
                        "expected_duration"
                    ]
                )

            except ValidationError as error:

                form.add_error(None, error)

            except IntegrityError:

                form.add_error(
                    None,
                    "The booking could not be confirmed. "
                    "Refresh the page and check available slots."
                )

            else:

                messages.success(
                    request,
                    "Your appointment has been confirmed successfully."
                )

                return redirect(
                    "bookings:detail",
                    pk=booking.pk
                )

    return render(
        request,
        "bookings/booking_form.html",
        {
            "service": service,
            "date_form": date_form,
            "form": form,
            "selected_day": selected_day,
            "has_slots": form.fields["slot"].queryset.exists(),
            "has_vehicles": form.fields["vehicle"].queryset.exists()
        }
    )


# =========================================
# CUSTOMER / PROVIDER / ADMIN BOOKINGS
# =========================================

@role_required(
    User.Role.CUSTOMER,
    User.Role.SERVICE_PROVIDER,
    User.Role.ADMIN
)
@never_cache
@require_safe
def booking_list(request):

    ensure_booking_permission(request.user)

    records = user_booking_records(request.user)

    selected_status = request.GET.get("status", "")

    valid_statuses = dict(Booking.Status.choices)

    if selected_status in valid_statuses:

        records = records.filter(
            status=selected_status
        )

    else:

        selected_status = ""

    titles = {
        "customer": "My Bookings",
        "service_provider": "Customer Appointments",
        "admin": "Platform Booking Monitoring"
    }

    page_obj = Paginator(
        records, 20
    ).get_page(request.GET.get("page"))

    return render(
        request,
        "bookings/booking_list.html",
        {
            "page_title": titles[request.user.role],
            "page_obj": page_obj,
            "statuses": Booking.Status.choices,
            "selected_status": selected_status
        }
    )


# =========================================
# BOOKING DETAIL
# =========================================

@role_required(
    User.Role.CUSTOMER,
    User.Role.SERVICE_PROVIDER,
    User.Role.ADMIN
)
@never_cache
@require_safe
def booking_detail(request, pk):

    ensure_booking_permission(request.user)

    booking = get_object_or_404(
        user_booking_records(request.user),
        pk=pk
    )

    can_cancel = (
        request.user.role in {
            User.Role.CUSTOMER,
            User.Role.SERVICE_PROVIDER
        }
        and booking.status == Booking.Status.CONFIRMED
        and booking.slot.start_time > timezone.now()
    )

    from .models import ServiceStatusHistory

    history = ServiceStatusHistory.objects.filter(
        booking=booking
    ).order_by("-created_at")

    return render(
        request,
        "bookings/booking_detail.html",
        {
            "booking": booking,
            "can_cancel": can_cancel,
            "cancel_form": CancellationForm(),
            "history": history
        }
    )


# =========================================
# BOOKING CANCELLATION
# =========================================

@role_required(
    User.Role.CUSTOMER,
    User.Role.SERVICE_PROVIDER
)
@never_cache
@require_POST
def booking_cancel(request, pk):

    get_object_or_404(
        user_booking_records(request.user),
        pk=pk
    )

    form = CancellationForm(request.POST)

    if not form.is_valid():

        messages.error(
            request,
            "Enter a cancellation reason of up to 250 characters."
        )

    else:

        try:

            cancel_booking(
                actor=request.user,
                booking_id=pk,
                reason=form.cleaned_data["reason"]
            )

        except ValidationError as error:

            messages.error(
                request,
                error_text(error)
            )

        else:

            messages.success(
                request,
                "Booking cancelled successfully."
            )

    return redirect(
        "bookings:detail",
        pk=pk
    )