from django.contrib import messages
from django.contrib.auth.decorators import login_required

from django.core.exceptions import (
    PermissionDenied,
    ValidationError
)

from django.http import JsonResponse

from django.shortcuts import (
    render,
    redirect,
    get_object_or_404
)

from django.utils import timezone

from django.views.decorators.cache import never_cache

from django.views.decorators.http import (
    require_safe,
    require_POST
)

from bookings.models import (
    Booking,
    ServiceStatusHistory
)

from notifications.models import Notification

from .models import Message

from .access import (
    accessible_bookings,
    is_participant,
    can_send_message,
    can_manage_status
)

from .forms import (
    ServiceStatusForm,
    BookingMessageForm
)

from .operations import (
    update_service_status,
    send_booking_message
)


# =========================================
# SHARED SERIALIZATION
# =========================================

def format_time(value):

    return timezone.localtime(
        value
    ).strftime("%d %b %Y, %I:%M %p")


def build_tracking_state(user, booking):

    participant = is_participant(
        user, booking
    )

    provider_can_manage = can_manage_status(
        user, booking
    )

    history = ServiceStatusHistory.objects.filter(
        booking=booking
    ).order_by("created_at", "pk")

    chat_messages = []

    if participant:

        latest_messages = Message.objects.filter(
            booking=booking
        ).order_by("-created_at", "-pk")[:100]

        chat_messages = [

            {
                "id": item.pk,

                "sender": (
                    "Customer"
                    if item.sender_id == booking.customer_id
                    else "Service Provider"
                ),

                "is_mine": item.sender_id == user.pk,

                "message": item.message,

                "created_at": format_time(
                    item.created_at
                )
            }

            for item in reversed(
                list(latest_messages)
            )

        ]

    return {

        "status": booking.status,

        "status_label":
            booking.get_status_display(),

        "can_chat": participant,

        "can_send":
            can_send_message(user, booking),

        "can_manage": provider_can_manage,

        "can_start": (

            provider_can_manage

            and booking.status == Booking.Status.CONFIRMED

            and booking.slot.start_time <= timezone.now()

        ),

        "can_complete": (

            provider_can_manage

            and booking.status == Booking.Status.IN_PROGRESS

        ),

        "waiting_for_start": (

            provider_can_manage

            and booking.status == Booking.Status.CONFIRMED

            and booking.slot.start_time > timezone.now()

        ),

        "history": [

            {
                "old_status":
                    item.get_old_status_display(),

                "new_status":
                    item.get_new_status_display(),

                "remarks": item.remarks,

                "created_at":
                    format_time(item.created_at)
            }

            for item in history

        ],

        "messages": chat_messages,

        "unread_count": Notification.objects.filter(
            user=user,
            is_read=False
        ).count()

    }


# =========================================
# SERVICE TRACKING PAGE
# =========================================

@login_required
@never_cache
@require_safe
def tracking_page(request, pk):

    booking = get_object_or_404(
        accessible_bookings(request.user),
        pk=pk
    )

    return render(

        request,

        "communications/tracking.html",

        {

            "booking": booking,

            "state": build_tracking_state(
                request.user,
                booking
            ),

            "status_form": ServiceStatusForm(),

            "message_form": BookingMessageForm()

        }

    )


# =========================================
# LIVE TRACKING DATA
# =========================================

@login_required
@never_cache
@require_safe
def tracking_state(request, pk):

    booking = get_object_or_404(
        accessible_bookings(request.user),
        pk=pk
    )

    return JsonResponse(

        build_tracking_state(
            request.user,
            booking
        )

    )


# =========================================
# SHARED ACTION RESPONSE
# =========================================

def action_response(
    request,
    pk,
    success,
    message
):

    if request.headers.get(
        "Accept"
    ) == "application/json":

        return JsonResponse(

            {
                "success": success,
                "message": message
            },

            status=200 if success else 400

        )

    if success:

        messages.success(request, message)

    else:

        messages.error(request, message)

    return redirect(
        "communications:tracking",
        pk=pk
    )


# =========================================
# UPDATE SERVICE STATUS
# =========================================

@login_required
@never_cache
@require_POST
def change_status(request, pk):

    booking = get_object_or_404(
        accessible_bookings(request.user),
        pk=pk
    )

    if not can_manage_status(
        request.user, booking
    ):

        raise PermissionDenied

    form = ServiceStatusForm(
        request.POST
    )

    if not form.is_valid():

        return action_response(

            request,

            pk,

            False,

            "Select a valid status and enter "
            "remarks of up to 250 characters."

        )

    try:

        update_service_status(

            actor=request.user,

            booking_id=pk,

            new_status=form.cleaned_data[
                "new_status"
            ],

            remarks=form.cleaned_data[
                "remarks"
            ]

        )

    except ValidationError as error:

        return action_response(

            request,

            pk,

            False,

            " ".join(error.messages)

        )

    return action_response(

        request,

        pk,

        True,

        "Service status updated successfully."

    )


# =========================================
# SEND CHAT MESSAGE
# =========================================

@login_required
@never_cache
@require_POST
def message_send(request, pk):

    booking = get_object_or_404(
        accessible_bookings(request.user),
        pk=pk
    )

    if not can_send_message(
        request.user, booking
    ):

        raise PermissionDenied

    form = BookingMessageForm(
        request.POST
    )

    if not form.is_valid():

        return action_response(

            request,

            pk,

            False,

            "Enter a message of up to 2000 characters."

        )

    try:

        send_booking_message(

            actor=request.user,

            booking_id=pk,

            message_text=form.cleaned_data[
                "message"
            ]

        )

    except ValidationError as error:

        return action_response(

            request,

            pk,

            False,

            " ".join(error.messages)

        )

    return action_response(

        request,

        pk,

        True,

        "Message sent successfully."

    )